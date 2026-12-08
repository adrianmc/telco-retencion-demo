"""Retención inteligente · Application de Cloudera AI (Streamlit).

Cuatro pantallas, igual que el mockup:
  1. Cliente 360 y CLV        2. Segmentación y campaña
  3. Asistente agéntico      4. Mensajes en la app
Vista extra ?vista=descarga&presupuesto=...&ofertas=...  (el enlace que entrega el agente).
"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from retencion import config, datos, explicar, mensajes, optimizador

st.set_page_config(page_title="Retención inteligente · Telco RD", layout="wide", initial_sidebar_state="expanded")

MIDNIGHT, PERI, NARANJA = "#100045", "#5555F9", "#FF550C"
st.markdown(f"""
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
html, body, [class*="css"], .stMarkdown, .stButton button {{ font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }}
[data-testid="stSidebar"] {{ background: {MIDNIGHT}; }}
[data-testid="stSidebar"] * {{ color: #FFFFFF !important; }}
h1, h2, h3 {{ color: {MIDNIGHT}; }}
.kpi {{ background:#FFFFFF; border:1px solid #E6E5F0; border-radius:14px; padding:16px 18px; }}
.kpi .l {{ font-size:13px; color:#5B5A72; }} .kpi .v {{ font-size:28px; font-weight:800; color:{MIDNIGHT}; margin-top:4px; }}
.seg {{ background:#FFFFFF; border:1px solid #E6E5F0; border-radius:14px; padding:16px 18px; min-height:150px; }}
.seg .t {{ font-size:13px; font-weight:700; text-transform:uppercase; letter-spacing:.06em; }}
.seg .n {{ font-size:30px; font-weight:800; color:{MIDNIGHT}; margin:4px 0; }}
.seg .d {{ font-size:14px; color:#5B5A72; line-height:1.45; }}
.nota {{ background:#FFF1EA; color:#7A2E0B; border-radius:12px; padding:14px 16px; font-size:15px; line-height:1.5; }}
.phone {{ width:100%; max-width:260px; height:520px; border-radius:38px; background:{MIDNIGHT}; padding:10px; box-sizing:border-box; margin:auto; }}
.screen {{ width:100%; height:100%; border-radius:30px; background:#FFFFFF; overflow:hidden; }}
.ph-head {{ padding:22px 16px 12px; background:#F3F3FF; }}
.ph-card {{ margin:14px 12px; border-radius:16px; padding:14px; }}
.stat {{ display:inline-block; width:41%; margin:0 1% 8px 5%; background:#F5F5FA; border-radius:12px; padding:8px; font-size:12px; }}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ datos
@st.cache_data(show_spinner="Cargando scores...")
def cargar():
    df = datos.leer("scores_clientes")
    msj = datos.leer("mensajes_app") if datos.ruta("mensajes_app").exists() else pd.DataFrame()
    met = {}
    for f in ("metricas_uplift.csv", "metricas_churn.csv"):
        p = config.MODELOS_DIR / f
        if p.exists():
            met.update(dict(pd.read_csv(p).values))
    verdad = datos.leer("verdad_simulador") if datos.ruta("verdad_simulador").exists() else None
    return df, msj, met, verdad


DF, MSJ, MET, VERDAD = cargar()
NOMBRE_OFERTA = {k: v["nombre"] for k, v in config.OFERTAS.items()}


def rd(x, millones=False):
    return f"RD$ {x / 1e6:,.1f} M" if millones else f"RD$ {x:,.0f}"


def kpi(col, etiqueta, valor, color=MIDNIGHT):
    col.markdown(f'<div class="kpi"><div class="l">{etiqueta}</div><div class="v" style="color:{color}">{valor}</div></div>',
                 unsafe_allow_html=True)


def descargas(sel, nombre):
    c1, c2 = st.columns(2)
    c1.download_button("Descargar CSV", sel.to_csv(index=False).encode("utf-8-sig"), f"{nombre}.csv", "text/csv",
                       width="stretch", type="primary")
    buf = io.BytesIO()
    sel.to_excel(buf, index=False, sheet_name="campana")
    c2.download_button("Descargar XLSX", buf.getvalue(), f"{nombre}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")


# ------------------------------------------------------------------ vista de descarga (enlace del agente)
qp = st.query_params
if qp.get("vista") == "descarga":
    pres = float(qp.get("presupuesto", 20_000_000))
    ofs = [o for o in qp.get("ofertas", ",".join(config.OFERTAS)).split(",") if o in config.OFERTAS]
    sel, res = optimizador.optimizar(DF, pres, ofs, qp.get("linea"), qp.get("provincia"))
    st.title("Lista de campaña generada por el asistente")
    st.caption(f"Presupuesto {rd(pres)} · Ofertas: {', '.join(NOMBRE_OFERTA[o] for o in ofs)}"
               + (f" · Línea {qp.get('linea')}" if qp.get("linea") else ""))
    c = st.columns(4)
    kpi(c[0], "Clientes objetivo", f"{res.get('clientes', 0):,}")
    kpi(c[1], "Costo", rd(res.get("costo_total", 0), True))
    kpi(c[2], "Retenidos incrementales", f"{res.get('retenidos_incrementales', 0):,.0f}")
    kpi(c[3], "Valor protegido", rd(res.get("valor_protegido", 0), True), PERI)
    st.write("")
    descargas(sel, "campana_retencion")
    st.dataframe(sel.head(200), width="stretch", hide_index=True)
    st.stop()

# ------------------------------------------------------------------ navegación
with st.sidebar:
    st.markdown("<div style='font-size:12px;letter-spacing:.12em;text-transform:uppercase;opacity:.75;font-weight:700'>"
                "Cloudera AI · Application</div><div style='font-size:22px;font-weight:800;margin:4px 0 18px'>"
                "Retención inteligente</div>", unsafe_allow_html=True)
    pagina = st.radio("Sección", ["1 · Cliente 360 y CLV", "2 · Segmentación y campaña",
                                  "3 · Asistente agéntico", "4 · Mensajes en la app"], label_visibility="collapsed")
    st.markdown("<div style='font-size:12px;opacity:.75;margin-top:30px'>Datos sintéticos · Iceberg en el lago<br>"
                "Modelos: churn, CLV y uplift causal</div>", unsafe_allow_html=True)

# ================================================================== 1. Cliente 360 y CLV
if pagina.startswith("1"):
    st.title("Cliente 360 y valor de vida (CLV)")
    st.caption("Quién vale más, quién está en riesgo de irse y cuánto valor está en juego ante la entrada de un nuevo operador.")
    linea = st.selectbox("Línea", ["Todas", "Pospago", "Prepago"])
    d = DF if linea == "Todas" else DF[DF["linea"] == linea]
    c = st.columns(4)
    kpi(c[0], "Clientes analizados", f"{len(d):,}")
    kpi(c[1], "Churn esperado 90 días", f"{d['p_churn_90d'].mean():.1%}")
    kpi(c[2], "CLV en riesgo", rd(d["clv_en_riesgo"].sum(), True), "#C2410C")
    kpi(c[3], "Persuadibles detectados", f"{(d['segmento'] == 'Persuadible').sum():,}", PERI)

    cols = {"nombre": "Cliente", "linea": "Línea", "antiguedad_meses": "Antigüedad (meses)", "clv_24m": "CLV 24m (RD$)",
            "valor_si_se_queda": "Valor si se queda (RD$)", "clv_en_riesgo": "CLV en riesgo (RD$)",
            "prob_churn_pct": "Prob. churn 90d", "segmento": "Segmento causal", "senales_360": "Señales 360"}
    formato = {"Prob. churn 90d": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
               **{c: st.column_config.NumberColumn(format="localized") for c in cols.values() if "(RD$)" in c}}
    d = d.assign(prob_churn_pct=(d["p_churn_90d"] * 100).round(1))

    st.subheader("Clientes de la historia")
    demo = d[d["cliente_id"].isin(config.CLIENTES_DEMO)]
    st.dataframe(demo[list(cols)].rename(columns=cols), width="stretch", hide_index=True, column_config=formato)

    st.subheader("Mayor valor en riesgo")
    top = d.nlargest(50, "clv_en_riesgo")
    st.dataframe(top[list(cols)].rename(columns=cols), width="stretch", hide_index=True, height=320, column_config=formato)

    st.subheader("Ficha de un cliente")
    opciones = [f"{n} ({i})" for i, n in config.CLIENTES_DEMO.items()]
    elegido = st.selectbox("Cliente", opciones + ["Otro (escriba el ID)"])
    cid = st.text_input("ID de cliente", "C0000010") if elegido.startswith("Otro") else elegido.split("(")[1][:-1]
    m = DF[DF["cliente_id"] == cid.strip().upper()]
    if m.empty:
        st.warning("Cliente no encontrado")
    else:
        r = m.iloc[0]
        a, b = st.columns([1, 1])
        a.markdown(f"**{r['nombre']}** · {r['linea']} · {r['provincia']} · {r['antiguedad_meses']} meses<br>"
                   f"Señales: {r['senales_360']}<br>Prob. de irse en 90 días: **{r['p_churn_90d']:.0%}** · "
                   f"CLV 24m: **{rd(r['clv_24m'])}** ({r['metodo_clv']}) · Valor si se queda: **{rd(r['valor_si_se_queda'])}**",
                   unsafe_allow_html=True)
        a.info(explicar.razon(r.to_dict()))
        up = pd.DataFrame({"Oferta": [NOMBRE_OFERTA[k] for k in config.OFERTAS],
                           "Efecto (pp)": [r[f"uplift_{k}"] * 100 for k in config.OFERTAS]}).set_index("Oferta")
        b.caption("Cuánto cambia su probabilidad de quedarse con cada oferta (puntos porcentuales)")
        b.bar_chart(up, color=PERI, horizontal=True)

# ================================================================== 2. Segmentación y campaña
elif pagina.startswith("2"):
    st.title("¿A quién retener, y con qué oferta?")
    st.caption("El modelo causal estima cuánto cambia la probabilidad de quedarse de cada cliente si recibe una oferta. "
               "Solo se invierte en quien cambia su decisión.")
    n = DF["segmento"].value_counts()
    textos = {
        "Persuadible": ("#3434C4", "Se van sin oferta y se quedan con ella. Aquí va el presupuesto. Ej.: Laura, Carla."),
        "Leal": ("#166534", "Se quedan con o sin oferta. Regalarles algo es gasto. Ej.: Omar, Nico."),
        "Causa perdida": ("#9A3412", "Se van aunque reciban un equipo nuevo. Ej.: Gabo."),
        "No contactar": ("#3F3E52", "El contacto les recuerda que pueden irse. Ej.: Pedro."),
    }
    cs = st.columns(4)
    for col, (seg, (color, desc)) in zip(cs, textos.items()):
        col.markdown(f'<div class="seg"><div class="t" style="color:{color}">{seg}</div>'
                     f'<div class="n">{n.get(seg, 0):,}</div><div class="d">{desc}</div></div>', unsafe_allow_html=True)

    st.subheader("Simulador de campaña")
    izq, der = st.columns([1, 1.3])
    with izq:
        opcion = st.radio("Oferta", ["Todas (el modelo elige)"] + [NOMBRE_OFERTA[k] for k in config.OFERTAS], horizontal=True)
        ofs = list(config.OFERTAS) if opcion.startswith("Todas") else [k for k, v in NOMBRE_OFERTA.items() if v == opcion]
        pres = st.slider("Presupuesto (RD$ millones)", 5, 60, 20, 5) * 1e6
        linea = st.selectbox("Línea ", ["Todas", "Pospago", "Prepago"])
    sel, res = optimizador.optimizar(DF, pres, ofs, None if linea == "Todas" else linea)
    with der:
        if not res.get("clientes"):
            st.warning("Con esta oferta no hay clientes donde el efecto sea seguro y rentable. "
                       "Ese también es un hallazgo: esa oferta no conviene como campaña de retención.")
        else:
            principal = max(res["por_oferta"], key=res["por_oferta"].get)
            mas = optimizador.campana_masiva(DF, res["costo_total"], principal, None if linea == "Todas" else linea)
            a, b = st.columns(2)
            a.markdown("**Campaña causal**")
            a.metric("Clientes objetivo", f"{res['clientes']:,}")
            a.metric("Retenidos incrementales", f"{res['retenidos_incrementales']:,.0f}")
            a.metric("Valor protegido", rd(res["valor_protegido"], True))
            b.markdown(f"**Campaña masiva** ({NOMBRE_OFERTA[principal]} al azar)")
            b.metric("Clientes objetivo", f"{mas['clientes']:,}")
            b.metric("Retenidos incrementales", f"{mas['retenidos_incrementales']:,.0f}")
            b.metric("Valor protegido", rd(mas["valor_protegido"], True))
            veces = res["retenidos_incrementales"] / max(mas["retenidos_incrementales"], 1)
            sobra = pres - res["costo_total"]
            extra = (f" Además, el modelo solo usa {rd(res['costo_total'], True)}: los {rd(sobra, True)} restantes "
                     f"irían a clientes donde la oferta no cambia nada." if sobra > 0.05 * pres else "")
            st.markdown(f'<div class="nota">Con el mismo gasto, la campaña causal retiene <b>{veces:.1f} veces</b> más clientes '
                        f'que una campaña masiva.{extra}</div>', unsafe_allow_html=True)
            st.write("")
            descargas(sel, "campana_retencion")
    if res.get("clientes"):
        st.dataframe(sel.head(100), width="stretch", hide_index=True)

    with st.expander("Calidad del modelo (para la audiencia técnica)"):
        st.markdown(
            f"- Modelo causal elegido por **R-Score**: **{MET.get('modelo_uplift', 's/d')}**\n"
            f"- R-Score por candidato: " + ", ".join(f"{k.replace('r_score_', '')} = {v}" for k, v in MET.items() if k.startswith("r_score_")) + "\n"
            f"- Retención con la política del modelo (validación, IPW): **{float(MET.get('policy_value', 0)):.1%}** vs "
            f"**{float(MET.get('control_value', 0)):.1%}** sin campaña\n"
            f"- AUC del modelo de churn: **{MET.get('auc_churn', 's/d')}**\n"
            f"- Como los datos son sintéticos, se conoce el efecto real: correlación estimado vs real = "
            + ", ".join(f"{k.replace('corr_real_', '')} {v}" for k, v in MET.items() if k.startswith("corr_real_")))
        if VERDAD is not None:
            comp = DF[DF["cliente_id"].isin(config.CLIENTES_DEMO)][["cliente_id", "nombre", "segmento"] + [f"uplift_{k}" for k in config.OFERTAS]]
            comp = comp.merge(VERDAD, on="cliente_id")
            st.dataframe(comp[["nombre", "segmento"] + [f"uplift_{k}" for k in config.OFERTAS] +
                              [f"uplift_real_{k}" for k in config.OFERTAS]].round(3), hide_index=True, width="stretch")

# ================================================================== 3. Asistente
elif pagina.startswith("3"):
    st.title("Asistente de retención")
    st.markdown("El asistente corre en **Cloudera AI Agent Studio**. Entiende preguntas en lenguaje natural y, para "
                "responder, llama a herramientas que consultan los modelos ya entrenados. **No inventa cifras**: cada "
                "número viene de la API de retención.")
    if config.AGENTE_URL:
        st.link_button("Abrir el asistente", config.AGENTE_URL, type="primary")
    else:
        st.warning("Configure la variable AGENTE_URL del proyecto con la URL de la Application del workflow.")
    st.subheader("Preguntas sugeridas para la demo")
    for p in ["¿Cuánto valor de clientes pospago está en riesgo y cuántos podemos retener con una oferta?",
              "Dame los clientes pospago de mayor valor que podríamos perder y que sí responderían a una oferta. "
              "Presupuesto de RD$ 20 millones. Quiero la lista para descargar.",
              "¿Por qué no le damos un equipo nuevo a Gabo?",
              "Redacta el mensaje de la app para Laura."]:
        st.code(p, language=None)
    st.subheader("Herramientas del agente")
    st.table(pd.DataFrame({
        "Herramienta": ["consultar_cliente_360", "optimizar_campana", "exportar_lista", "redactar_mensaje"],
        "Qué hace": ["Resumen de la base, clientes de mayor riesgo o ficha de un cliente",
                     "Elige clientes y oferta dentro del presupuesto y compara con una campaña masiva",
                     "Devuelve el enlace para descargar la lista en CSV o XLSX",
                     "Redacta el mensaje de la app según el segmento y la oferta"]}))

# ================================================================== 4. Mensajes
else:
    st.title("El mismo momento en la app, mensajes distintos")
    st.caption("El segmento causal decide si hay oferta y cuál. El LLM redacta el texto con el perfil 360, "
               "dentro de reglas de marca y sin datos sensibles.")

    def telefono(c, m):
        estilos = {"bono": (PERI, "#FFFFFF"), "descuento": (MIDNIGHT, "#FFFFFF")}
        fondo, texto = estilos.get(c["mejor_oferta"], ("#F3F3FF", MIDNIGHT) if c["segmento"] == "Leal" else ("#F5F5F7", "#1B1A33"))
        boton = (f'<div style="display:inline-block;margin-top:10px;background:#FFFFFF;color:{MIDNIGHT};font-weight:700;'
                 f'font-size:13px;border-radius:999px;padding:8px 14px">{m["boton"]}</div>') if m.get("boton") else ""
        tarjeta = (f'<div class="ph-card" style="background:{fondo};color:{texto}"><div style="font-size:16px;font-weight:800;'
                   f'line-height:1.3">{m["titulo"]}</div><div style="font-size:13px;line-height:1.45;margin-top:6px">{m["cuerpo"]}</div>{boton}</div>'
                   if m.get("titulo") else '<div class="ph-card" style="background:#F5F5F7;color:#5B5A72;font-size:13px">Sin mensaje proactivo</div>')
        return (f'<div class="phone"><div class="screen"><div class="ph-head"><div style="font-size:12px;color:#5B5A72">Mi Telco</div>'
                f'<div style="font-size:19px;font-weight:800;color:{MIDNIGHT}">Hola, {c["nombre"].split()[0]}</div>'
                f'<div style="font-size:13px;color:#5B5A72">{c["linea"]} · Plan {c["plan_gb"]} GB</div></div>{tarjeta}'
                f'<div class="stat">Datos<br><b>{c["datos_prom_gb"]:.1f} GB</b></div><div class="stat">Minutos<br><b>{c["minutos_prom"]:.0f}</b></div>'
                f'<div class="ph-card" style="background:#F5F5FA;font-size:13px;font-weight:600">Comprar paquetes</div></div></div>')

    cuatro = ["C0000002", "C0000005", "C0000003", "C0000001"]  # Laura, Carla, Omar, Gabo
    cols = st.columns(4)
    for col, cid in zip(cols, cuatro):
        c = DF[DF["cliente_id"] == cid].iloc[0].to_dict()
        fila = MSJ[MSJ["cliente_id"] == cid] if not MSJ.empty else pd.DataFrame()
        m = fila.iloc[0].to_dict() if not fila.empty else mensajes.generar(c, usar_llm=False)
        col.markdown(telefono(c, m), unsafe_allow_html=True)
        col.markdown(f"<div style='text-align:center;margin-top:10px'><b>{c['segmento']}</b><br>"
                     f"<span style='font-size:13px;color:#5B5A72'>{NOMBRE_OFERTA.get(c['mejor_oferta'], 'Sin oferta')} · "
                     f"texto: {m.get('fuente', '')}</span></div>", unsafe_allow_html=True)

    st.subheader("Generar en vivo")
    st.caption("Pedro (No contactar) no recibe mensaje proactivo: la regla se aplica antes de llamar al LLM.")
    cid = st.text_input("ID de cliente", "C0000002")
    if st.button("Generar mensaje con el LLM", type="primary"):
        m = DF[DF["cliente_id"] == cid.strip().upper()]
        if m.empty:
            st.warning("Cliente no encontrado")
        else:
            c = m.iloc[0].to_dict()
            with st.spinner("Redactando..."):
                r = mensajes.generar(c)
            a, b = st.columns([1, 2])
            a.markdown(telefono(c, r), unsafe_allow_html=True)
            b.json({"segmento": c["segmento"], "oferta": NOMBRE_OFERTA.get(c["mejor_oferta"], "Sin oferta"), **r})
