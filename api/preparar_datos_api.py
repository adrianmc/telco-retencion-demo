"""Copia las 2 tablas que usa el Model a CSV comprimido, en una carpeta que el build sí incluye.

Por qué: el Model no debe depender de pyarrow (Parquet) ni de librerías instaladas en la sesión.
pandas lee CSV con su motor propio, sin dependencias extra, igual en la sesión que en el Model.
Se corre en la sesión de CAI después de pipeline/run_all.py (y después de 07 si se regeneran mensajes):
    python api/preparar_datos_api.py
"""
import os
import sys
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

from retencion import datos  # noqa: E402

DESTINO = _RAIZ / "api" / "datos"
DESTINO.mkdir(parents=True, exist_ok=True)
for nombre in ("scores_clientes", "mensajes_app"):
    if not datos.ruta(nombre).exists():
        print(f"FALTA {nombre}: corre antes pipeline/run_all.py")
        continue
    df = datos.leer(nombre)
    df.to_csv(DESTINO / f"{nombre}.csv.gz", index=False, compression="gzip")
    print(f"OK {nombre}: {len(df):,} filas -> api/datos/{nombre}.csv.gz")
