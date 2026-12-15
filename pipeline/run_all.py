"""Ejecuta los pasos 1 a 7 en orden (el 8, Iceberg, va aparte porque necesita Spark).

Uso en una sesión o Job de CAI:  python pipeline/run_all.py
Tiempo aproximado con 4 vCPU / 16 GB: 4 a 6 minutos (el paso 5 es el más largo).
"""
import os
import subprocess
import sys
import time
from pathlib import Path

PASOS = ["01_generar_datos", "02_cliente_360", "03_modelo_churn", "04_modelo_clv",
         "05_modelo_uplift", "06_scoring", "07_mensajes"]
try:
    aqui = Path(__file__).resolve().parent
except NameError:  # como Job de Cloudera AI corre en un kernel sin __file__
    aqui = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw")) / "pipeline"
for p in PASOS:
    t0 = time.time()
    print(f"\n===== {p} =====", flush=True)
    r = subprocess.run([sys.executable, str(aqui / f"{p}.py")])
    if r.returncode != 0:
        sys.exit(f"Falló {p}. Revise el error arriba y vuelva a ejecutar desde ese paso.")
    print(f"----- {p} listo en {time.time() - t0:.0f}s")
print("\nPipeline completo. Siguiente: desplegar la API (api/retencion_api.py) y la app.")
