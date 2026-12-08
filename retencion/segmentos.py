"""Reglas de negocio que convierten las predicciones en decisiones.

Por qué reglas explícitas: el comité de marketing debe poder leerlas y
cambiarlas sin reentrenar nada. Los umbrales y costos viven en config.py.
"""
import numpy as np
import pandas as pd

from . import config

OFERTAS = list(config.OFERTAS)


def costos(df: pd.DataFrame, ofertas=None) -> np.ndarray:
    """Costo de cada oferta para cada cliente (RD$). Matriz n x ofertas."""
    ofertas = ofertas or OFERTAS
    arpu = df["arpu"].to_numpy(float)[:, None]
    fijo = np.array([config.OFERTAS[k]["costo_fijo"] for k in ofertas])[None, :]
    pct = np.array([config.OFERTAS[k]["costo_pct_arpu"] for k in ofertas])[None, :]
    return fijo + pct * arpu


def valor_neto(df: pd.DataFrame, ofertas=None) -> np.ndarray:
    """Ganancia esperada de cada oferta: uplift x valor si se queda - costo (RD$). Matriz n x ofertas."""
    ofertas = ofertas or OFERTAS
    U = df[[f"uplift_{k}" for k in ofertas]].to_numpy()
    return U * df["valor_si_se_queda"].to_numpy()[:, None] - costos(df, ofertas)


def asignar(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega mejor_oferta, uplift_mejor, costo_mejor, valor_neto_mejor y segmento.

    Persuadible:   hay una oferta que sube >= 5 pp la prob. de quedarse, deja ganancia
                   y el modelo está seguro de que el efecto es positivo (límite inferior del IC 95% > 0).
    No contactar:  alguna oferta tiene un efecto claramente negativo (todo su IC 95% < 0)
                   y ninguna lo convierte en persuadible.
    Causa perdida: prob. de churn alta y ninguna oferta rentable lo cambia.
    Leal:          el resto (se queda sin oferta, o la oferta no cambia nada).
    """
    df = df.copy()
    U = df[[f"uplift_{k}" for k in OFERTAS]].to_numpy()
    C = costos(df)
    V = valor_neto(df)
    j = V.argmax(axis=1)
    filas = np.arange(len(df))
    v_mejor, u_mejor = V[filas, j], U[filas, j]
    LI = df[[f"uplift_{k}_li" for k in OFERTAS]].to_numpy()
    LS = df[[f"uplift_{k}_ls" for k in OFERTAS]].to_numpy()
    rentable = (v_mejor > 0) & (u_mejor >= config.UMBRAL_PERSUADIBLE) & (LI[filas, j] > 0)

    df["mejor_oferta"] = np.where(rentable, np.array(OFERTAS)[j], "ninguna")
    df["uplift_mejor"] = np.where(rentable, u_mejor, U.max(axis=1)).round(4)
    df["costo_mejor"] = np.where(rentable, C[filas, j], 0).round(0)
    df["valor_neto_mejor"] = np.where(rentable, v_mejor, 0).round(0)

    seg = np.full(len(df), "Leal", dtype=object)
    seg[df["p_churn_90d"].to_numpy() >= config.UMBRAL_CAUSA_PERDIDA] = "Causa perdida"
    seg[(LS.min(axis=1) < 0) & (U.min(axis=1) <= config.UMBRAL_NO_CONTACTAR)] = "No contactar"
    seg[rentable] = "Persuadible"
    df["segmento"] = seg
    return df
