"""Explicaciones en lenguaje de negocio de cada decisión."""
from . import config

NOMBRE_OFERTA = {k: v["nombre"] for k, v in config.OFERTAS.items()}


def razon(c: dict) -> str:
    """Explica en una frase por qué el cliente quedó en su segmento (para la app y el agente)."""
    seg, o = c["segmento"], c["mejor_oferta"]
    if seg == "Persuadible":
        li, ls = c[f"uplift_{o}_li"] * 100, c[f"uplift_{o}_ls"] * 100
        return (f"Persuadible: {NOMBRE_OFERTA[o]} sube {c['uplift_mejor'] * 100:.0f} pp su probabilidad de quedarse "
                f"(IC 95%: {li:.0f} a {ls:.0f} pp). Ganancia esperada RD$ {c['valor_neto_mejor']:,.0f} "
                f"por un costo de RD$ {c['costo_mejor']:,.0f}.")
    if seg == "Causa perdida":
        detalle = []
        for k, v in config.OFERTAS.items():
            costo = v["costo_fijo"] + v["costo_pct_arpu"] * c["arpu"]
            gana = c[f"uplift_{k}"] * c["valor_si_se_queda"]
            if c[f"uplift_{k}_li"] <= 0:
                detalle.append(f"{v['nombre']}: efecto no seguro (IC 95% incluye 0)")
            else:
                detalle.append(f"{v['nombre']}: recupera RD$ {gana:,.0f} y cuesta RD$ {costo:,.0f}")
        return (f"Causa perdida: probabilidad de irse {c['p_churn_90d']:.0%} y ninguna oferta lo retiene de forma "
                f"segura y rentable ({'; '.join(detalle)}). No conviene invertir en oferta; atender la causa "
                f"(por ejemplo, fallas de red).")
    if seg == "No contactar":
        return "No contactar: el modelo estima que una oferta le baja la probabilidad de quedarse. Mejor no llamar su atención."
    return f"Leal: probabilidad de irse {c['p_churn_90d']:.0%}. Se queda sin oferta; darle una sería gasto."
