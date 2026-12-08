"""Optimizador de campaña con presupuesto.

Lógica (codiciosa, suficiente para la demo y fácil de explicar):
  1. Para cada cliente, entre las ofertas permitidas, la de mayor ganancia esperada.
  2. Solo entran persuadibles: efecto >= 5 pp, IC 95% > 0 y ganancia positiva.
  3. Se ordenan por retorno (ganancia / costo) y se toman hasta agotar el presupuesto.
La campaña masiva de comparación da la MISMA oferta a clientes al azar con el mismo presupuesto.
"""
import numpy as np
import pandas as pd

from . import config, segmentos

COLUMNAS_EXPORT = ["cliente_id", "nombre", "msisdn_enmascarado", "linea", "provincia", "segmento",
                   "oferta", "oferta_nombre", "costo_oferta", "uplift", "p_churn_90d", "clv_24m",
                   "valor_si_se_queda", "ganancia_esperada", "senales_360"]


def _filtrar(df, linea=None, provincia=None):
    if linea and linea.lower() not in ("todas", "todos", "ambas"):
        df = df[df["linea"].str.lower() == linea.lower()]
    if provincia:
        df = df[df["provincia"].str.lower() == provincia.lower()]
    return df


def optimizar(df: pd.DataFrame, presupuesto: float, ofertas=None, linea=None, provincia=None):
    """Devuelve (seleccion, resumen)."""
    ofertas = [o for o in (ofertas or list(config.OFERTAS)) if o in config.OFERTAS]
    base = _filtrar(df, linea, provincia)
    if base.empty or not ofertas:
        return base.head(0), {"clientes": 0, "error": "Sin clientes u ofertas para esos filtros"}

    V = segmentos.valor_neto(base, ofertas)
    C = segmentos.costos(base, ofertas)
    U = base[[f"uplift_{k}" for k in ofertas]].to_numpy()
    LI = base[[f"uplift_{k}_li" for k in ofertas]].to_numpy()
    V = np.where((U >= config.UMBRAL_PERSUADIBLE) & (LI > 0), V, -np.inf)  # solo ofertas con efecto seguro
    j = V.argmax(axis=1)
    filas = np.arange(len(base))
    cand = base.assign(oferta=np.array(ofertas)[j], costo_oferta=C[filas, j].round(0),
                       uplift=U[filas, j], ganancia_esperada=V[filas, j])
    cand = cand[np.isfinite(cand["ganancia_esperada"]) & (cand["ganancia_esperada"] > 0)]
    cand = cand.assign(retorno=cand["ganancia_esperada"] / cand["costo_oferta"]).sort_values("retorno", ascending=False)
    sel = cand[cand["costo_oferta"].cumsum() <= presupuesto].copy()
    sel["oferta_nombre"] = sel["oferta"].map({k: v["nombre"] for k, v in config.OFERTAS.items()})
    sel["ganancia_esperada"] = sel["ganancia_esperada"].round(0)
    sel["uplift"] = sel["uplift"].round(4)

    resumen = {
        "presupuesto": float(presupuesto),
        "clientes": int(len(sel)),
        "costo_total": float(sel["costo_oferta"].sum()),
        "retenidos_incrementales": float(sel["uplift"].sum()),
        "valor_protegido": float((sel["uplift"] * sel["valor_si_se_queda"]).sum()),
        "ganancia_neta": float(sel["ganancia_esperada"].sum()),
        "por_oferta": sel["oferta"].value_counts().to_dict(),
        "excluidos_causa_perdida": int((base["segmento"] == "Causa perdida").sum()),
        "excluidos_no_contactar": int((base["segmento"] == "No contactar").sum()),
        "excluidos_leales": int((base["segmento"] == "Leal").sum()),
    }
    resumen["roi"] = resumen["ganancia_neta"] / resumen["costo_total"] if resumen["costo_total"] else 0.0
    return sel[COLUMNAS_EXPORT], resumen


def campana_masiva(df: pd.DataFrame, presupuesto: float, oferta: str, linea=None, semilla=7):
    """Misma oferta a clientes al azar (como se hace hoy). Usa el uplift estimado para medirla."""
    base = _filtrar(df, linea)
    costo = segmentos.costos(base, [oferta])[:, 0]
    orden = np.random.default_rng(semilla).permutation(len(base))
    tomados = orden[np.cumsum(costo[orden]) <= presupuesto]
    m = base.iloc[tomados]
    up = m[f"uplift_{oferta}"].to_numpy()
    return {"clientes": int(len(m)), "costo_total": float(costo[tomados].sum()),
            "retenidos_incrementales": float(up.sum()),
            "valor_protegido": float((up * m["valor_si_se_queda"]).sum())}
