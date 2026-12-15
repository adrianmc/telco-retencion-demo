"""Paso 4: valor de vida del cliente (CLV) a 24 meses.

Dos métricas:
  clv_24m            valor esperado con su riesgo actual (para ranking de valor).
  valor_si_se_queda  valor a 24 meses si se queda; uplift x este valor = lo que gana la empresa al retenerlo.

Dos métodos para clv_24m, porque el negocio es distinto:
  Pospago (contractual): hay contrato, la pregunta es cuánto dura.
    CLV = sum_{t=1..24} margen_mensual * S(t) / (1+d)^t, con S(t) derivada del churn a 90 días.
  Prepago (no contractual): no hay contrato; el cliente "se va" en silencio al dejar de recargar.
    BG/NBD (cuántas recargas hará) + Gamma-Gamma (de qué monto), librería lifetimes.
    Si lifetimes fallara en el runtime, se usa la fórmula contractual como respaldo y se avisa.
"""
import os
import sys
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

import numpy as np
import pandas as pd

from retencion import config, datos

c360 = datos.leer("cliente_360")
churn = datos.leer("pred_churn")
df = c360.merge(churn, on="cliente_id")
H, d = config.HORIZONTE_MESES, config.TASA_DESCUENTO_MENSUAL


def clv_contractual(margen_mensual, p_churn_90d):
    r = (1 - p_churn_90d) ** (1 / 3)  # retención mensual
    t = np.arange(1, H + 1)
    factores = (r.values[:, None] ** t[None, :]) / (1 + d) ** t[None, :]
    return margen_mensual.values * factores.sum(axis=1)


df["margen_mensual"] = df["arpu"] * config.MARGEN
df["clv_24m"] = clv_contractual(df["margen_mensual"], df["p_churn_90d"])
df["metodo_clv"] = "Contractual"

pre = df["es_pospago"] == 0
try:
    from lifetimes import BetaGeoFitter, GammaGammaFitter

    p = df.loc[pre & (df["rfm_T"] > 0)].copy()
    bgf = BetaGeoFitter(penalizer_coef=0.01)
    bgf.fit(p["rfm_frecuencia"], p["rfm_recencia"], p["rfm_T"])
    rep = p[p["rfm_frecuencia"] > 0]
    ggf = GammaGammaFitter(penalizer_coef=0.01)
    ggf.fit(rep["rfm_frecuencia"], rep["monto_recarga_prom"])
    clv = ggf.customer_lifetime_value(bgf, p["rfm_frecuencia"], p["rfm_recencia"], p["rfm_T"],
                                      p["monto_recarga_prom"], time=H, discount_rate=d, freq="D")
    df.loc[p.index, "clv_24m"] = clv.values * config.MARGEN
    df.loc[p.index, "metodo_clv"] = "BG/NBD + Gamma-Gamma"
    df.loc[p.index, "prob_activo"] = bgf.conditional_probability_alive(p["rfm_frecuencia"], p["rfm_recencia"], p["rfm_T"])
    print(f"Prepago con BG/NBD: {len(p):,} clientes")
except Exception as e:  # respaldo para no frenar la demo
    print(f"AVISO: lifetimes no disponible o no convergió ({e}). Prepago queda con fórmula contractual.")

# Casos donde BG/NBD no da un número (historial muy corto): se usa la fórmula contractual
nulos = df["clv_24m"].isna()
df.loc[nulos, "clv_24m"] = clv_contractual(df.loc[nulos, "margen_mensual"], df.loc[nulos, "p_churn_90d"])
df.loc[nulos, "metodo_clv"] = "Contractual"
df["clv_24m"] = df["clv_24m"].clip(lower=0).round(0)
# Valor de retener: lo que vale el cliente SI se queda (con retención sana). Es la base
# para decidir cuánto vale la pena gastar en él y para medir el valor en riesgo.
t = np.arange(1, H + 1)
anualidad = ((config.RETENCION_MENSUAL_SANA ** t) / (1 + d) ** t).sum()
df["valor_si_se_queda"] = (df["margen_mensual"] * anualidad).round(0)
df["clv_en_riesgo"] = (df["valor_si_se_queda"] * df["p_churn_90d"]).round(0)
datos.guardar(df[["cliente_id", "margen_mensual", "clv_24m", "valor_si_se_queda", "clv_en_riesgo", "metodo_clv"]], "pred_clv")
print(df.groupby("linea")["clv_24m"].describe().round(0))
