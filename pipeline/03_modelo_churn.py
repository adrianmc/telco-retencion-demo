"""Paso 3: modelo de propensión a irse (churn a 90 días).

Por qué: el churn dice QUIÉN se va, y alimenta la supervivencia del CLV.
Ojo: no dice si una oferta lo retiene; eso lo responde el modelo causal (paso 5).
Se entrena con clientes que NO estuvieron en la campaña piloto (sin tratamiento).
"""
import os
import sys
from pathlib import Path

try:
    _RAIZ = Path(__file__).resolve().parents[1]
except NameError:  # Models, Jobs y Applications de Cloudera AI ejecutan el archivo en un kernel sin __file__
    _RAIZ = Path(os.environ.get("DEMO_RAIZ", "/home/cdsw"))
sys.path.insert(0, str(_RAIZ))

import joblib
import lightgbm as lgb
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from retencion import config, datos

c360 = datos.leer("cliente_360")
hist = datos.leer("historial_churn")
df = c360.merge(hist, on="cliente_id")
X, y = df[datos.FEATURES], df["churn_90d"]

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=config.SEMILLA, stratify=y)
params = dict(n_estimators=400, learning_rate=0.05, num_leaves=31, min_child_samples=100,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=config.SEMILLA, verbose=-1)
m = lgb.LGBMClassifier(**params).fit(X_tr, y_tr)
auc = roc_auc_score(y_te, m.predict_proba(X_te)[:, 1])
print(f"AUC en prueba: {auc:.3f}")

# Modelo final con todos los datos históricos
m = lgb.LGBMClassifier(**params).fit(X, y)
config.asegurar_directorios()
joblib.dump(m, config.MODELOS_DIR / "churn_lgbm.joblib")

out = c360[["cliente_id"]].copy()
out["p_churn_90d"] = m.predict_proba(c360[datos.FEATURES])[:, 1].round(4)
datos.guardar(out, "pred_churn")
imp = pd.Series(m.feature_importances_, index=datos.FEATURES).sort_values(ascending=False)
print("Variables más importantes:\n", imp.head(8))
pd.DataFrame({"metrica": ["auc_churn"], "valor": [round(auc, 4)]}).to_csv(config.MODELOS_DIR / "metricas_churn.csv", index=False)
