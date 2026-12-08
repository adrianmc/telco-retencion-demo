"""Evaluación de políticas de ofertas sobre datos aleatorizados (RCT).

Como el piloto asignó ofertas al azar, el valor de cualquier política se estima
sin sesgo con ponderación por probabilidad inversa (IPW): de los clientes que
por azar recibieron justo lo que la política habría elegido, cuántos se quedaron.
"""
import numpy as np


def evaluate_policy_rct(y, t, politica, propensiones=None, costos=None, clv=None):
    """Devuelve un dict. Uso: pv = evaluate_policy_rct(...); pv['policy_value'].

    y: retenido (0/1); t: tratamiento recibido (0..K); politica: tratamiento que la política elige.
    propensiones: prob. de recibir cada tratamiento (por defecto, uniforme).
    """
    y, t, politica = np.asarray(y), np.asarray(t), np.asarray(politica)
    k = int(max(t.max(), politica.max())) + 1
    p = np.full(k, 1 / k) if propensiones is None else np.asarray(propensiones)
    coincide = (t == politica).astype(float)
    w = coincide / p[t]
    valor = float(np.sum(w * y) / np.sum(w))  # IPW normalizado (Hajek)
    control = float(y[t == 0].mean())
    out = {
        "policy_value": valor,
        "control_value": control,
        "lift_vs_control": valor - control,
        "pct_tratados": float((politica > 0).mean()),
        "n_coincidencias": int(coincide.sum()),
    }
    for j in range(1, k):  # políticas de referencia: dar la misma oferta a todos
        out[f"todos_t{j}_value"] = float(y[t == j].mean())
    return out
