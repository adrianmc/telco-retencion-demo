# Guion de la demo: Retención inteligente (Telco RD)

Duración: 25 minutos más preguntas. Audiencia: presidencia, marketing y TI.
Mensaje central: **no es campaña masiva ni GenAI suelta: es saber a quién retener, con qué oferta y cuánto vale, y pedirlo en lenguaje natural.**

Todas las cifras de este guion salen de la ejecución con la semilla fija del kit. Si se cambia `config.py`, cambian.

---

## Apertura (2 min) · sin pantalla o con la pantalla 1

Qué decir:
- Llega un cuarto operador con espectro nuevo. El riesgo no es perder clientes: es perder **los que valen** y gastar en retener a los que se iban a quedar igual.
- Hoy vamos a ver cuatro preguntas, en este orden: ¿quién vale y quién se va?, ¿a quién vale la pena retener y con qué?, ¿cómo lo pide la presidencia sin esperar un reporte?, ¿qué ve el cliente en la app?
- Todo corre dentro de Cloudera: datos, modelos, LLM y agente. Nada sale del perímetro.
- Los datos son sintéticos con la forma de una telco (prepago, pospago, recargas, minutos, fallas, app). Por eso conocemos la "verdad" y podemos comprobar que el modelo acierta.

---

## 1. Cliente 360 y CLV (5 min) · Application, sección 1

Clic: **1 · Cliente 360 y CLV**.

| Qué mostrar | Qué decir | Por qué se ve así |
|---|---|---|
| KPIs: 250,000 clientes, churn esperado 10.7%, CLV en riesgo ~RD$ 308 M | Esto es lo que está en juego en 90 días si no hacemos nada | CLV en riesgo = probabilidad de irse x valor del cliente si se queda |
| Tabla "Clientes de la historia" | Seis clientes reales del modelo, no inventados para la lámina | Salen de la misma tabla de 250,000 |
| Gabo: CLV 24m bajo pero "valor si se queda" alto | Gabo paga mucho, pero con 66% de probabilidad de irse su valor esperado ya se desplomó | El CLV esperado incluye su riesgo; el "valor si se queda" es lo que recuperaríamos si lo retenemos |
| Señales 360 de Gabo | Consultó portabilidad y tuvo 5 fallas en 90 días | La señal viene de unir CRM, tickets y uso: eso es el 360 |
| Ficha de Laura (selector) | La barra del bono es la más alta | Su uso de datos está al límite del plan |

Si preguntan por el método de CLV: pospago es contractual (supervivencia derivada del churn); prepago usa BG/NBD + Gamma-Gamma sobre las recargas, porque en prepago el cliente se va sin avisar.

---

## 2. Segmentación causal y campaña (8 min) · Application, sección 2

Clic: **2 · Segmentación y campaña**.

1. **Los 4 cuadros.** Qué decir: "El churn dice quién se va. La causalidad dice si una oferta cambia esa decisión".
   - Persuadibles (~39,600): aquí va el dinero. Laura y Carla.
   - Leales (~201,500): se quedan igual. Omar y Nico. Darles algo es regalar margen.
   - Causa perdida (~6,400): Gabo. Se va aunque le demos un iPhone.
   - No contactar (~2,500): Pedro. Su contrato está por vencer y una llamada le recuerda que puede irse.
2. **Simulador con "Todas" y RD$ 20 M.** Señala la comparación: causal ~3,800 retenidos contra ~780 de una campaña masiva con el **mismo gasto**, unas 4.9 veces más.
3. **El aviso de presupuesto.** "El modelo solo usa ~RD$ 16.7 M. Los otros RD$ 3.3 M irían a clientes donde ninguna oferta cambia nada". Este es el momento de mayor impacto con finanzas.
4. **Cambia a "Upgrade de equipo".** Aparece el aviso de que no hay clientes. Qué decir: "El equipo nuevo cuesta RD$ 18,000; ningún cliente recupera ese costo. Esa respuesta también vale dinero".
5. **Descargar CSV.** "Esta es la lista para el call center o para la plataforma de campañas".
6. (Audiencia técnica) **Calidad del modelo.** Tres modelos causales compitieron y se eligió por R-Score. La tabla compara el efecto estimado contra el real de los 6 clientes.

Por qué Gabo no recibe oferta aunque su número de upgrade sea positivo: el intervalo de confianza del 95% de cada oferta incluye cero. El modelo no está seguro de que algo funcione con él, y no se gasta donde no hay certeza.

---

## 3. Asistente agéntico (6 min) · Application del workflow

Clic: **3 · Asistente agéntico** > **Abrir el asistente**. Escribe las preguntas en este orden:

1. `¿Cuánto valor de clientes pospago está en riesgo y cuántos podemos retener con una oferta?`
   Qué mostrar: la traza con la herramienta `consultar_cliente_360`.
2. `Dame los clientes pospago de mayor valor que podríamos perder y que sí responderían a una oferta. Presupuesto de RD$ 20 millones. Quiero la lista para descargar.`
   Qué mostrar: `optimizar_campana` y luego `exportar_lista`; abre el enlace y descarga el XLSX.
   Por qué en pospago usa solo el bono y no gasta todo: en pospago el descuento cuesta más (20% de un ARPU alto por 3 meses) y el modelo solo encuentra ~14,300 persuadibles rentables.
3. `¿Por qué no le damos un equipo nuevo a Gabo?`
   Qué decir: el agente no opina; lee la explicación que produce el modelo.
4. `Redacta el mensaje de la app para Laura.`

Qué decir al cerrar: "El agente no calcula nada. Cada cifra sale de un modelo entrenado y gobernado. Esto mezcla ML tradicional con una interfaz conversacional".

---

## 4. Mensajes en la app (3 min) · Application, sección 4

Clic: **4 · Mensajes en la app**.
- Cuatro clientes, cuatro mensajes: Laura recibe el bono, Carla el descuento en recarga, Omar una novedad **sin descuento**, Gabo un mensaje de servicio.
- Debajo de cada teléfono dice si el texto lo redactó el LLM o una plantilla.
- **Generar en vivo** con `C0000004` (Pedro): no recibe mensaje proactivo. La regla se aplica antes de llamar al LLM.
- Qué decir: "El modelo causal decide si hay oferta y cuál; el LLM solo redacta. Si el LLM intenta regalar algo a quien no debe, una regla lo bloquea".

---

## Cierre (1 min)

- Lo que vieron corre sobre su lago de datos actual; lo que falta en su licencia es el módulo de IA.
- Siguiente paso propuesto: un piloto con datos reales de una región y una campaña aleatorizada pequeña para medir el efecto real.
- Fase 2: consultas de la presidencia en lenguaje natural sobre ventas diarias, minutos y fallas.

---

## Preguntas probables

| Pregunta | Respuesta |
|---|---|
| ¿Por qué necesitan una campaña aleatorizada? | Para medir causalidad hace falta comparar clientes parecidos con y sin oferta. Muchas telcos ya tienen grupos de control en sus campañas; si no, se diseña un piloto pequeño |
| ¿El LLM ve datos personales? | No. Recibe nombre de pila, tipo de línea, antigüedad y señales de uso. La cédula y el teléfono están enmascarados y el LLM corre dentro de Cloudera |
| ¿Qué tan preciso es? | En la validación, la política del modelo retiene 1.7 pp más tratando solo al 15% de la base. Con datos reales se mide igual, con la campaña piloto |
| ¿Se puede conectar a nuestra app? | La API ya existe: la app llamaría a `retencion-api` con la acción `mensaje`. Es integración, no desarrollo de modelos |
| ¿Por qué no usar solo el churn? | El churn pondría a Gabo primero en la lista. Es el que más se va y el que menos responde a ofertas |
