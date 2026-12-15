"""Paso 6: une todo en una sola tabla de decisión por cliente (scores_clientes).

Por qué: la app, la API y el agente leen una sola tabla ya calculada. Así la
demo responde en milisegundos y nadie reentrena nada en vivo.
"""
import os
import sys
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

from retencion import config, datos, segmentos

c360 = datos.leer("cliente_360")
df = (c360.merge(datos.leer("pred_churn"), on="cliente_id")
      .merge(datos.leer("pred_clv"), on="cliente_id")
      .merge(datos.leer("pred_uplift"), on="cliente_id"))
df = segmentos.asignar(df)
df["oferta_nombre"] = df["mejor_oferta"].map({k: v["nombre"] for k, v in config.OFERTAS.items()}).fillna("Sin oferta")
datos.guardar(df, "scores_clientes")

print(df["segmento"].value_counts())
print(f"CLV en riesgo total: RD$ {df['clv_en_riesgo'].sum() / 1e6:,.0f} M")
cols = ["nombre", "linea", "p_churn_90d", "clv_24m", "valor_si_se_queda", "mejor_oferta", "uplift_mejor", "segmento"]
print("\nClientes de la historia:")
print(df[df["cliente_id"].isin(config.CLIENTES_DEMO)][cols].to_string(index=False))
