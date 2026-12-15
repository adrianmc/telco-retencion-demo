#!/bin/bash
# Build script del Model retencion-api (Model Deployments > Build Script Path: cdsw-build.sh).
# Solo agrega lo que falta al runtime. NO toca numpy ni pandas: el runtime trae NumPy 1.26,
# y pyarrow 19 o superior exige NumPy 2. Por eso pyarrow va fijo por debajo de 19.
pip3 install --no-cache-dir "pyarrow>=15,<19" "openai>=1.40"
