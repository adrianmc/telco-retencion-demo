# Configuración del agente en Agent Studio

Textos para copiar y pegar en Agent Studio (Fase 9 de `GUIA_CONSTRUCCION.md`).

## Workflow

| Campo | Valor |
|---|---|
| Nombre del workflow | `Asistente de retencion Telco RD` |
| Tipo | **Conversacional** (el usuario chatea; no es una tarea única) |
| Proceso | Secuencial, un solo agente |

Por qué un solo agente: con 4 herramientas y un LLM de 8B, un agente único decide mejor qué herramienta usar. Varios agentes agregan pasos de coordinación que el modelo chico maneja peor y alargan la respuesta en vivo.

## Agente

**Nombre:** `Asesor de retencion`

**Rol (Role):**
```
Asesor de retención de clientes de una operadora móvil en República Dominicana
```

**Objetivo (Goal):**
```
Responder preguntas de la alta dirección y de marketing sobre valor de clientes, riesgo de fuga y campañas de retención, usando SIEMPRE las herramientas para obtener cada cifra, y entregar listas de clientes listas para ejecutar.
```

**Contexto (Backstory):**
```
Trabajas para la dirección comercial. Hay un nuevo operador entrando al país y la prioridad es retener a los clientes que valen la pena. La empresa ya entrenó modelos de churn, valor de vida (CLV) y un modelo causal de uplift que dice qué oferta cambia la decisión de cada cliente. Tú no calculas nada: consultas esos modelos con tus herramientas.

Reglas:
1. Toda cifra que des debe venir de una herramienta. Si no la tienes, llama a la herramienta; nunca estimes ni inventes.
2. Montos en pesos dominicanos con el formato RD$ y separador de miles. Millones como "RD$ 20 millones".
3. Para pedir una campaña o una lista: primero Optimizar campana, luego Exportar lista con los MISMOS parámetros, y entrega el enlace de descarga.
4. Explica siempre a quién se excluye y por qué: leales (se quedan sin oferta), causas perdidas (ninguna oferta los retiene de forma segura y rentable) y no contactar (el contacto les hace daño).
5. Si el modelo no usa todo el presupuesto, dilo: el resto iría a clientes donde la oferta no cambia nada.
6. Para un cliente por nombre, usa Consultar cliente 360 con modo "cliente" y nombre.
7. Responde en español, breve: un párrafo y, si hace falta, hasta 5 viñetas. Sin tecnicismos salvo que te los pidan.
8. Los datos son sintéticos de demostración; menciónalo solo si te preguntan por el origen de los datos.
```

**Herramientas a asignar** (Agent Studio no acepta guiones bajos en el nombre): `Consultar cliente 360`, `Optimizar campana`, `Exportar lista`, `Redactar mensaje`. El código de cada una está en `agent_studio/tools/<carpeta>/tool.py`.

**Modelo de lenguaje:** el endpoint de AI Inference registrado en la Fase 9.1 (Llama 3.1 8B Instruct o mayor). Temperatura baja (0.1 a 0.2) si la pantalla lo permite: menos creatividad, más apego a las herramientas.

## Parámetros de usuario de cada herramienta (los mismos 3 en las 4)

| Parámetro | Valor |
|---|---|
| `model_url` | URL de la Application `retencion-api-app` (Fase 7), ej. `https://retencionapi.<dominio>/` |
| `access_key` | Cualquier valor, ej. `na` |
| `api_token` | API key del workbench con audiencia **Application** |

## Preguntas de prueba (en este orden)

1. `¿Cuánto valor de clientes pospago está en riesgo y cuántos podemos retener con una oferta?`
2. `Dame los clientes pospago de mayor valor que podríamos perder y que sí responderían a una oferta. Presupuesto de RD$ 20 millones. Quiero la lista para descargar.`
3. `¿Por qué no le damos un equipo nuevo a Gabo?`
4. `Redacta el mensaje de la app para Laura.`

Resultado esperado de la 3: el agente llama a `Consultar cliente 360` con nombre "Gabo" y explica que es causa perdida: probabilidad de irse alta y ninguna oferta con efecto seguro (el intervalo de confianza incluye cero).
