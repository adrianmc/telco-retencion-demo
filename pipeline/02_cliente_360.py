"""Paso 2: construye la vista Cliente 360.

Por qué: los modelos no ven tablas sueltas; ven una fila por cliente con todo
lo que se sabe de él (contrato, uso, tendencia, recargas, fallas, app).
Es la misma lógica que en producción correría sobre las tablas Iceberg del lago.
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

perfil = datos.leer("perfil_clientes")
uso = datos.leer("uso_mensual")
rec = datos.leer("recargas")
tk = datos.leer("tickets_falla")

# --- uso: promedio y tendencia de minutos (pendiente relativa por mes)
uso["t"] = uso.groupby("cliente_id").cumcount()
t_c = uso["t"] - uso["t"].mean()
uso["t_c"] = t_c
uso["xy"] = uso["t_c"] * uso["minutos"]
agg = uso.groupby("cliente_id").agg(minutos_prom=("minutos", "mean"), datos_prom_gb=("datos_gb", "mean"),
                                    gasto_prom=("gasto", "mean"), xy=("xy", "sum"))
var_t = (t_c[: config.MESES_USO] ** 2).sum()
agg["tendencia_minutos"] = (agg["xy"] / var_t) / agg["minutos_prom"].clip(lower=1)
agg = agg.drop(columns="xy")

# --- recargas: RFM (se usa también para el CLV de prepago)
fin = pd.Timestamp("2026-06-01") + pd.Timedelta(days=180)
r = rec.groupby("cliente_id").agg(recargas_180d=("monto", "size"), monto_recarga_prom=("monto", "mean"),
                                  primera=("fecha", "min"), ultima=("fecha", "max"))
r["dias_desde_ultima_recarga"] = (fin - r["ultima"]).dt.days
r["dias_entre_recargas"] = ((r["ultima"] - r["primera"]).dt.days / (r["recargas_180d"] - 1).replace(0, np.nan))
# formato BG/NBD (en días): frecuencia = compras repetidas, recencia = edad del cliente en su última compra, T = edad
r["rfm_frecuencia"] = r["recargas_180d"] - 1
r["rfm_recencia"] = (r["ultima"] - r["primera"]).dt.days
r["rfm_T"] = (fin - r["primera"]).dt.days
r = r.drop(columns=["primera", "ultima"])

# --- tickets de falla 90 días
t = tk.groupby("cliente_id").size().rename("tickets_falla_90d")

c360 = (perfil.merge(agg, on="cliente_id", how="left").merge(r, on="cliente_id", how="left")
        .merge(t, on="cliente_id", how="left"))
c360["tickets_falla_90d"] = c360["tickets_falla_90d"].fillna(0).astype(int)
c360["es_pospago"] = (c360["linea"] == "Pospago").astype(int)
c360["arpu"] = np.where(c360["es_pospago"] == 1, c360["cargo_plan"], c360["gasto_prom"]).round(0)
c360["pct_datos_plan"] = (c360["datos_prom_gb"] / c360["plan_gb"]).round(3)
# Señal de CRM: contrato pospago en ventana de renovación (0 a 3 meses)
c360["en_ventana_renovacion"] = ((c360["es_pospago"] == 1) & c360["meses_para_vencer"].between(0, 3)).astype(int)
c360["recargas_180d"] = c360["recargas_180d"].fillna(0)
for col in ["dias_entre_recargas", "dias_desde_ultima_recarga", "meses_para_vencer"]:
    c360[col] = c360[col].fillna(-1)  # -1 = no aplica (pospago / prepago)

# señales legibles para la pantalla 360
def senales(row):
    s = []
    if row.consulto_portabilidad: s.append("Consultó portabilidad")
    if row.tickets_falla_90d >= 3: s.append(f"{row.tickets_falla_90d} fallas en 90 días")
    if row.pct_datos_plan >= 0.95: s.append("Datos al límite del plan")
    if row.tendencia_minutos <= -0.08: s.append("Cae el uso de minutos")
    if row.es_pospago and 0 <= row.meses_para_vencer <= 2: s.append("Contrato por vencer")
    if not row.es_pospago and row.dias_entre_recargas >= 25: s.append("Recargas cada vez más espaciadas")
    if row.compras_app_90d >= 3: s.append("Compra paquetes en la app")
    if row.plan_familiar: s.append("Plan familiar")
    return " · ".join(s[:3]) if s else "Sin alertas"

c360["senales_360"] = [senales(x) for x in c360.itertuples()]
c360 = c360.round({"minutos_prom": 0, "datos_prom_gb": 2, "gasto_prom": 0, "tendencia_minutos": 3,
                   "monto_recarga_prom": 0, "dias_entre_recargas": 1})
datos.guardar(c360, "cliente_360")
print(c360[datos.FEATURES].describe().T[["mean", "min", "max"]].round(2))
