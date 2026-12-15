"""API de retención para desplegar como Cloudera AI Model.

Es la única puerta que usan las herramientas del agente: así el agente nunca
calcula cifras por su cuenta, solo pide resultados a los modelos ya entrenados.

Configuración en Cloudera AI > Model Deployments:
  File: api/retencion_api.py      Function: predecir
Entrada (JSON), un campo "accion" y sus parámetros:
  {"accion": "ping"}   (diagnóstico, no toca los datos)
  {"accion": "resumen", "linea": "Pospago"}
  {"accion": "top_riesgo", "linea": "Pospago", "n": 10}
  {"accion": "cliente", "cliente_id": "C0000002"}   o   {"accion": "cliente", "nombre": "Laura"}
  {"accion": "campana", "presupuesto": 20000000, "ofertas": ["bono", "descuento"], "linea": "Pospago", "top_n": 10}
  {"accion": "mensaje", "cliente_id": "C0000002"}
"""
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

import numpy as np


def _asegurar_pyarrow():
    """Garantiza pyarrow (lectura de Parquet) en el contenedor del Model.

    El build del Model no incluye las librerías instaladas en el proyecto. cdsw-build.sh las
    instala, pero si el build script no se configuró o no aplicó, se instala aquí al arrancar.
    """
    try:
        import pyarrow  # noqa: F401
        return
    except ImportError:  # ausente, o una versión que exige NumPy 2 (el runtime trae 1.26)
        pass
    import importlib
    import site
    import subprocess
    print("pyarrow no está en el contenedor del Model: instalando...")
    base = [sys.executable, "-m", "pip", "install", "--quiet", "--force-reinstall", "--no-deps", "pyarrow>=15,<19"]  # <19: compatible con NumPy 1.26 del runtime
    if subprocess.call(base + ["--user"]) != 0:  # --user falla en entornos virtuales
        subprocess.check_call(base)
    site.addsitedir(site.getusersitepackages())
    importlib.invalidate_caches()
    import pyarrow  # noqa: F401


_asegurar_pyarrow()

def _log(msg):
    """Traza visible en Model Deployments > Logs (flush inmediato para ver dónde se detiene)."""
    print(f"[retencion-api] {time.strftime('%H:%M:%S')} {msg}", flush=True)


_t0 = time.time()
_log("cargando librerías")
from retencion import config, datos, explicar, mensajes, optimizador

DF = datos.leer("scores_clientes")
# Mensajes ya redactados por el LLM en el paso 7 (en la sesión, donde el token /tmp/jwt existe)
MSJ = datos.leer("mensajes_app").set_index("cliente_id") if datos.ruta("mensajes_app").exists() else None
NOMBRE_OFERTA = {k: v["nombre"] for k, v in config.OFERTAS.items()}
_log(f"API lista: {len(DF):,} clientes, {0 if MSJ is None else len(MSJ)} mensajes, {time.time() - _t0:.1f} s")


def _num(x, dec=0):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), dec)


def _filtrar(df, linea=None):
    if linea and str(linea).lower() not in ("todas", "todos", "ambas", ""):
        df = df[df["linea"].str.lower() == str(linea).lower()]
    return df


def _ficha(c):
    return {
        "cliente_id": c["cliente_id"], "nombre": c["nombre"], "linea": c["linea"], "provincia": c["provincia"],
        "antiguedad_meses": int(c["antiguedad_meses"]), "arpu": _num(c["arpu"]),
        "senales_360": c["senales_360"], "prob_churn_90d": _num(c["p_churn_90d"], 3),
        "clv_24m": _num(c["clv_24m"]), "valor_si_se_queda": _num(c["valor_si_se_queda"]),
        "clv_en_riesgo": _num(c["clv_en_riesgo"]), "metodo_clv": c["metodo_clv"],
        "uplift_pp": {k: _num(c[f"uplift_{k}"] * 100, 1) for k in config.OFERTAS},
        "segmento": c["segmento"], "mejor_oferta": NOMBRE_OFERTA.get(c["mejor_oferta"], "Sin oferta"),
        "explicacion": explicar.razon(c),
    }


def resumen(args):
    df = _filtrar(DF, args.get("linea"))
    seg = df["segmento"].value_counts().to_dict()
    return {
        "linea": args.get("linea") or "Todas", "clientes": int(len(df)),
        "churn_esperado_90d": _num(df["p_churn_90d"].mean(), 4),
        "clv_en_riesgo_total_rd": _num(df["clv_en_riesgo"].sum()),
        "segmentos": {k: int(v) for k, v in seg.items()},
        "persuadibles_por_oferta": {NOMBRE_OFERTA[k]: int(v) for k, v in
                                    df.loc[df["segmento"] == "Persuadible", "mejor_oferta"].value_counts().items()},
        "nota": "Datos sintéticos de demostración.",
    }


def top_riesgo(args):
    df = _filtrar(DF, args.get("linea"))
    n = int(args.get("n", 10))
    return {"clientes": [_ficha(c) for c in df.nlargest(n, "clv_en_riesgo").to_dict("records")]}


def cliente(args):
    if args.get("cliente_id"):
        m = DF[DF["cliente_id"] == str(args["cliente_id"]).strip().upper()]
    else:
        m = DF[DF["nombre"].str.lower().str.startswith(str(args.get("nombre", "")).strip().lower())]
        # prioriza los clientes de la historia si el nombre coincide
        m = m.assign(_demo=m["cliente_id"].isin(config.CLIENTES_DEMO)).sort_values("_demo", ascending=False)
    if m.empty:
        return {"error": "Cliente no encontrado"}
    return _ficha(m.iloc[0].to_dict())


def campana(args):
    presupuesto = float(args.get("presupuesto", 20_000_000))
    ofertas = args.get("ofertas") or list(config.OFERTAS)
    if isinstance(ofertas, str):
        ofertas = [o.strip() for o in ofertas.split(",")]
    sel, res = optimizador.optimizar(DF, presupuesto, ofertas, args.get("linea"), args.get("provincia"))
    if not res.get("clientes"):
        return {"resumen": res,
                "nota": "Con esas ofertas y filtros ningún cliente tiene un efecto seguro (IC 95% > 0) y rentable. "
                        "Ejemplo: el upgrade de equipo cuesta RD$ 18,000 y ningún cliente recupera ese costo. "
                        "No conviene lanzar esa campaña."}
    principal = max(res["por_oferta"], key=res["por_oferta"].get)
    # comparación justa: la campaña masiva gasta lo MISMO que la causal
    masiva = optimizador.campana_masiva(DF, res["costo_total"], principal, args.get("linea"))
    top_n = int(args.get("top_n", 10))
    q = {"vista": "descarga", "presupuesto": int(presupuesto), "ofertas": ",".join(ofertas)}
    if args.get("linea"):
        q["linea"] = args["linea"]
    if args.get("provincia"):
        q["provincia"] = args["provincia"]
    return {
        "resumen": {
            "presupuesto_rd": presupuesto, "clientes_objetivo": res["clientes"],
            "costo_total_rd": _num(res["costo_total"]),
            "presupuesto_no_usado_rd": _num(presupuesto - res["costo_total"]),
            "retenidos_incrementales": _num(res["retenidos_incrementales"]),
            "valor_protegido_rd": _num(res["valor_protegido"]), "roi": _num(res["roi"], 2),
            "clientes_por_oferta": {NOMBRE_OFERTA[k]: int(v) for k, v in res["por_oferta"].items()},
            "excluidos": {"causa_perdida": res["excluidos_causa_perdida"], "no_contactar": res["excluidos_no_contactar"],
                          "leales_sin_necesidad_de_oferta": res["excluidos_leales"]},
        },
        "comparacion_campana_masiva": {
            "descripcion": "Misma oferta y mismo gasto, a clientes al azar",
            "oferta": NOMBRE_OFERTA[principal], "clientes": masiva["clientes"],
            "retenidos_incrementales": _num(masiva["retenidos_incrementales"]),
            "valor_protegido_rd": _num(masiva["valor_protegido"]),
        },
        "top_clientes": sel.head(top_n)[["cliente_id", "nombre", "linea", "oferta_nombre", "uplift",
                                         "valor_si_se_queda", "ganancia_esperada"]]
        .assign(uplift=lambda d: (d["uplift"] * 100).round(1)).rename(columns={"uplift": "uplift_pp"})
        .to_dict("records"),
        "url_descarga": f"{config.APP_URL.rstrip('/')}/?{urlencode(q)}" if config.APP_URL else
                        "Configure APP_URL en el proyecto para generar el enlace de descarga.",
    }


def mensaje(args):
    m = DF[DF["cliente_id"] == str(args.get("cliente_id", "")).strip().upper()]
    if m.empty:
        return {"error": "Cliente no encontrado"}
    c = m.iloc[0].to_dict()
    if MSJ is not None and c["cliente_id"] in MSJ.index:
        texto = MSJ.loc[c["cliente_id"]].to_dict()
    else:  # en vivo: usa LLM si el Model tiene LLM_BASE_URL y token; si no, plantilla
        texto = mensajes.generar(c)
    return {"cliente_id": c["cliente_id"], "nombre": c["nombre"], "segmento": c["segmento"],
            "oferta": NOMBRE_OFERTA.get(c["mejor_oferta"], "Sin oferta"), **texto}


def ping(args):
    """Diagnóstico: responde sin tocar los datos. Si esto falla, el problema es la réplica, no el código."""
    return {"pong": True, "clientes_cargados": int(len(DF))}


ACCIONES = {"ping": ping, "resumen": resumen, "top_riesgo": top_riesgo, "cliente": cliente, "campana": campana, "mensaje": mensaje}


def predecir(args):
    """Punto de entrada del Model de Cloudera AI.

    Siempre devuelve JSON nativo: cualquier tipo de numpy/pandas se convierte (default=str),
    y cualquier error se devuelve con su traceback en lugar de romper la respuesta del Model.
    """
    import json
    import traceback
    t = time.time()
    _log(f"petición recibida: {str(args)[:200]}")
    try:
        if isinstance(args, str):  # algunos clientes envían el JSON como texto
            args = json.loads(args)
        accion = (args or {}).get("accion", "")
        if accion not in ACCIONES:
            out = {"ok": False, "error": f"accion desconocida '{accion}'", "acciones": list(ACCIONES)}
        else:
            out = {"ok": True, "accion": accion, "resultado": ACCIONES[accion](args)}
    except Exception as e:  # el agente recibe el error en texto y puede reintentar
        out = {"ok": False, "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-1500:]}
    _log(f"respuesta ok={out['ok']} en {time.time() - t:.2f} s")
    return json.loads(json.dumps(out, default=str, ensure_ascii=False))
