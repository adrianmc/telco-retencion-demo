"""Parámetros centrales de la demo de retención (Telco RD).

Todo lo que se quiera ajustar antes de la demo (tamaño, costos de ofertas,
reglas de segmento) vive aquí, para no tocar los scripts.
"""
import os
from pathlib import Path

# Raíz del proyecto: en CAI es /home/cdsw
RAIZ = Path(os.environ.get("DEMO_RAIZ", Path(__file__).resolve().parents[1]))
DATA_DIR = RAIZ / "data"
MODELOS_DIR = RAIZ / "modelos"
EXPORT_DIR = RAIZ / "exports"

# Tamaño de la base sintética
N_CLIENTES = int(os.environ.get("DEMO_N_CLIENTES", 250_000))
N_PILOTO = int(os.environ.get("DEMO_N_PILOTO", 100_000))  # campaña histórica aleatorizada
SEMILLA = 42
MESES_USO = 6

# Finanzas (RD$)
MARGEN = 0.55            # margen de contribución sobre ARPU
HORIZONTE_MESES = 24     # horizonte del CLV
TASA_DESCUENTO_MENSUAL = 0.01

RETENCION_MENSUAL_SANA = 0.985  # retención mensual de un cliente que decidió quedarse

# Ofertas de retención. Costo por cliente que recibe la oferta (RD$):
#   costo_fijo + costo_pct_arpu * ARPU   (el descuento cuesta según lo que paga cada cliente)
OFERTAS = {
    "bono": {"nombre": "Bono 20 GB", "costo_fijo": 450, "costo_pct_arpu": 0.0},
    "descuento": {"nombre": "Descuento 20% por 3 meses", "costo_fijo": 0, "costo_pct_arpu": 0.6},
    "equipo": {"nombre": "Upgrade de equipo", "costo_fijo": 18_000, "costo_pct_arpu": 0.0},
}
TRATAMIENTOS = ["control"] + list(OFERTAS)  # T=0 control, 1..3 ofertas

# Reglas de segmento (sobre el uplift estimado, en probabilidad de quedarse)
UMBRAL_PERSUADIBLE = 0.05    # la mejor oferta sube >= 5 pp la probabilidad de quedarse
UMBRAL_NO_CONTACTAR = -0.03  # alguna oferta baja >= 3 pp (y su IC 95% es negativo)
UMBRAL_CAUSA_PERDIDA = 0.40  # prob. de churn alta y ninguna oferta sirve

SEGMENTOS = ["Persuadible", "Leal", "Causa perdida", "No contactar"]

# Clientes con nombre para contar la historia en vivo
CLIENTES_DEMO = {
    "C0000001": "Gabo R.",
    "C0000002": "Laura M.",
    "C0000003": "Omar S.",
    "C0000004": "Pedro V.",
    "C0000005": "Carla T.",
    "C0000006": "Nico P.",
}

# Integraciones (se definen como variables de entorno del proyecto en CAI)
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "")   # .../v1 del endpoint de AI Inference
LLM_MODELO = os.environ.get("LLM_MODELO", "meta/llama-3.1-8b-instruct")
LLM_TOKEN = os.environ.get("LLM_TOKEN", "")          # opcional: si está vacío se usa /tmp/jwt del workload de CAI
APP_URL = os.environ.get("APP_URL", "")              # URL de la Application de Streamlit
AGENTE_URL = os.environ.get("AGENTE_URL", "")        # URL de la Application del workflow de Agent Studio


def asegurar_directorios():
    for d in (DATA_DIR, MODELOS_DIR, EXPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)
