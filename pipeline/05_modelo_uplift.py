"""Paso 5: modelo causal de uplift (qué oferta cambia la decisión de cada cliente).

Por qué causal y no solo churn: el churn dice que Gabo se va; el uplift dice
que se va aunque le den un iPhone, así que no conviene gastar en él. Y dice que
Omar y Nico se quedan sin oferta, así que tampoco.

Datos: la campaña piloto, donde la oferta se asignó AL AZAR (RCT). Eso permite
estimar el efecto causal sin sesgo.

Reglas del método:
  - discrete_outcome=True (el resultado es binario: se quedó o no).
  - model_t / model_propensity = DummyClassifier (en un RCT la asignación no depende de X).
  - Selección del modelo por R-Score (RScorer).
  - El split 70/30 se usa SOLO para R-Score y valor de política; el modelo final
    se entrena con el 100% de los datos del piloto.
  - .flatten() en todas las llamadas a .effect().
"""
import os
import sys
import time
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

import joblib
import numpy as np
import pandas as pd
from econml.dml import CausalForestDML, LinearDML
from econml.dr import DRLearner
from econml.score import RScorer
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import train_test_split

from retencion import config, datos, segmentos
from retencion.politica import evaluate_policy_rct

c360 = datos.leer("cliente_360")
piloto = datos.leer("campana_piloto").merge(c360, on="cliente_id")
X = piloto[datos.FEATURES].to_numpy(float)
T = piloto["tratamiento"].to_numpy()
Y = piloto["retenido_90d"].to_numpy()
print(f"Piloto: {len(piloto):,} clientes · retención por oferta:\n{piloto.groupby('oferta')['retenido_90d'].mean().round(3)}")

S = config.SEMILLA
lgbc = lambda: LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=200, random_state=S, verbose=-1)


def candidatos():
    return {
        "CausalForestDML": CausalForestDML(model_y=lgbc(), model_t=DummyClassifier(strategy="prior"),
                                          discrete_treatment=True, discrete_outcome=True,
                                          n_estimators=400, min_samples_leaf=25, max_depth=12, random_state=S),
        "DRLearner": DRLearner(model_regression=lgbc(), model_propensity=DummyClassifier(strategy="prior"),
                               model_final=LGBMRegressor(n_estimators=150, learning_rate=0.05, num_leaves=15,
                                                         min_child_samples=300, random_state=S, verbose=-1),
                               discrete_outcome=True, random_state=S),
        "LinearDML": LinearDML(model_y=lgbc(), model_t=DummyClassifier(strategy="prior"),
                               discrete_treatment=True, discrete_outcome=True, random_state=S),
    }


# ---------- 1) Evaluación: entrenar en 70%, R-Score en 30%
idx_tr, idx_va = train_test_split(np.arange(len(Y)), test_size=0.30, random_state=S, stratify=T)
scorer = RScorer(model_y=lgbc(), model_t=DummyClassifier(strategy="prior"),
                 discrete_treatment=True, discrete_outcome=True, cv=3, random_state=S)
scorer.fit(Y[idx_va], T[idx_va], X=X[idx_va])

ajustados, scores = {}, {}
for nombre, est in candidatos().items():
    t0 = time.time()
    est.fit(Y[idx_tr], T[idx_tr], X=X[idx_tr])
    ajustados[nombre] = est
    scores[nombre] = scorer.score(est)
    print(f"  {nombre:16s} R-Score = {scores[nombre]:.4f}  ({time.time() - t0:.0f}s)")
mejor = max(scores, key=scores.get)
print(f"Modelo elegido por R-Score: {mejor}")


def efectos(est, Xm):
    return np.column_stack([est.effect(Xm, T0=0, T1=k).flatten() for k in range(1, len(config.TRATAMIENTOS))])


def agregar_efectos(df, est, Xm, nombre_est):
    """Agrega uplift_<oferta> y su IC 95% (_li, _ls) al DataFrame.

    El intervalo sirve para no gastar donde el modelo no está seguro (ej.: Gabo)
    y para detectar a quién el contacto le hace daño. Se calcula por lotes.
    """
    tau = efectos(est, Xm)
    for j, k in enumerate(config.OFERTAS):
        df[f"uplift_{k}"] = tau[:, j].round(4)
    try:
        for j, k in enumerate(config.OFERTAS, start=1):
            li, ls = [], []
            for a in range(0, len(Xm), 20_000):
                l, h = est.effect_interval(Xm[a:a + 20_000], T0=0, T1=j, alpha=0.05)
                li.append(l.flatten()); ls.append(h.flatten())
            df[f"uplift_{k}_li"] = np.concatenate(li).round(4)
            df[f"uplift_{k}_ls"] = np.concatenate(ls).round(4)
    except Exception as e:
        print(f"AVISO: {nombre_est} no da intervalos ({e}). Se usa el valor puntual como límite.")
        for k in config.OFERTAS:
            df[f"uplift_{k}_li"] = df[f"uplift_{k}"]
            df[f"uplift_{k}_ls"] = df[f"uplift_{k}"]
    return df


# ---------- 2) Valor de la política en el 30% de validación
# Política = las reglas de negocio de segmentos.asignar: oferta solo a persuadibles rentables
va = piloto.iloc[idx_va][["cliente_id", "arpu"]].merge(datos.leer("pred_clv"), on="cliente_id", how="left")
va = va.merge(datos.leer("pred_churn"), on="cliente_id", how="left")
va = agregar_efectos(va, ajustados[mejor], X[idx_va], mejor)
asig = segmentos.asignar(va)
mapa_t = {k: i for i, k in enumerate(config.TRATAMIENTOS)}
politica = asig["mejor_oferta"].map(lambda o: mapa_t.get(o, 0)).to_numpy()
pv = evaluate_policy_rct(Y[idx_va], T[idx_va], politica)
print(f"Valor de política (retención): {pv['policy_value']:.4f} vs control {pv['control_value']:.4f} "
      f"· trata al {pv['pct_tratados']:.1%}")

# ---------- 3) Modelo final con el 100% del piloto
final = candidatos()[mejor]
final.fit(Y, T, X=X)
config.asegurar_directorios()
joblib.dump(final, config.MODELOS_DIR / "uplift_causal.joblib")

out = agregar_efectos(pd.DataFrame({"cliente_id": c360["cliente_id"]}), final,
                      c360[datos.FEATURES].to_numpy(float), mejor)
datos.guardar(out, "pred_uplift")

# ---------- 4) Validación contra la verdad del simulador (solo posible con datos sintéticos)
v = datos.leer("verdad_simulador")
corr = {k: float(np.corrcoef(out[f"uplift_{k}"], v[f"uplift_real_{k}"])[0, 1]) for k in config.OFERTAS}
print("Correlación uplift estimado vs real:", {k: round(c, 3) for k, c in corr.items()})

met = {"modelo_uplift": mejor, **{f"r_score_{k}": round(s, 5) for k, s in scores.items()},
       "policy_value": round(pv["policy_value"], 4), "control_value": round(pv["control_value"], 4),
       "pct_tratados_politica": round(pv["pct_tratados"], 4),
       **{f"corr_real_{k}": round(c, 3) for k, c in corr.items()}}
pd.DataFrame({"metrica": list(met), "valor": list(met.values())}).to_csv(config.MODELOS_DIR / "metricas_uplift.csv", index=False)
