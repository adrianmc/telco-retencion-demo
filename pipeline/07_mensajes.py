"""Paso 7: pre-genera mensajes personalizados para la app.

Por qué pre-generar: en la demo la pantalla 4 abre al instante. Se generan los
6 clientes de la historia y los persuadibles de mayor ganancia (DEMO_N_MENSAJES).
La app también permite generar uno en vivo.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from retencion import config, datos, mensajes

N = int(os.environ.get("DEMO_N_MENSAJES", 50))
df = datos.leer("scores_clientes")
demo = df[df["cliente_id"].isin(config.CLIENTES_DEMO)]
top = df[df["segmento"] == "Persuadible"].nlargest(N, "valor_neto_mejor")
lote = pd.concat([demo, top]).drop_duplicates("cliente_id")

print(f"LLM configurado: {'sí, ' + config.LLM_MODELO if config.LLM_BASE_URL and mensajes._token() else 'no (se usan plantillas)'}")
filas = []
for c in lote.to_dict("records"):
    m = mensajes.generar(c)
    filas.append({"cliente_id": c["cliente_id"], **m})
    if c["cliente_id"] in config.CLIENTES_DEMO:
        print(f"  {c['nombre']:9s} [{c['segmento']}] ({m['fuente']}) {m['titulo']} | {m['cuerpo']}")
datos.guardar(pd.DataFrame(filas), "mensajes_app")
