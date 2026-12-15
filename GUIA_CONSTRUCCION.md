# Guía de construcción: Demo de retención inteligente (Telco RD) en Cloudera AI

Guía paso a paso para construir la demo completa en Cloudera AI (CAI). Cada paso dice **dónde hacer clic**, **qué escribir** y **para qué sirve**, para poder explicarlo en la sesión.

Convención: **[Laptop]** = terminal de tu computadora. **[CAI Terminal]** = terminal dentro de una sesión de Cloudera AI. **[CAI UI]** = clics en la consola. **[Hue]** = Hue (Cloudera Data Explorer).
"Validar en ensayo" = escrito contra la documentación; la etiqueta exacta del botón puede variar según la versión.

---

## 0. Qué vas a construir

```
pipeline/run_all.py (sesión o Job)
  01 datos sintéticos ─► 02 Cliente 360 ─► 03 churn ─► 04 CLV ─► 05 uplift causal ─► 06 scores ─► 07 mensajes (LLM)
                                                                                        │
                       08 publicar Iceberg (opcional, Spark) ◄──────────────────────────┤
                                                                                        ▼
                                   Model "retencion-api"  (api/retencion_api.py, función predecir)
                                       ▲                                  ▲
                Application Streamlit  │                                  │  4 herramientas
                (app/launch_app.py)    │                                  │
                pantallas 1, 2 y 4 ────┘            Agent Studio: workflow "Asistente de retencion" (pantalla 3)
                                                                   │
                                                LLM en Cloudera AI Inference Service (Llama 3.1 Instruct)
```

| Artefacto en CAI | Archivo | Para qué |
|---|---|---|
| Proyecto `telco-retencion-demo` | repositorio completo | Todo vive aquí: datos, modelos, app |
| Job `pipeline-retencion` (opcional) | `pipeline/run_all.py` | Regenerar datos y modelos con un clic |
| Model `retencion-api` | `api/retencion_api.py` | Única puerta de los modelos hacia el agente |
| Application `retencion` | `app/launch_app.py` | Las pantallas 1, 2 y 4 del mockup y la descarga de listas |
| Workflow de Agent Studio | `agent_studio/` | El asistente conversacional (pantalla 3) |

Tiempo estimado total: 3 a 4 horas la primera vez (la mayor parte es Agent Studio).

---

## Fase 1. Subir el kit a GitHub [Laptop]

**Para qué:** CAI crea el proyecto clonando un repositorio. Así cada cambio posterior llega con un `git pull`.

1. Descomprime `telco-retencion-demo.zip` y entra a la carpeta:
   ```
   cd telco-retencion-demo
   ```
2. Crea el repositorio privado y súbelo (con GitHub CLI):
   ```
   git init
   git add .
   git commit -m "Kit demo retencion Telco RD v1"
   gh repo create adrianmc/telco-retencion-demo --private --source . --push
   ```
   Sin GitHub CLI: crea el repositorio vacío `telco-retencion-demo` en github.com y luego:
   ```
   git branch -M main
   git remote add origin https://github.com/adrianmc/telco-retencion-demo.git
   git push -u origin main
   ```

Las carpetas `data/` y `modelos/` no se suben (están en `.gitignore`): se generan dentro de CAI en la Fase 4.

---

## Fase 2. Crear el proyecto en Cloudera AI [CAI UI]

**Para qué:** el proyecto es el espacio de trabajo: archivos, sesiones, Jobs, Models y Applications comparten la misma carpeta `/home/cdsw`.

1. Consola de Cloudera > mosaico **Cloudera AI** > clic en el nombre de tu Workbench.
2. Menú izquierdo **Projects** > botón **New Project**.
3. Llena:
   - **Project Name:** `telco-retencion-demo`
   - **Project Visibility:** Private
   - **Initial Setup:** pestaña **Git** > URL `https://github.com/adrianmc/telco-retencion-demo.git`
     - Repositorio privado: usa la URL con token, `https://<TOKEN_GITHUB>@github.com/adrianmc/telco-retencion-demo.git`, o configura tu llave SSH en **User Settings > Outbound SSH** y usa la URL SSH.
   - **Runtime setup:** Basic > **Editor:** JupyterLab o Workbench · **Kernel:** Python 3.11 · **Edition:** Standard.
4. Clic **Create Project**.

**Por qué Python 3.11:** es la versión con la que se probó el kit completo (econml, lightgbm, lifetimes, streamlit).

---

## Fase 3. Sesión e instalación de librerías [CAI UI] + [CAI Terminal]

**Para qué:** las librerías que se instalan desde una sesión quedan en el proyecto y las usan después el Job, el Model y la Application.

1. Dentro del proyecto, botón **New Session** (arriba a la derecha).
2. Llena:
   - **Session Name:** `construccion`
   - **Runtime:** el mismo de la Fase 2 (Python 3.11, Standard).
   - **Resource Profile:** **4 vCPU / 16 GiB** (el paso 5 entrena un bosque causal; con 2 vCPU tarda el doble).
   - **Enable Spark:** déjalo apagado por ahora (solo se usa en la Fase 5).
3. Clic **Start Session**. Cuando esté lista, abre **Terminal Access** (o el ícono de terminal en JupyterLab).
4. Instala:
   ```
   pip install -r requirements.txt
   ```
5. Verifica:
   ```
   python -c "import econml, lightgbm, lifetimes, streamlit; print('ok', econml.__version__)"
   ```
   Debe imprimir `ok 0.17.1`.

---

## Fase 4. Generar datos y entrenar modelos [CAI Terminal]

**Para qué:** produce las tablas sintéticas, el Cliente 360, los tres modelos y la tabla de decisión `scores_clientes`, que lee todo lo demás.

1. En la misma terminal:
   ```
   python pipeline/run_all.py
   ```
2. Tiempo esperado con 4 vCPU: 4 a 6 minutos. El paso `05_modelo_uplift` es el más largo.
3. Qué revisar en la salida (y qué significa, para explicarlo):

| Paso | Qué debe aparecer | Cómo explicarlo |
|---|---|---|
| 01 | `Churn real promedio 90 días: ~10%` | Base de 250,000 clientes; 100,000 estuvieron en una campaña piloto con ofertas asignadas **al azar** |
| 02 | Tabla de promedios de 19 variables | El Cliente 360: una fila por cliente con contrato, uso, tendencia, recargas, fallas y app |
| 03 | `AUC en prueba: ~0.76` | El modelo de churn dice QUIÉN se va |
| 04 | `Prepago con BG/NBD: ~137,000 clientes` | CLV con dos métodos: contractual (pospago) y BG/NBD + Gamma-Gamma (prepago) |
| 05 | R-Score de 3 candidatos y `Modelo elegido por R-Score: CausalForestDML` | Tres modelos causales compiten; gana el de mejor R-Score |
| 05 | `Valor de política: ~0.909 vs control ~0.892` | Con la política del modelo se retiene ~1.7 pp más tratando solo al ~15% |
| 05 | `Correlación uplift estimado vs real` ~0.70, 0.69, 0.55 | Solo posible con datos sintéticos: el modelo recuperó el efecto real |
| 06 | Los 6 clientes de la historia | **Gabo** Causa perdida · **Laura** Persuadible (bono) · **Omar** Leal · **Pedro** No contactar · **Carla** Persuadible (descuento) · **Nico** Leal |
| 07 | `LLM configurado: no (se usan plantillas)` | Normal en este punto; el LLM se conecta en la Fase 6 |

Si el paso 06 no muestra esos 6 segmentos, **no sigas**: revisa que se ejecutaron los pasos 01 a 05 sin errores (la semilla es fija, el resultado debe ser el mismo).

4. Opcional, para mostrar operación: **Jobs > New Job** > Name `pipeline-retencion` > Script `pipeline/run_all.py` > Schedule Manual > Resource Profile 4 vCPU / 16 GiB > **Create Job**. En la demo se puede mostrar que el reentrenamiento es un Job programable.

---

## Fase 5. Publicar las tablas como Iceberg (opcional, recomendado) [CAI UI] + [CAI Terminal] + [Hue]

**Para qué:** mostrar que el Cliente 360 y los scores viven en el lago como tablas Iceberg gobernadas por Ranger y Atlas, y que se consultan desde Hue. La app sigue leyendo los Parquet del proyecto para responder rápido; esto no cambia la demo si falla.

1. Detén la sesión actual y abre una nueva con **Enable Spark: activado** (Spark 3.x) y 4 vCPU / 16 GiB.
2. [CAI Terminal], con el bucket S3 del ambiente (no lo guardes en el repositorio):
   ```
   DEMO_S3_BUCKET=s3a://<bucket-del-ambiente> python pipeline/08_publicar_iceberg.py
   ```
   Por qué el bucket: con RAZ, el driver de Spark solo pide delegation tokens para los buckets listados en `spark.kerberos.access.hadoopFileSystems`; sin él, los executors reciben 401 de RAZ al escribir.
   Debe listar `telco_demo.cliente_360: 250,000 filas`, `telco_demo.scores_clientes: 250,000 filas`, etc.
   Validar en ensayo: si Spark no reconoce `iceberg`, revisa que el runtime addon de Spark sea 3.x y que el usuario tenga permisos de creación en la base (Ranger, política de Hadoop SQL).
3. [Hue] con el Virtual Warehouse de Impala:
   ```
   INVALIDATE METADATA telco_demo.scores_clientes;
   SELECT segmento, COUNT(*) AS clientes, ROUND(SUM(clv_en_riesgo)/1e6, 1) AS clv_en_riesgo_millones
   FROM telco_demo.scores_clientes
   GROUP BY segmento
   ORDER BY clientes DESC;
   ```
   Por qué `INVALIDATE METADATA` a nivel de tabla: la tabla la creó Spark; Impala necesita refrescar su catálogo para verla (a nivel de base de datos Impala no lo permite).

---

## Fase 6. Conectar el LLM de AI Inference [CAI UI] + [CAI Terminal]

**Para qué:** el LLM redacta los mensajes de la app (pantalla 4) y es el cerebro del agente (pantalla 3). El modelo causal decide qué oferta; el LLM solo redacta.

Requisitos ya listos: compute cluster por defecto, compute cluster adicional, AI Registry y servicio de AI Inference con un grupo de nodos GPU, todo en el mismo ambiente.

**Roles (si no, el Import da "Failed to fetch" y la pestaña Network del navegador muestra 403):** tu usuario necesita **EnvironmentUser** y **MLAdmin** (o MLUser) en el ambiente del AI Registry. Management Console > Environments > tu ambiente > **Actions > Manage Access** > tu usuario > marcar ambos > **Update Roles** > **Actions > Synchronize Users** > cerrar sesión y volver a entrar. No es un tema de red ni de security groups.

### 6.1 Importar el modelo desde el Model Hub al AI Registry
1. Consola > **Cloudera AI** > menú izquierdo **Model Hub** (bajo **AI Hub**).
2. Busca `Llama 3.1 8B Instruct` (fuente NVIDIA NGC / NIM) > **Import**.
3. **Select Registry:** el AI Registry del ambiente.
4. **Perfil / Optimization profile:** elige uno que corra en **1 GPU** del tipo de tu grupo de nodos (por ejemplo, perfil para A10G con `tp1` si el grupo es `g5.xlarge`). Si eliges un perfil de 2 GPU (`tp2`) y el grupo solo tiene 1 GPU por nodo, el endpoint se queda en Pending para siempre.
5. **Import**. Sigue el avance en **Registered Models** hasta que la versión diga **READY** (descarga de varios GB; 15 a 40 min).

### 6.2 Crear el endpoint
1. **Cloudera AI** > **Model Endpoints** (bajo **Deployments**) > **Create Endpoint**.
2. **Environment & Inference Service:** tu ambiente y tu servicio de AI Inference.
3. **Name:** `llama-telco`.
4. **Model:** AI Registry > `Llama 3.1 8B Instruct` > la versión READY.
5. **Recursos:** **GPU = 1**, réplicas mínimo 1 y máximo 1 (con mínimo 0 el primer mensaje de la demo tardaría minutos en despertar el modelo).
6. **Create**. Espera el estado **Running** (el nodo GPU arranca y carga el modelo: 10 a 30 min).

### 6.3 Conectar el kit al endpoint
1. **Model Endpoints** > `llama-telco` > detalles del endpoint.
2. Copia:
   - **Endpoint URL**: termina en `/v1/chat/completions`. Quita las dos últimas partes y quédate con la URL **hasta `/v1`**.
   - **Model ID / Model name**: por ejemplo `meta/llama-3.1-8b-instruct` (cópialo tal cual lo muestra la pantalla).
3. En el proyecto `telco-retencion-demo`: **Project Settings > Advanced > Environment Variables** y agrega:

| Variable | Valor |
|---|---|
| `LLM_BASE_URL` | la URL hasta `/v1` |
| `LLM_MODELO` | el Model ID |

   **Token:** AI Inference acepta el JWT de workload de la CLI de CDP (el `/tmp/jwt` de la sesión puede dar 401). Configura la CLI una vez en el proyecto y el código genera y renueva el token solo:
   - Consola > tu usuario > **Profile** > **Access Keys** > **Generate Access Key**.
   - [CAI Terminal]: `pip install -q cdpcli` y luego `cdp configure` (Access Key ID, Private Key, región `us-west-1`, endpoint vacío).
   - Las credenciales quedan en `/home/cdsw/.cdp/`, que está en `.gitignore`: nunca las subas al repositorio.
4. Reinicia la sesión (las variables se leen al arrancar) y en [CAI Terminal]:
   ```
   python pipeline/07_mensajes.py
   ```
   Ahora debe decir `LLM configurado: sí, ...` y cada cliente de la historia con `(llm)`.
   Si algún cliente sale con `(plantilla)` y un `AVISO LLM`, la regla de seguridad rechazó la respuesta (por ejemplo, el LLM ofreció un descuento a un cliente leal). Es un comportamiento deseado; vale la pena mencionarlo en la demo.

---

## Fase 7. Desplegar la API como Model [CAI UI]

**Para qué:** el agente no toca datos ni modelos directamente. Llama a esta API, que responde con cifras calculadas por los modelos. Así ninguna cifra la inventa el LLM.

1. En la Terminal de la sesión, prepara los datos de la API (CSV comprimido en `api/datos/`, que el build sí incluye). El Model no usa pyarrow ni las librerías de la sesión, igual que el endpoint de la SIB:
   ```
   python api/preparar_datos_api.py
   ```
   Debe imprimir `OK scores_clientes: 250,000 filas` y `OK mensajes_app: 56 filas`. Repite este paso cada vez que corras el pipeline o el paso 07.
2. En el proyecto: menú izquierdo **Model Deployments** > **New Model** y llena:
   - **Name:** `retencion-api`
   - **Description:** `API de retencion: resumen, cliente, campana, mensaje`
   - **File:** `api/retencion_api.py`
   - **Function:** `predecir`
   - **Example Input:**
     ```
     {"accion": "cliente", "nombre": "Laura"}
     ```
   - **Root Directory:** vacío. **Build Script Path:** vacío (la API solo usa pandas y numpy del runtime).
   - **Runtime:** el mismo del proyecto.
   - **Resource Profile:** 2 vCPU / 8 GiB · **Replicas:** 1
   - **Enable Authentication:** viene activado por defecto. Para la demo puedes dejarlo activado (más seguro) o desactivarlo (menos pasos). Ver punto 5.
3. Clic **Deploy Model**. El build toma una foto del proyecto **respetando `.gitignore`** (no incluye `data/` ni `.local/`); por eso la API lee `api/datos/`. Cada vez que regeneres datos: paso 1 y **Deploy New Build**.
4. Cuando el estado sea **Deployed**, entra a la pestaña **Test**, deja el Example Input y clic **Test**. Debe responder `"segmento": "Persuadible"` y `"mejor_oferta": "Bono 20 GB"`.
5. Datos que necesitarás en la Fase 9:
   - **URL del endpoint**: en el Overview del Model, la URL que termina en `/model`.
   - **Access Key**: Overview > **Settings** > Access Key.
   - Solo si dejaste la autenticación activada: **User Settings > API Keys** > genera una API key para Models y guárdala.

Si cambias código o datos después: **Model Deployments > retencion-api > Deploy New Build** (el Model no ve cambios hasta un nuevo build).

---

## Fase 8. Desplegar la Application [CAI UI]

**Para qué:** las pantallas 1, 2 y 4 del mockup y la página de descarga de listas que entrega el agente.

1. Menú izquierdo **Applications** > **New Application**.
2. Llena:
   - **Name:** `Retencion Inteligente`
   - **Subdomain:** `retencion` (queda como parte de la URL)
   - **Script:** `app/launch_app.py`
   - **Runtime:** el mismo del proyecto
   - **Resource Profile:** 2 vCPU / 8 GiB
3. Clic **Create Application**. Espera el estado **Running** y ábrela. Revisa las 4 secciones del menú izquierdo.
4. Copia la URL de la Application y agrégala en **Project Settings > Advanced > Environment Variables**:

| Variable | Valor |
|---|---|
| `APP_URL` | URL de la Application, por ejemplo `https://retencion.ml-xxxx.cloudera.site` |

5. **Model Deployments > retencion-api > Deploy New Build** para que la API tome `APP_URL` y genere los enlaces de descarga.

**Por qué el enlace de descarga va a la app y no al Model:** el Model corre sobre una copia de los archivos y no puede servir archivos al navegador. La app recalcula la misma lista con los mismos parámetros y ofrece CSV y XLSX.

---

## Fase 9. Agent Studio: el asistente (pantalla 3) [CAI UI]

**Para qué:** la capa conversacional. El agente entiende la pregunta, elige herramientas, llama a la API y responde con cifras de los modelos y el enlace de la lista.

### 9.1 Abrir Agent Studio y registrar el LLM
1. Workbench > menú izquierdo **AI Studios** > mosaico **Agent Studio** > **Open** (si es la primera vez, **Get Started** despliega Agent Studio en un proyecto propio; espera a que termine).
2. Sección de modelos de lenguaje (**LLMs** / **Models**) > **Register / Add Model**:
   - **Provider:** Cloudera AI Inference (o compatible con OpenAI)
   - **Endpoint / Base URL:** la misma URL hasta `/v1` de la Fase 6
   - **Model ID:** el mismo de la Fase 6
   - Clic **Test** si está disponible y luego **Save**. Márcalo como modelo por defecto.
   Validar en ensayo: nombres exactos de campos.

### 9.2 Crear las 4 herramientas
Para cada carpeta de `agent_studio/tools/` (`consultar_cliente_360`, `optimizar_campana`, `exportar_lista`, `redactar_mensaje`):
1. **Tools Catalog** > **Create Tool** (o crear desde plantilla) > **Name:** el mismo nombre de la carpeta > crear.
2. Agent Studio genera `tool.py` y `requirements.txt`. En la vista de la herramienta usa **Edit Tool File** (abre el archivo en el Workbench).
3. Reemplaza el contenido de ambos archivos por los del kit (`agent_studio/tools/<nombre>/tool.py` y `requirements.txt`) y guarda.
4. Validar en ensayo, formato de la plantilla:
   - Si la plantilla generada tiene `class UserParameters`, `class ToolParameters`, una función `run_tool` y `OUTPUT_KEY`, el archivo del kit entra tal cual.
   - Si en cambio tiene una clase que hereda de `StudioBaseTool` con un método `_run` (versiones anteriores), conserva su estructura y copia dentro de `_run` el cuerpo de `run_tool` del kit, junto con la función `_llamar_api` y los campos de `UserParameters` y `ToolParameters`.

**Por qué 4 herramientas pequeñas:** un LLM de 8B elige mejor entre pocas herramientas con nombres claros que entre una herramienta genérica con muchos modos.

### 9.3 Crear el workflow y el agente
1. **Create** > **Workflow Name:** `Asistente de retencion Telco RD` > **Create Workflow**.
2. Activa el modo **conversacional**.
3. **Create Agent** > copia Rol, Objetivo y Contexto de `agent_studio/AGENTE_CONFIG.md` > LLM: el de la 9.1.
4. Agrega al agente las 4 herramientas y llena en cada una los **parámetros de usuario**:
   - `model_url`: URL del Model (Fase 7, termina en `/model`)
   - `access_key`: Access Key del Model
   - `api_token`: la API key de Models si dejaste la autenticación activada; vacío si la desactivaste.

### 9.4 Probar
En el chat de prueba del workflow, ejecuta las 4 preguntas de `AGENTE_CONFIG.md` en orden. Revisa en la traza que cada respuesta use herramientas. Si el agente responde cifras sin llamar herramientas, baja la temperatura y repite la regla 1 al inicio del Objetivo.

### 9.5 Desplegar
1. **Deploy** el workflow. Agent Studio crea un Model (motor del workflow) y una Application (interfaz de chat) en el proyecto de Agent Studio.
2. Copia la URL de esa Application y agrégala en el proyecto `telco-retencion-demo`, **Project Settings > Advanced > Environment Variables**:

| Variable | Valor |
|---|---|
| `AGENTE_URL` | URL de la Application del workflow desplegado |

3. **Applications > Retencion Inteligente > Restart**. La pantalla 3 mostrará el botón **Abrir el asistente**.

---

## Fase 10. Verificación final (checklist)

| # | Prueba | Resultado esperado |
|---|---|---|
| 1 | App, sección 1 | 250,000 clientes; tabla con Gabo, Laura, Omar, Pedro, Carla y Nico |
| 2 | App, sección 2, "Todas" y RD$ 20 M | Causal ~3,800 retenidos vs masiva ~780 (unas 4.9 veces) y aviso de presupuesto no usado |
| 3 | App, sección 2, "Upgrade de equipo" | Aviso: no hay clientes donde el efecto sea seguro y rentable |
| 4 | App, sección 2, Descargar CSV y XLSX | Ambos archivos se descargan |
| 5 | App, sección 4 | 4 teléfonos; texto `llm` si la Fase 6 se completó |
| 6 | Agente, pregunta 2 | Lista con enlace; al abrirlo, la página de descarga con CSV y XLSX |
| 7 | Agente, pregunta 3 (Gabo) | Explica causa perdida e intervalo de confianza |
| 8 | Hue (si hiciste la Fase 5) | Conteo por segmento igual al de la app |

---

## Fase 11. Actualizar el kit cuando haya una versión nueva

**[Laptop]** (desde la carpeta del repositorio, con los archivos nuevos copiados encima):
```
git add .
git commit -m "Kit demo retencion Telco RD v2"
git push
```
**[CAI Terminal]** (en una sesión del proyecto):
```
git pull
```
Después, según qué cambió:
- Cambió `pipeline/` o `retencion/`: `python pipeline/run_all.py`, luego **Deploy New Build** del Model y **Restart** de la Application.
- Cambió solo `app/`: **Restart** de la Application.
- Cambió `api/`: **Deploy New Build** del Model.
- Cambió `agent_studio/tools/`: reemplaza el `tool.py` de esa herramienta en Agent Studio y vuelve a desplegar el workflow.

---

## Plan B para la sesión

| Si falla... | Haz esto |
|---|---|
| El LLM o AI Inference | La app usa plantillas (marcadas como `plantilla`); la decisión causal no cambia. Di que el texto es plantilla y sigue |
| Agent Studio o el despliegue del workflow | Muestra la pantalla 2 (simulador y descarga): es la misma lógica que usa el agente |
| El Model `retencion-api` | Las pantallas 1, 2 y 4 no lo necesitan (leen los datos directamente) |
| Todo el ambiente | Graba un video de la demo completa el día anterior |

## Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `FileNotFoundError ... scores_clientes.parquet` en Model o App | No se ejecutó la Fase 4, o el Model se construyó antes | Ejecuta `run_all.py` y haz **Deploy New Build** |
| El Model responde 401 | Autenticación activada sin API key en la herramienta | Llena `api_token` o desactiva Enable Authentication en Settings del Model |
| La herramienta responde 404 | `model_url` sin `/model` al final | Copia la URL completa del Overview del Model |
| `url_descarga` dice "Configure APP_URL" | Falta la variable o el Model no se reconstruyó | Fase 8, pasos 4 y 5 |
| `AVISO LLM: 401` | Token no disponible en ese workload | Agrega la variable `LLM_TOKEN` con `cdp iam generate-workload-auth-token --workload-name DE` (expira; regenérala antes de la demo) |
| Paso 05 lento (más de 10 min) | Perfil de 2 vCPU | Usa 4 vCPU / 16 GiB |
