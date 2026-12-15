"""Mensajes personalizados para la app B2C.

Quién decide qué: el modelo causal decide SI hay oferta y CUÁL (segmento y
mejor_oferta). El LLM solo redacta el texto con el perfil 360. Así el LLM no
regala descuentos por su cuenta ni inventa condiciones.

LLM: endpoint compatible con OpenAI de Cloudera AI Inference Service
(variables LLM_BASE_URL, LLM_MODELO, LLM_TOKEN). Si no está configurado o
falla, se usan plantillas para que la demo nunca se quede en blanco.
"""
import json
import re

from . import config

REGLAS = """Eres redactor de la app de una operadora móvil en República Dominicana.
Escribe UN mensaje corto para la pantalla de inicio de la app de un cliente.
Reglas obligatorias:
- Español neutro dominicano, tono cercano y respetuoso, sin emojis.
- Usa solo el primer nombre del cliente.
- Si hay oferta, menciónala exactamente como se indica; no inventes precios, plazos ni condiciones.
- Si NO hay oferta, no ofrezcas descuentos ni regalos.
- Nunca menciones a otras compañías, portabilidad, riesgo de que se vaya, ni datos personales (cédula, teléfono, provincia).
- Título de máximo 8 palabras; cuerpo de máximo 25 palabras; botón de máximo 3 palabras (vacío si no hay acción).
Responde SOLO con JSON: {"titulo": "...", "cuerpo": "...", "boton": "..."}"""


def _contexto(c: dict) -> str:
    nombre = str(c.get("nombre", "Cliente")).split()[0]
    oferta = c.get("mejor_oferta", "ninguna")
    seg = c.get("segmento", "Leal")
    if oferta in config.OFERTAS:
        indicacion = f"Oferta a comunicar: {config.OFERTAS[oferta]['nombre']}."
    elif seg == "Leal":
        indicacion = "Sin oferta de retención. Agradece su preferencia y sugiere un paquete o servicio de la app."
    else:
        indicacion = "Sin oferta. Mensaje de servicio: confirma que su experiencia es prioridad y que puede escribir por la app."
    return (f"Cliente: {nombre}. Línea: {c.get('linea')}. Antigüedad: {int(c.get('antiguedad_meses', 0)) // 12} años. "
            f"Plan: {c.get('plan_gb')} GB. Señales de uso: {c.get('senales_360', '')}. {indicacion}")


def plantilla(c: dict) -> dict:
    nombre = str(c.get("nombre", "Cliente")).split()[0]
    anios = int(c.get("antiguedad_meses", 0)) // 12
    o = c.get("mejor_oferta", "ninguna")
    if o == "bono":
        return {"titulo": "20 GB extra este mes, sin costo",
                "cuerpo": f"{nombre}, gracias por {anios} años con nosotros. Activa tus datos extra con un toque.",
                "boton": "Activar 20 GB"}
    if o == "descuento":
        return {"titulo": "Recarga y recibe 20% más",
                "cuerpo": f"{nombre}, por tres meses tus recargas desde la app rinden más.",
                "boton": "Recargar ahora"}
    if o == "equipo":
        return {"titulo": "Es hora de estrenar equipo",
                "cuerpo": f"{nombre}, tienes un upgrade de equipo disponible en tu plan.",
                "boton": "Ver equipos"}
    if c.get("segmento") == "Leal":
        return {"titulo": "Novedades para ti",
                "cuerpo": f"{nombre}, mira los paquetes nuevos de roaming y entretenimiento en la app.",
                "boton": "Ver paquetes"}
    return {"titulo": "Tu experiencia es prioridad",
            "cuerpo": f"{nombre}, si algo no funciona bien, escríbenos aquí y te atendemos.",
            "boton": ""}


_CACHE = {"token": "", "vence": 0.0}


def _token_cli() -> str:
    """JWT de workload con la CLI de CDP (el que acepta AI Inference). Se cachea 45 min; dura 60."""
    import subprocess
    import time
    if _CACHE["token"] and time.time() < _CACHE["vence"]:
        return _CACHE["token"]
    try:
        r = subprocess.run(["cdp", "iam", "generate-workload-auth-token", "--workload-name", "DE"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            _CACHE["token"] = json.loads(r.stdout)["token"]
            _CACHE["vence"] = time.time() + 45 * 60
            return _CACHE["token"]
        print(f"AVISO token CLI: {r.stderr.strip()[:200]}")
    except Exception as e:
        print(f"AVISO token CLI: {e}")
    return ""


def _token() -> str:
    """Token para AI Inference, en este orden:
    1. variable LLM_TOKEN (si se define a mano);
    2. JWT de la CLI de CDP (requiere 'cdp configure' una vez en el proyecto);
    3. JWT del workload en /tmp/jwt (en algunos ambientes AI Inference lo rechaza con 401).
    """
    if config.LLM_TOKEN:
        return config.LLM_TOKEN
    t = _token_cli()
    if t:
        return t
    try:
        with open("/tmp/jwt") as f:
            return json.load(f)["access_token"]
    except Exception:
        return ""


def generar(c: dict, usar_llm: bool = True) -> dict:
    """Devuelve {'titulo','cuerpo','boton','fuente'}; fuente = 'llm', 'plantilla' o 'regla'."""
    if c.get("segmento") == "No contactar":  # el contacto le hace daño: la app no muestra nada proactivo
        return {"titulo": "", "cuerpo": "", "boton": "", "fuente": "regla"}
    token = _token() if usar_llm and config.LLM_BASE_URL else ""
    if token:
        try:
            from openai import OpenAI

            cli = OpenAI(base_url=config.LLM_BASE_URL, api_key=token, timeout=30)
            r = cli.chat.completions.create(
                model=config.LLM_MODELO, temperature=0.4, max_tokens=200,
                messages=[{"role": "system", "content": REGLAS}, {"role": "user", "content": _contexto(c)}])
            texto = r.choices[0].message.content
            m = re.search(r"\{.*\}", texto, re.S)
            out = json.loads(m.group(0))
            if all(k in out for k in ("titulo", "cuerpo")):
                out.setdefault("boton", "")
                if c.get("mejor_oferta", "ninguna") not in config.OFERTAS and re.search(r"descuento|gratis|regal", out["cuerpo"], re.I):
                    raise ValueError("el LLM ofreció algo a un cliente sin oferta")
                return {**out, "fuente": "llm"}
        except Exception as e:  # la demo sigue con plantilla
            print(f"AVISO LLM: {e}")
    return {**plantilla(c), "fuente": "plantilla"}
