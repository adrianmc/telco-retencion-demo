# Retención inteligente · Demo Telco RD en Cloudera AI

CLV + Cliente 360 + campañas causales (uplift), con un asistente agéntico encima. Todo dentro de Cloudera AI.

**Empieza por `GUIA_CONSTRUCCION.md`** (construcción paso a paso). Para la sesión: `GUION_DEMO.md`.

## Estructura

```
retencion/            paquete compartido (config, datos, segmentos, optimizador, mensajes, explicaciones)
pipeline/             01 a 07: datos sintéticos -> 360 -> churn -> CLV -> uplift -> scores -> mensajes
                      08: publicar tablas como Iceberg (opcional, requiere Spark)
                      run_all.py: ejecuta 01 a 07
api/retencion_api.py  Model de CAI (función predecir): resumen, top_riesgo, cliente, campana, mensaje
app/                  Application de Streamlit (4 pantallas + vista de descarga)
agent_studio/         4 herramientas (tool.py + requirements.txt) y configuración del agente
.streamlit/           tema con la paleta de Cloudera
```

## Inicio rápido (en una sesión de CAI, Python 3.11, 4 vCPU / 16 GiB)

```
pip install -r requirements.txt
python pipeline/run_all.py
```

## Variables de entorno del proyecto

| Variable | Para qué | Cuándo |
|---|---|---|
| `LLM_BASE_URL` | Endpoint de AI Inference hasta `/v1` | Fase 6 |
| `LLM_MODELO` | Model ID del LLM | Fase 6 |
| `LLM_TOKEN` | Opcional; si falta se usa `/tmp/jwt` | Solo si hay 401 |
| `APP_URL` | URL de la Application (enlaces de descarga) | Fase 8 |
| `AGENTE_URL` | URL de la Application del workflow de Agent Studio | Fase 9 |

## Parámetros de la demo

Todo en `retencion/config.py`: tamaño de la base, costos de ofertas, umbrales de segmento y los 6 clientes de la historia.

Datos 100% sintéticos. Ninguna cifra corresponde a un cliente real.
