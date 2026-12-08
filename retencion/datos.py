"""Lectura y escritura de tablas de la demo (Parquet en el proyecto de CAI).

La app, la API y los modelos leen de aquí. La publicación a Iceberg es un paso
aparte (pipeline/08_publicar_iceberg.py) para mostrar las tablas gobernadas en
el lago sin que la demo dependa de esa conexión.
"""
import pandas as pd

from . import config


def ruta(nombre: str):
    return config.DATA_DIR / f"{nombre}.parquet"


def guardar(df: pd.DataFrame, nombre: str):
    config.asegurar_directorios()
    df.to_parquet(ruta(nombre), index=False)
    print(f"  guardado {nombre}: {len(df):,} filas -> {ruta(nombre)}")


def leer(nombre: str) -> pd.DataFrame:
    p = ruta(nombre)
    if not p.exists():
        raise FileNotFoundError(f"No existe {p}. Ejecute primero el pipeline (pipeline/run_all.py).")
    return pd.read_parquet(p)


# Columnas numéricas que usan los modelos (salen de cliente_360)
FEATURES = [
    "es_pospago", "antiguedad_meses", "edad", "arpu", "plan_gb",
    "minutos_prom", "tendencia_minutos", "datos_prom_gb", "pct_datos_plan",
    "recargas_180d", "dias_entre_recargas", "dias_desde_ultima_recarga",
    "tickets_falla_90d", "consulto_portabilidad", "compras_app_90d",
    "plan_familiar", "meses_para_vencer", "en_ventana_renovacion", "antiguedad_equipo_meses",
]
