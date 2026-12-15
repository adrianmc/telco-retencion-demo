#!/bin/bash
# Build script del Model retencion-api (Model Deployments > Build Script Path: cdsw-build.sh).
# El build de un Model no incluye las librerías instaladas en el proyecto (.local está en .gitignore),
# así que se instalan aquí solo las que usa la API.
pip3 install --no-cache-dir "pandas>=2.1,<3" "numpy>=1.26,<2.3" "pyarrow>=14" "openai>=1.40" "requests>=2.31"
