"""Paso 1: genera la base sintética de la telco.

Por qué sintética: la demo no usa datos del cliente. El generador además
conoce el "efecto real" de cada oferta en cada cliente, así que en la demo se
puede comprobar que el modelo causal encontró a quien debía (Gabo, Laura...).

Tablas que produce (Parquet en data/):
  perfil_clientes   datos de contrato y CRM (1 fila por cliente)
  uso_mensual       minutos, datos y gasto por mes (6 meses)
  recargas          eventos de recarga de prepago
  tickets_falla     tickets de falla de red de los últimos 90 días
  campana_piloto    campaña histórica ALEATORIZADA (control, bono, descuento, equipo)
  historial_churn   quién se fue en 90 días entre los que no estuvieron en el piloto
  verdad_simulador  efecto real de cada oferta (solo para validar, no lo ven los modelos)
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

rng = np.random.default_rng(config.SEMILLA)
N = config.N_CLIENTES


def sig(x):
    return 1 / (1 + np.exp(-x))


print(f"Generando {N:,} clientes sintéticos...")

# ---------------------------------------------------------------- perfil
es_pos = (rng.random(N) < 0.45).astype(int)
antig = np.clip(rng.gamma(2.2, 20, N), 1, 240).round().astype(int)
edad = np.clip(rng.normal(38, 12, N), 18, 80).round().astype(int)
provincias = np.array(["Santo Domingo", "Distrito Nacional", "Santiago", "La Vega", "San Cristóbal",
                       "Puerto Plata", "La Romana", "San Pedro de Macorís", "Duarte", "La Altagracia"])
prov_peso = np.array([.24, .16, .14, .07, .08, .06, .06, .06, .06, .07])
provincia = rng.choice(provincias, N, p=prov_peso)
# calidad de red por provincia (más fallas en algunas)
fallas_base = dict(zip(provincias, [0.9, 0.7, 0.8, 1.4, 1.1, 1.6, 1.3, 1.2, 1.5, 1.0]))
lambda_fallas = np.vectorize(fallas_base.get)(provincia)

plan_gb = np.where(es_pos == 1, rng.choice([10, 15, 30, 50], N, p=[.3, .35, .25, .1]),
                   rng.choice([2, 4, 8], N, p=[.45, .4, .15])).astype(int)
arpu = np.where(es_pos == 1,
                np.vectorize(lambda g: {10: 1200, 15: 1650, 30: 2400, 50: 3300}.get(g, 0), otypes=[float])(plan_gb) * rng.normal(1, .08, N),
                rng.gamma(4, 110, N) + 150).round(0)
pct_datos = np.clip(rng.beta(5, 2.2, N) * 1.05, 0.05, 1.25)
minutos_base = np.clip(rng.gamma(2.5, 90, N), 10, 2000)
tendencia = np.clip(rng.normal(-0.02, 0.09, N), -0.45, 0.25)  # cambio relativo mensual
dias_recarga = np.where(es_pos == 0, np.clip(rng.gamma(3, 5.5, N), 3, 60), np.nan)
tickets = rng.poisson(lambda_fallas * np.where(rng.random(N) < .15, 2.5, 1))
portab = (rng.random(N) < sig(-3.4 + 0.55 * tickets + 0.9 * (tendencia < -0.12))).astype(int)
compras_app = rng.poisson(np.where(es_pos == 1, 0.8, 1.6) * rng.gamma(1.2, 1, N))
plan_fam = ((es_pos == 1) & (rng.random(N) < 0.25)).astype(int)
meses_vencer = np.where(es_pos == 1, rng.integers(0, 25, N), np.nan)
antig_equipo = rng.integers(1, 49, N)

# Clientes con nombre (fila 0..5) para la historia de la demo
demo = {
    # Gabo: pospago de alto valor, muchas fallas, ya consultó portabilidad -> se va aunque le den un iPhone
    0: dict(es_pos=1, antig=72, plan_gb=30, arpu=3150, pct=0.6, tend=-0.18, tickets=5, portab=1, compras=0, fam=0, vencer=5, equipo=40, edad=41, prov="La Vega"),
    # Laura: pospago, datos al límite -> el bono de datos la retiene
    1: dict(es_pos=1, antig=48, plan_gb=15, arpu=2350, pct=1.12, tend=-0.08, tickets=1, portab=0, compras=1, fam=0, vencer=8, equipo=14, edad=33, prov="Santo Domingo"),
    # Omar: pospago, plan familiar, 9 años -> leal, no necesita oferta
    2: dict(es_pos=1, antig=108, plan_gb=30, arpu=2600, pct=0.55, tend=0.02, tickets=0, portab=0, compras=3, fam=1, vencer=14, equipo=10, edad=52, prov="Santiago"),
    # Pedro: contrato vence ya, sin uso de la app -> contactarlo le recuerda que puede irse
    3: dict(es_pos=1, antig=36, plan_gb=10, arpu=1650, pct=0.45, tend=-0.04, tickets=0, portab=0, compras=0, fam=0, vencer=1, equipo=20, edad=45, prov="Distrito Nacional"),
    # Carla: prepago, recargas cada vez más espaciadas -> responde a descuento en recarga
    4: dict(es_pos=0, antig=24, plan_gb=4, arpu=780, pct=0.7, tend=-0.12, tickets=1, portab=0, compras=1, fam=0, vencer=np.nan, equipo=30, edad=27, prov="San Cristóbal"),
    # Nico: prepago, compra paquetes en la app -> leal
    5: dict(es_pos=0, antig=60, plan_gb=8, arpu=820, pct=0.6, tend=0.05, tickets=0, portab=0, compras=6, fam=0, vencer=np.nan, equipo=12, edad=30, prov="Puerto Plata"),
}
for i, d in demo.items():
    es_pos[i], antig[i], plan_gb[i], arpu[i], pct_datos[i] = d["es_pos"], d["antig"], d["plan_gb"], d["arpu"], d["pct"]
    tendencia[i], tickets[i], portab[i], compras_app[i], plan_fam[i] = d["tend"], d["tickets"], d["portab"], d["compras"], d["fam"]
    meses_vencer[i], antig_equipo[i], edad[i], provincia[i] = d["vencer"], d["equipo"], d["edad"], d["prov"]
dias_recarga[4], dias_recarga[5] = 31.0, 8.0
for i in (0, 1, 2, 3):
    dias_recarga[i] = np.nan

ids = np.array([f"C{i + 1:07d}" for i in range(N)])
nombres = np.array(["Ana", "José", "María", "Luis", "Carmen", "Juan", "Rosa", "Pedro", "Yokasta", "Ramón",
                    "Francisca", "Miguel", "Altagracia", "Rafael", "Yesenia", "Manuel", "Esther", "Wilson",
                    "Daniela", "Andrés", "Sofía", "Héctor", "Paola", "Félix", "Lucía", "Starlin", "Gabriela", "Edwin"])
iniciales = np.array(list("ABCDFGHJLMNPRSTV"))
nombre = np.char.add(np.char.add(rng.choice(nombres, N), " "), np.char.add(rng.choice(iniciales, N), "."))
for cid, nom in config.CLIENTES_DEMO.items():
    nombre[int(cid[1:]) - 1] = nom
msisdn = np.char.add(rng.choice(["809", "829", "849"], N), np.char.add("-***-", np.char.zfill(rng.integers(0, 10000, N).astype(str), 4)))

perfil = pd.DataFrame({
    "cliente_id": ids, "nombre": nombre, "msisdn_enmascarado": msisdn,
    "linea": np.where(es_pos == 1, "Pospago", "Prepago"), "provincia": provincia,
    "edad": edad, "antiguedad_meses": antig, "plan_gb": plan_gb,
    "cargo_plan": np.where(es_pos == 1, arpu, np.nan),
    "plan_familiar": plan_fam, "meses_para_vencer": meses_vencer,
    "antiguedad_equipo_meses": antig_equipo, "consulto_portabilidad": portab,
    "compras_app_90d": compras_app,
})

# --------------------------------------------------------- verdad causal
# Probabilidad real de irse en 90 días (sin oferta)
z = (-3.05 + 0.42 * tickets + 1.5 * portab + 4.0 * np.clip(-tendencia, 0, None)
     + 1.1 * (pct_datos > 0.95) - 0.006 * antig - 0.9 * plan_fam - 0.12 * compras_app
     + np.where(es_pos == 0, 0.05 * np.nan_to_num(dias_recarga - 15), 0)
     + np.where(es_pos == 1, 0.9 * (np.nan_to_num(meses_vencer, nan=12) <= 2), 0)
     + rng.normal(0, 0.35, N) * (np.arange(N) >= 6))  # sin ruido para los 6 clientes de la demo
p_churn = sig(z)
# "Causa perdida": problema de red + ya está comparando -> ninguna oferta lo arregla
perdido = sig(2.2 * (tickets - 3.2)) * portab
rescatable = p_churn * (1 - perdido)
tau_bono = 0.85 * rescatable * sig((pct_datos - 0.85) * 14)
tau_desc = (0.65 * rescatable * (es_pos == 0) * sig((np.nan_to_num(dias_recarga) - 20) / 3.5)
            + 0.30 * rescatable * (es_pos == 1) * (arpu < 1700))
tau_equipo = 0.75 * rescatable * (es_pos == 1) * sig((antig_equipo - 24) / 4)
# "No contactar": contrato por vencer y poco vínculo -> el contacto le recuerda que puede irse
dormido = ((es_pos == 1) & (np.nan_to_num(meses_vencer, nan=12) <= 3) & (compras_app <= 1) & (tickets <= 1)).astype(float)
for tau in (tau_bono, tau_desc, tau_equipo):
    tau -= 0.12 * dormido
taus = np.vstack([np.zeros(N), tau_bono, tau_desc, tau_equipo]).T  # efecto sobre prob. de QUEDARSE
p_queda = np.clip((1 - p_churn)[:, None] + taus, 0.001, 0.999)

verdad = pd.DataFrame({"cliente_id": ids, "p_churn_real": p_churn, "uplift_real_bono": tau_bono,
                       "uplift_real_descuento": tau_desc, "uplift_real_equipo": tau_equipo,
                       "es_causa_perdida_real": (perdido > 0.5).astype(int), "es_no_contactar_real": dormido.astype(int)})

# -------------------------------------------------------- campaña piloto (RCT)
piloto_idx = rng.choice(np.arange(6, N), config.N_PILOTO, replace=False)  # los 6 de la demo no están en el piloto
t = rng.integers(0, 4, config.N_PILOTO)
retenido = (rng.random(config.N_PILOTO) < p_queda[piloto_idx, t]).astype(int)
piloto = pd.DataFrame({"cliente_id": ids[piloto_idx], "tratamiento": t,
                       "oferta": np.array(config.TRATAMIENTOS)[t], "retenido_90d": retenido})

mask_hist = np.ones(N, bool)
mask_hist[piloto_idx] = False
hist = pd.DataFrame({"cliente_id": ids[mask_hist],
                     "churn_90d": (rng.random(mask_hist.sum()) < p_churn[mask_hist]).astype(int)})

# ---------------------------------------------------------------- uso mensual
meses = np.arange(config.MESES_USO)
rel = 1 + tendencia[:, None] * (meses[None, :] - (config.MESES_USO - 1))
minutos = np.clip(minutos_base[:, None] * rel * rng.normal(1, .1, (N, config.MESES_USO)), 0, None)
datos_gb = np.clip(plan_gb[:, None] * pct_datos[:, None] * rng.normal(1, .08, (N, config.MESES_USO)), 0, None)
gasto = np.where(es_pos[:, None] == 1, arpu[:, None] * np.ones((1, config.MESES_USO)),
                 arpu[:, None] * rel * rng.normal(1, .12, (N, config.MESES_USO)))
periodos = pd.period_range("2026-06", periods=config.MESES_USO, freq="M").astype(str)
uso = pd.DataFrame({
    "cliente_id": np.repeat(ids, config.MESES_USO), "periodo": np.tile(periodos, N),
    "minutos": minutos.ravel().round(0), "datos_gb": datos_gb.ravel().round(2), "gasto": np.clip(gasto, 0, None).ravel().round(0),
})

# ---------------------------------------------------------------- recargas (prepago)
pre = np.where(es_pos == 0)[0]
VENTANA = 180
# los que se están yendo dejaron de recargar hace un tiempo
fin_actividad = np.where(rng.random(len(pre)) < p_churn[pre] * 1.6, rng.uniform(60, 170, len(pre)), VENTANA)
fin_actividad[:2] = [175, 180]  # Carla y Nico (filas 4 y 5) siguen activos
inicio = rng.uniform(0, dias_recarga[pre])
n_rec = np.maximum(np.floor((fin_actividad - inicio) / dias_recarga[pre]).astype(int) + 1, 1)
rep = np.repeat(np.arange(len(pre)), n_rec)
k = np.arange(len(rep)) - np.repeat(np.cumsum(n_rec) - n_rec, n_rec)  # posición dentro del cliente
dia = np.clip(inicio[rep] + k * dias_recarga[pre][rep] * rng.normal(1, .12, len(rep)), 0, VENTANA - 1).astype(int)
monto_medio = arpu[pre] / (30 / dias_recarga[pre])
recargas = pd.DataFrame({
    "cliente_id": ids[pre][rep], "dia": dia,
    "monto": np.clip(monto_medio[rep] * rng.normal(1, .2, len(rep)), 50, None).round(-1),
}).sort_values(["cliente_id", "dia"])
recargas["fecha"] = pd.Timestamp("2026-06-01") + pd.to_timedelta(recargas["dia"], unit="D")
recargas = recargas.drop(columns="dia")

# ---------------------------------------------------------------- tickets de falla
con_t = np.where(tickets > 0)[0]
rep_t = np.repeat(con_t, tickets[con_t])
tk = pd.DataFrame({
    "cliente_id": ids[rep_t],
    "fecha": pd.Timestamp("2026-09-03") + pd.to_timedelta(rng.integers(0, 90, len(rep_t)), unit="D"),
    "tipo": rng.choice(["Sin señal", "Llamadas caídas", "Datos lentos", "Falla de facturación"], len(rep_t), p=[.35, .3, .3, .05]),
    "provincia": provincia[rep_t],
})

for df, nom in [(perfil, "perfil_clientes"), (uso, "uso_mensual"), (recargas, "recargas"), (tk, "tickets_falla"),
                (piloto, "campana_piloto"), (hist, "historial_churn"), (verdad, "verdad_simulador")]:
    datos.guardar(df, nom)

print(f"Churn real promedio 90 días: {p_churn.mean():.1%}")
print(f"Retención en el piloto por oferta:\n{piloto.groupby('oferta')['retenido_90d'].mean().round(3)}")
