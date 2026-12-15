"""Script de arranque de la Application en Cloudera AI.

En Applications > New Application, Script = app/launch_app.py.
Cloudera AI asigna el puerto en CDSW_APP_PORT y exige escuchar en 127.0.0.1.
"""
import os
import subprocess
import sys
from pathlib import Path

try:
    app = Path(__file__).resolve().parent / "app.py"
except NameError:  # las Applications de Cloudera AI ejecutan el script en un kernel sin __file__
    app = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw")) / "app" / "app.py"
puerto = os.environ.get("CDSW_APP_PORT", "8100")
subprocess.run([
    sys.executable, "-m", "streamlit", "run", str(app),
    "--server.port", puerto, "--server.address", "127.0.0.1", "--server.headless", "true",
    "--server.enableCORS", "false", "--server.enableXsrfProtection", "false",
    "--browser.gatherUsageStats", "false",
], check=True)
