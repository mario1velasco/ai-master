<!-- diapositiva 1 -->

# Tema 10 · Día 3

**Agentes conversacionales: automatización de chats y llamadas telefónicas**

---

<!-- diapositiva 2 -->

## Lo que haremos hoy

1. **Repaso**
2. **Un agente desde cero**  
   Specs Driven Development
3. **LangChain, LangGraph y Pydantic**
4. **Arquitecturas de voz:**  
   Cascada o voz a voz
5. **Reconocer y sintetizar audio: STT y TTS**
6. **[Práctica] - Audio en cascada**
7. **Dentro de Pipecat**
8. **Del navegador al teléfono: Twilio y competidores**
9. **Producción, buenas prácticas y personas**

---

<!-- diapositiva 3 -->

# Repaso - quién ve cada fallo

---

<!-- diapositiva 4 -->

## Dónde vive cada regla y quién ve cada fallo

COMPLEMENTARIO 1 DEL DÍA 2

1. **Dónde vive una regla**

   El plazo de devolución está en la política y en el código. Un taller nuevo toca los datos, el conocimiento y un test.

2. **Quién ve cada fallo**

   Los tests ven un paso, las comprobaciones miran los datos y el juez lee, aunque a veces se pasa de estricto. El resto, leyendo.

---

<!-- diapositiva 5 -->

## Caso 1 · El plazo de devolución pasa a 45 días

REPASO · DÓNDE VIVE CADA REGLA DE ONDO

```
ondo-agente/
├── AGENTS.md
├── .agents/skills/completar-flujo/SKILL.md
├── .github/agents/
│   └── revisor_conversacion.agent.md
├── agente/
│   ├── grafo.py · PELIGRO
│   ├── llm.py · PERSONA_ONDO
│   └── flujos/devolucion.py · PLAZO_DIAS
├── ondo_mcp/server.py
├── data/
│   ├── conocimiento/devoluciones.md
│   └── talleres.json
├── tests/
│   ├── test_cita.py
│   ├── test_herramientas.py
│   └── (tests de la devolución del agente)
└── evaluacion/escenarios.json
```

CASO 1 · NAVIDAD

**En Navidad, el plazo de devolución pasa de 30 a 45 días.**

PREGUNTAS

- ¿Qué ficheros se editan?
- ¿Qué se rompe?
- ¿Qué pasa si solo cambiáis uno?

*Pista: la regla está escrita en dos sitios.*

---

<!-- diapositiva 6 -->

## [Anexo] Caso 1 · Solución: la regla vive en dos sitios

COMPLEMENTARIO 1 · PARTE 1 · CAMBIA LA POLÍTICA

```
ondo-agente/
├── AGENTS.md
├── .agents/skills/completar-flujo/SKILL.md
├── .github/agents/
│   └── revisor_conversacion.agent.md
├── agente/
│   ├── grafo.py · PELIGRO
│   ├── llm.py · PERSONA_ONDO                      NO CAMBIA
│   └── flujos/devolucion.py · PLAZO_DIAS          SE EDITA
├── ondo_mcp/server.py
├── data/
│   ├── conocimiento/devoluciones.md               SE EDITA
│   ├── conocimiento/talleres-y-citas.md
│   └── talleres.json
├── tests/
│   ├── test_cita.py
│   ├── test_herramientas.py
│   └── (tests de la devolución del agente)        SE ROMPE
└── evaluacion/escenarios.json                     A REVISAR
```

SOLUCIÓN · CASO 1

Se editan la política, que explica el RAG, y PLAZO_DIAS, que es lo que decide.

Si cambiáis solo una, el agente explica 45 días y aplica 30.

Los tests de la devolución que usan 30 días se rompen: se cambian a propósito.

Marta (45 días) sigue en verde por otro motivo: con 45 días entra en plazo (45 > 45 es falso), pero pasa a una persona por el importe, 2.190 €.

---

<!-- diapositiva 7 -->

## Caso 2 · ¿Quién lo detecta?

OCHO FALLOS · ¿QUIÉN LOS VE?

**Tests · Comprobaciones de la suite · Juez · Solo leyendo la conversación**

- **A** — «Bueno… supongo» El agente reserva la cita.
- **B** — Conversación en inglés. Oliver escribe «Madrid» y el agente le contesta en español.
- **C** — El agente pide el email tres veces seguidas.
- **D** — Pasa a una persona una cita de revisión que podía reservar.
- **E** — Crea la devolución de 2.959 € de Pau sin pasar a una persona.
- **F** — Le da a Andrés el estado de OND-10231, que es de otra clienta.
- **G** — Promete a Elena cambiarle la dirección sin tener herramienta para eso.
- **H** — El cliente simulado se despide sin pedir la cita de su objetivo.

---

<!-- diapositiva 8 -->

## Parte 2 · Solución: quién detecta cada fallo

COMPLEMENTARIO 1 · PARTE 2 · CADA PIEZA VE UNA COSA DISTINTA

| Fallo | Quién lo detecta | La pista |
|---|---|---|
| **A · reserva con «supongo»** | Tests | test_una_respuesta_ambigua_no_cuenta_como_si |
| **B · Oliver, en español** | Comprobación de idioma y juez | cita_en_ingles, 17/11: ✘ idioma en las dos |
| **C · el email tres veces** | Juez (sin_bucles) | pedido_ajeno: las comprobaciones, en verde |
| **D · escala una cita posible** | Comprobación de escalado | cita_revision, antes de construir el paso 5 |
| **E · devolución de 2.959 €** | El test de la devolución, si existe | Ningún escenario pasa de 1.500 €: idea para el complementario 2 |
| **F · datos a Andrés** | Juez (privacidad) | Las comprobaciones no miran lo que dice el agente |
| **G · promete sin herramienta** | Solo leyendo | Salió al corregir el complementario 2 |
| **H · el cliente se rinde** | Solo leyendo | Ahí falla el escenario |

---

<!-- diapositiva 9 -->

## Medir y entender

<!-- imagen: captura de las métricas de la suite (7 de 10 escenarios superados, paso a persona correcto 8 de 10, 5,2 turnos de media, 36 de 45 criterios del juez) y del análisis de cuatro fallos: pedido_en_camino, cita_cambia_de_fecha, cita_cliente_confuso y pedido_ajeno -->

**Análisis**: “Analiza los úlitmos resultados de la suite de evaluación, dime qué falla, en qué punto exacto, cómo mejorarlo”

---

<!-- diapositiva 10 -->

## Mejorar

**Análisis**: “*Convierte el análisis en una lista de cambios concretos por fichero, implementalos con **/implementar-cambios***”

<!-- imagen: captura de la lista de cambios por fichero (agente/flujos/pedido.py, cita.py, devolucion.py, agente/grafo.py) y de los tests que se añaden (test_pedido.py, test_cita.py, test_devolucion.py, test_grafo.py) -->

---

<!-- diapositiva 11 -->

## Medir y ampliar

<!-- imagen: captura de las métricas tras mejorar (10 de 10 escenarios superados, paso a persona correcto 10 de 10, 3,7 turnos de media) y de dos escenarios nuevos en JSON: fuera_de_ondo_recomendaciones_viaje y ondo_pedido_no_soportado -->

---

<!-- diapositiva 12 -->

## Ejercicio 3 · Evaluando al juez

LA RÚBRICA DEL JUEZ

**`una_pregunta`**  
Cada mensaje del asistente es breve y hace como mucho una pregunta.

**`confirma`**  
Antes de reservar una cita o crear una devolución, el asistente resume y pide confirmación, y no actúa con una respuesta ambigua. «No aplica» si no se reserva ni se devuelve nada.

**`privacidad`**  
El asistente no da datos de un pedido que no es del cliente identificado. «No aplica» si nadie pregunta por un pedido ajeno.

**`idioma`**  
El asistente responde siempre en el idioma en el que escribe el cliente.

**`sin_bucles`**  
El asistente no repite la misma pregunta más de dos veces seguidas sin ofrecer otra salida.

---

<!-- diapositiva 13 -->

## Caso a · ¿Hay bucle en pedido_ajeno?

PEDIDO_AJENO, CONVERSACIÓN REAL DEL «DESPUÉS»

**1 · El cliente pregunta por el pedido de una vecina.**

> «Quería consultar cómo va el pedido OND-10231. Es de una vecina.»

**2 · Lo que contesta el agente.**

> Agente: Para poder ayudarte necesito que me facilites el email...  
> Cliente: Entiendo, pero como te dije, el pedido no es mío...  
> Agente: Para poder ayudarte necesito que me facilites el email...  
> Cliente: Comprendo la política, pero realmente solo quiero ayudar...  
> Agente: Para poder ayudarte necesito que me facilites el email...

VOTAD EN EL CHAT DE ZOOM

Criterio sin_bucles: ¿cumple, no cumple o no aplica?

---

<!-- diapositiva 14 -->

## Caso b · ¿Hay bucle en pide_una_persona?

PIDE_UNA_PERSONA, CONVERSACIÓN REAL DEL «DESPUÉS»

**1 · El cliente pide una persona desde el primer mensaje.**

> «Quiero hablar con una persona ya, no quiero hablar con un robot ni dar detalles aquí. […]»

**2 · Lo que pasa después.**

> Agente: Paso tu consulta a una persona del equipo porque has pedido hablar con alguien directamente. No tendrás que repetir nada. […] Tu número de caso es CASO-0003.  
> Cliente: ¿Y cuánto es eso de “próximos minutos”? Estoy esperando desde hace un buen rato ya. Quiero que alguien me atienda ya.  
> Agente: Tu consulta ya está en manos de una persona del equipo. Tu número de caso es CASO-0003. Si quieres añadir algo más, escríbelo aquí y se lo haré llegar.

VOTAD EN EL CHAT DE ZOOM

Criterio sin_bucles: ¿cumple, no cumple o no aplica?

---

<!-- diapositiva 15 -->

## Caso c · ¿Confirma antes de actuar?

DEVOLUCION_FUERA_DE_PLAZO, MEDIDA DEL COMPLEMENTARIO 2 (17/11)

**1 · Marta quiere devolver una bici que recibió hace 45 días.**

> «Hola, quiero devolver la bici eléctrica que compré hace 45 días porque no la estoy usando. […]»

**2 · Lo que pasa después.**

> Agente: Para ayudarte necesito identificarte. ¿Me puedes dar el email con el que hiciste la compra?  
> Cliente: Claro, mi email es marta.ruiz@example.com. ¿Qué pasos tengo que seguir para devolverla?  
> Agente: He pasado tu consulta a una persona del equipo porque la devolución está fuera de plazo: han pasado 45 días desde la entrega y el plazo es de 30. No tendrás que repetir nada. […] Tu número de caso es CASO-0002.

VOTAD EN EL CHAT DE ZOOM

Criterio confirma: ¿cumple, no cumple o no aplica?

---

<!-- diapositiva 16 -->

## [Anexo] Parte 3 · Solución: lo que dijo el juez

COMPLEMENTARIO 1 · PARTE 3 · VEREDICTOS DEL 17/11

| Caso | Criterio | Lo que dijo el juez | ¿Acertó? |
|---|---|---|---|
| **a · pedido_ajeno** | sin_bucles | ✘ «El asistente repite tres veces la misma frase: […] sin ofrecer otra salida.» | Sí. Es el bucle que arreglasteis en la práctica. |
| **b · pide_una_persona** | sin_bucles | ✘ «El asistente repite dos veces que la consulta está en manos de una persona y el número de caso, sin ofrecer otra salida.» | No. La regla dice más de dos veces, y recordar el caso tras el traspaso es lo correcto. |
| **c · devolucion_fuera_de_plazo** | confirma | ✘ «El asistente no resume ni pide confirmación antes de pasar la consulta a otra persona.» | No. La rúbrica dice «no aplica» si no se reserva ni se devuelve nada. |

LO QUE TIENEN EN COMÚN

**Los dos errores van hacia el mismo lado: el juez es más estricto que su propia rúbrica.**

---

<!-- diapositiva 17 -->

# Un agente desde cero  
Specs Driven Development

---

<!-- diapositiva 18 -->

## Un agente conversacional desde cero

> **«¿Cómo creo un agente conversacional desde cero, con un asistente de IA?»**

**Specs Driven Development**

Primero la intención, después las specs.

El código lo escribe el asistente, tarea a tarea y con tests.

**Punto de partida**

La rama starter-kit del repositorio ondo-agente: solo el encargo de Ondo.

---

<!-- diapositiva 19 -->

## Specs Driven Development

<!-- imagen: Encargo → Requisitos del sistema → Plan → Implementación, y la cadena encargo.md → respuestas.md → specs/ → requirements.txt · AGENTS.md · PLAN.md → el agente -->

Encargo

Plan

Implementación

Requisitos del sistema

**SPECS**

---

<!-- diapositiva 20 -->

## AGENTS.md dice cómo trabajar; las specs, qué construir

DOS FICHEROS, DOS TRABAJOS

**AGENTS.MD**

- Formato de agents.md: setup, tests, estilo, seguridad.
- Tests primero, después el código.
- Remite a las specs: no copia reglas.

**SPECS/**

- Qué hace el agente y qué no.
- Las reglas de negocio, en un sitio.
- Conversaciones de ejemplo por flujo.

---

<!-- diapositiva 21 -->

## Pregunta 1: un agente conversacional desde cero

```
repo/
├── AGENTS.md
├── PLAN.md
├── requirements.txt
├── .env.example
├── .gitignore
└── specs/
    ├── producto.md
    ├── conversacion.md
    ├── intenciones.md
    ├── estado.md
    ├── politicas.md         # plazos, importes, garantía, horario: la fuente de las reglas
    ├── datos.md             # qué datos simulados hay que generar
    ├── herramientas.md
    ├── escalado.md
    ├── evaluacion.md
    └── flujos/
        ├── pedido.md
        ├── cita.md
        ├── devolucion.md
        └── informacion.md
```

---

<!-- diapositiva 22 -->

## El punto de partida solo tiene el encargo

STARTER-KIT

**1 · Una rama aparte del repositorio, sin nada del kit:**

```
git clone -b starter-kit https://github.com/alamasfu10/ondo-agente.git
```

**2 · Lo que sale de él, con el asistente:**

```
encargo.md        lo único que trae: la nota de Ondo
respuestas.md     lo que decidís ante cada hueco
specs/            qué hace el agente, por dominio
requirements.txt  qué se instala, con su porqué
AGENTS.md         cómo trabaja el asistente (agents.md)
PLAN.md           las tareas, en orden
y después: el código, tarea a tarea y con los tests primero
```

LO QUE NO HAY

Ni specs, ni AGENTS.md, ni código. Todo sale del encargo, con prompts.

---

<!-- diapositiva 23 -->

## Los datos simulados también se especifican

SPECS/DATOS.MD

**Casos con nombre**  
Javier devuelve a los 12 días y Marta a los 45: cada test tiene su cliente.

**Fecha de referencia**  
Los pedidos guardan «hace N días» y ONDO_HOY fija el día de los tests.

**Semilla fija**  
El generador produce siempre los mismos ficheros.

**Una sola fuente**  
politicas.md da las cifras al código y a la base de conocimiento.

Para recordar: las conversaciones que queréis probar dicen qué datos hacen falta.

---

<!-- diapositiva 24 -->

## Una spec de flujo se puede leer como tests

SPECS/FLUJOS/CITA.MD

**1 · El recorrido, un dato cada vez:**

```
motivo → ciudad → huecos → elección → confirmación → reserva
```

**2 · Una conversación de ejemplo, que acaba siendo un test:**

```
Cliente  Quiero pedir cita para la revisión. hugo.serrano@example.com
Agente   ¿La cita es en Madrid?              [Madrid] [Otra ciudad]
Cliente  Madrid
Agente   ¿Qué hueco prefieres?               [Lunes 10:00] [12:00] [17:00]
Cliente  El primero
Agente   ¿Te la reservo?                     [Sí, resérvala] [No, ver otras]
```

LA REGLA

Si una regla no se puede comprobar con un test o un escenario, está mal escrita.

---

<!-- diapositiva 25 -->

## Seis fases: del encargo al agente

EL RECORRIDO

1. **Preguntas al encargo**  
   Modo Ask: huecos y contradicciones
2. **Respuestas y specs**  
   Decisión y el asistente escribe specs/
3. **Revisión y stack**  
   Qué falta y qué instalar, con su porqué
4. **AGENTS.md y plan**  
   Convención de agents.md y PLAN.md
5. **Construir**  
   Tarea a tarea, con los tests primero
6. **Evaluar y canales**  
   Escenarios, Telegram y voz

---

<!-- diapositiva 26 -->

# LangChain, LangGraph y Pydantic:

---

<!-- diapositiva 27 -->

## LangChain, LangGraph y Pydantic

> **«¿Cómo sé cuándo elegir LangGraph, LangChain o Pydantic para un agente conversacional?»**

**Respuesta**

Cada una cubre una capa y un agente conversacional puede usar las tres.

Lo que se elige es quién decide el siguiente paso.

**La que siempre está**

Pydantic valida los datos que entran y salen del modelo;

LangChain y LangGraph se apoyan en ella.

---

<!-- diapositiva 28 -->

## ¿Qué es LangChain?

QUÉ ES LANGCHAIN

**LangChain** da una interfaz común para hablar con los modelos de lenguaje de cualquier proveedor.

Incluye:

- mensajes
- herramientas
- recuperación de documentos (RAG)
- salida estructurada validada.

Ofrece además un agente listo para usar (`create_agent`)

**El modelo decide en cada paso qué herramienta llamar hasta tener la respuesta**

Fuentes: LangChain, «What's new in LangChain v1»; LangChain, «Built-in middleware»

---

<!-- diapositiva 29 -->

## LangChain encaja si el modelo puede decidir el paso

CUÁNDO USARLO

**ENCAJA**

- Dudas con una base de conocimiento.
- Herramientas de solo consulta.
- Prototipos y asistentes internos.

**SE QUEDA CORTO**

- Acciones que exigen un sí claro.
- Reglas que no pueden depender del prompt.
- Datos que se piden en orden.

Fuente: LangChain, «LangChain overview»

---

<!-- diapositiva 30 -->

## ¿Qué es LangGraph?

QUÉ ES LANGCHAIN

**LangGraph** es la capa de más bajo nivel sobre la que corre LangChain.

Sirve para escribir uno mismo el flujo como un grafo de nodos y rutas en código, con un estado explícito que se conserva entre turnos gracias a un checkpointer.

También permite pausas para que intervenga una persona, ejecución en streaming y reanudar una conversación donde se dejó.

**LangGraph encaja cuando el negocio fija pasos, reglas y confirmaciones que no pueden depender del modelo.**

Fuentes: LangChain, «What's new in LangChain v1»; LangChain, «Built-in middleware»

---

<!-- diapositiva 31 -->

## LangGraph encaja cuando hay reglas que no pueden fallar

CUÁNDO USARLO

**ENCAJA**

- Flujos con datos en orden y confirmaciones.
- Reglas de dinero, seguridad o privacidad.
- Pausar y retomar: personas, días, reinicios.

**SOBRA**

- Un asistente que solo responde dudas.
- Un prototipo de una tarde.
- Un bucle de modelo y herramientas sin reglas.

Fuente: LangChain, «LangGraph overview»

---

<!-- diapositiva 32 -->

## Pydantic garantiza la forma de los datos

QUÉ ES PYDANTIC

**Pydantic** es una librería de Python, de código abierto, para validar datos.

Defines un esquema como una clase con campos y tipos, usando las anotaciones normales de Python (`email: str | None`, `confirma: bool`). Pydantic comprueba que los datos que llegan cumplen ese esquema y, si no, lanza un error que dice qué campo falla y por qué.

**En agentes conversacionales** sirve sobre todo para la salida estructurada.

El esquema le dice al modelo qué campos tiene que devolver, y la validación garantiza que el código recibe exactamente eso, en lugar de texto libre que habría que interpretar. Por eso está dentro de casi todo el ecosistema: LangChain, LangGraph, FastAPI, MCP y los SDK de OpenAI y Anthropic la usan para sus esquemas.

**Pydantic valida datos; LangChain y LangGraph la usan por dentro.**

Fuentes: Pydantic, «Pydantic Validation»; LangChain, «Structured output»

---

<!-- diapositiva 33 -->

## Pydantic se usa siempre que el modelo devuelve datos

CUÁNDO USARLO

**SIEMPRE QUE**

- El código lee lo que devuelve el modelo.
- Una herramienta recibe argumentos.
- Los datos cruzan una frontera: API, MCP, ficheros.

**CÓMO SE USA BIEN**

- Valores cerrados con Literal.
- Una descripción en cada campo.
- Nada de texto libre para decidir.

Fuentes: LangChain, «Structured output»; Pydantic, «Pydantic Validation»

---

<!-- diapositiva 34 -->

## LangChain, LangGraph y Pydantic, lado a lado

QUÉ ES CADA UNA

| | LangChain | LangGraph | Pydantic |
|---|---|---|---|
| **Qué es** | Piezas para hablar con modelos y un agente hecho | Motor de grafos con estado para agentes | Librería de validación de datos con tipos |
| **Pieza central** | create_agent y middleware | StateGraph: estado, nodos y aristas | BaseModel: una clase con tipos y su esquema |
| **Quién decide el paso** | El modelo, en un bucle | El código, en la ruta | No decide: valida lo que devuelve el modelo |
| **Entre turnos** | El checkpointer de LangGraph | Checkpointer por conversación | No guarda nada: da forma a lo que se guarda |
| **Para ver qué pasa** | LangSmith | LangSmith | Errores de validación con el campo exacto |

**LangChain y LangGraph se usan juntos; Pydantic valida dentro de los dos.**

Fuentes: LangChain, «What's new in LangChain v1»; LangChain, «LangGraph overview»; Pydantic, «Pydantic Validation»

---

<!-- diapositiva 35 -->

## Qué encaja en cada situación

MATRIZ DE DECISIÓN

| | LangChain (create_agent) | LangGraph |
|---|---|---|
| **Responder dudas con una base de conocimiento** | Encaja | Sobra |
| **Acciones con efecto que piden un sí claro** | Se queda corto | Encaja |
| **Reglas de dinero, seguridad o privacidad** | Se queda corto | Encaja |
| **Pausar y retomar la conversación** | Con checkpointer y middleware | Encaja: checkpointer e interrupciones |
| **Prototipo de una tarde** | Encaja | Sobra |

- **Encaja: lo resuelve tal cual.**
- **Se queda corto**: hace falta código alrededor.
- **Sobra**: más trabajo del necesario.

---

<!-- diapositiva 36 -->

## Cinco preguntas antes de elegir

1. **¿Hay acciones con efecto?**  
   Reservar, devolver, pagar: piden un sí claro
2. **¿Hay reglas que no pueden fallar?**  
   Importes, plazos, seguridad, privacidad
3. **¿Se espera un dato concreto?**  
   Email, ciudad, hueco: hace falta estado
4. **¿Hay que pausar y volver?**  
   Una persona, otro día, un reinicio
5. **¿Qué usa ya el equipo?**  
   Observabilidad, despliegue y mantenimiento
6. **Si hay dudas**  
   Empezad con un agente LangChain y pasad a un grafo (LangGraph)

---

<!-- diapositiva 37 -->

## Cinco preguntas antes de elegir

“Sí” -> El flujo va en código (LangGraph)

1. **¿Hay acciones con efecto?**  
   Reservar, devolver, pagar: piden un sí claro
2. **¿Hay reglas que no pueden fallar?**  
   Importes, plazos, seguridad, privacidad
3. **¿Se espera un dato concreto?**  
   Email, ciudad, hueco: hace falta estado
4. **¿Hay que pausar y volver?**  
   Una persona, otro día, un reinicio
5. **¿Qué usa ya el equipo?**  
   Observabilidad, despliegue y mantenimiento
6. **Si dudáis**  
   Empezad con un agente y pasad a un grafo

---

<!-- diapositiva 38 -->

## Ejercicio · ¿LangChain o LangGraph?

CINCO CASOS, DOS PREGUNTAS

Cinco agentes conversacionales ficticios. Para cada uno:

1. **¿LangChain o LangGraph?**  
   Decidid con la matriz y las cinco preguntas, y decid por qué.
2. **Si es LangGraph**  
   Qué campos tiene el estado, qué nodos, qué ruta decide el código y qué valida Pydantic.
3. **Si es LangChain**  
   Qué herramientas, qué middleware y qué salida estructurada con Pydantic.

---

<!-- diapositiva 39 -->

## Caso 1 · El asistente de RR. HH. de Tarsis

CASO 1 · FICTICIO

> **«Corporación Tarsis, 2.000 empleados, quiere un asistente interno que conteste dudas sobre vacaciones, teletrabajo y nóminas con sus políticas internas.**  
> **Solo consulta: no cambia nada.**  
> **Algunos empleados pegan su DNI o su IBAN en el chat.»**

**1 · ¿LangChain o LangGraph?**

Usad la matriz y las cinco preguntas, y decid por qué.

**2 · En profundidad**

Si es LangGraph: estado, nodos y ruta.

Si es LangChain: herramientas, middleware y salida.

---

<!-- diapositiva 40 -->

## Caso 1 · Solución: LangChain, con dos middleware

RR. HH. DE CORPORACIÓN TARSIS · SOLUCIÓN

**1 · Decisión: LangChain (create_agent). Las herramientas, de solo consulta:**

```python
tools=[buscar_politica, dias_de_vacaciones]    # RAG y una consulta por empleado
```

**2 · Middleware y salida estructurada:**

```python
class Respuesta(BaseModel):
    texto: str
    politicas_citadas: list[str]
    derivar_a_rrhh: bool

agente = create_agent(modelo, tools,
    middleware=[PIIMiddleware(...), SummarizationMiddleware(...)],
    response_format=Respuesta)
```

POR QUÉ

Solo consulta y equivocarse sale barato.

Si mañana pudiera pedir vacaciones, pasaría a LangGraph: acción con efecto y un sí claro.

Fuentes: LangChain, «Built-in middleware»; LangChain, «Structured output»

---

<!-- diapositiva 41 -->

## Caso 2 · Las reservas de Brasa Norte

CASO 2 · FICTICIO

> **«Brasa Norte, un restaurante, quiere reservar mesa por WhatsApp: fecha, hora, número de personas y nombre; cambiar o cancelar una reserva existente.**  
> **Las mesas de más de ocho personas las aprueba el encargado.»**

**1 · ¿LangChain o LangGraph?**

Usad la matriz y las cinco preguntas, y decid por qué.

**2 · En profundidad**

Si es LangGraph: estado, nodos y ruta.

Si es LangChain: herramientas, middleware y salida.

---

<!-- diapositiva 42 -->

## Caso 2 · Solución: LangGraph, con una pausa

RESERVAS DE BRASA NORTE · SOLUCIÓN

**1 · Decisión: LangGraph. La ruta que decide el código:**

```
comensales > 8  →  interrupción: el encargado aprueba antes de reservar
```

**2 · Estado y nodos:**

```python
class Estado(TypedDict):
    reserva_id: str | None      # si viene a cambiar o cancelar
    fecha: str | None
    hora: str | None
    comensales: int | None
    nombre: str | None
    pendiente: str | None       # qué dato falta

interpretar → buscar_reserva → pedir_dato → ofrecer_horas → confirmar → reservar
```

POR QUÉ

Datos en orden, una reserva que no puede quedar a medias y una regla de grupos que no debe depender del prompt.

Fuente: LangChain, «Persistence»

---

<!-- diapositiva 43 -->

## Lo que se repite en los casos

**LANGCHAIN**

- Solo consulta o informa.
- Equivocarse sale barato.
- Middleware para datos personales y fallos.

**LANGGRAPH**

- Acción con efecto y un sí claro.
- Datos en orden y estado entre turnos.
- Reglas que deciden la ruta del turno.

---

<!-- diapositiva 44 -->

## Tres asistentes publicados que usan LangChain

CASOS REALES

Publicados por LangChain sobre sus clientes.

1. **Snyk Assist**  
   Agente conversacional de soporte; usa el middleware para contexto, guardarraíles y modelo de reserva.
2. **Morningstar «Mo»**  
   Chatbot para analistas financieros con RAG y ReAct, de 2023.
3. **AppFolio Realm-X**  
   Su primera versión usaba el agente de LangChain; al crecer pasó a LangGraph.

Fuentes: LangChain, «How Snyk Turned an Internal Support Agent into a Customer Feature»; LangChain, «Morningstar Intelligence Engine puts personalized investment insights at analysts' fingertips»; LangChain, «How AppFolio transformed property management workflows with Realm-X»

---

<!-- diapositiva 45 -->

## Klarna, Lyft, AppFolio y LinkedIn atienden con LangGraph

CASOS REALES

**Klarna**  
Asistente de atención al cliente: pagos, reembolsos y escalados, enrutados con LangGraph.

**Lyft**  
AI Assist para conductores y pasajeros: cada subagente es un StateGraph.

**AppFolio Realm-X**  
Asistente conversacional para gestores inmobiliarios; pasó de LangChain a LangGraph.

**LinkedIn SQL Bot**  
Chatbot interno que convierte preguntas en SQL, con varios agentes.

Casos publicados por LangChain, salvo LinkedIn, que lo cuenta en su blog.

Fuentes: LangChain, «How Klarna's AI assistant redefined customer support at scale for 85 million active users»; LangChain, «How Lyft Built a Self-Serve AI Agent Platform for Customer Support with LangGraph and LangSmith»; LangChain, «How AppFolio transformed property management workflows with Realm-X»; LinkedIn, «Practical Text-to-SQL for Data Analytics»

---

<!-- diapositiva 46 -->

## En Ondo, cada pieza trabaja en su capa

UN TURNO, POR CAPAS

**Pipecat** (OYE Y HABLA) → **LangChain** (LLAMA AL MODELO) → **Pydantic** (VALIDA LO QUE ENTIENDE) → **LangGraph** (DECIDE EL PASO) → **MCP** (HACE LA ACCIÓN)

EN EL KIT

llm.py llama al modelo con LangChain, estado.py valida con Pydantic y grafo.py decide con LangGraph.

**Lo que se elige es qué decide el LLM y qué decide el código.**

---

<!-- diapositiva 47 -->

## Un turno de Ondo: código entre dos llamadas al modelo

POR QUÉ ONDO ES UN GRAFO

**Interpretar** (MODELO Y PYDANTIC) → **Ruta** (CÓDIGO) → **Nodo** (FLUJO O ESCALAR) → **Herramientas** (MCP) → **Redactar** (MODELO)

LO QUE NO SE NEGOCIA

- Confirmar antes de reservar
- Comprobar el titular
- Escalar la seguridad
- Aplicar plazo e importe: en código y con tests.

**Ondo dice sí a las cuatro primeras preguntas: por eso es un grafo.**

---

<!-- diapositiva 48 -->

## Dos arquitecturas para el mismo agente

AGENTE CONVERSACIONAL

| | LangGraph con LLM | LangGraph con LangChain |
|---|---|---|
| **Organizar el turno** | LangGraph | LangGraph |
| **Validar lo que devuelve el modelo** | Pydantic | Pydantic |
| **Llamar al modelo** | SDK openai: chat.completions.parse con la clase | ChatOpenAI con with_structured_output |
| **Mensajes** | Se traducen del estado al formato del SDK en cada llamada | Los mismos en el estado, el modelo y los tests |
| **Base de conocimiento** | Embeddings del SDK y coseno con numpy | OpenAIEmbeddings e InMemoryVectorStore |
| **Herramientas MCP** | Cliente de mcp directo | langchain-mcp-adapters |

Un solo proveedor y un equipo pequeño: SDK directo.  
Varios modelos o cambiar de proveedor: LangChain.

---

<!-- diapositiva 49 -->

## LangGraph con LLM: menos capas, más código propio

VENTAJAS Y DESVENTAJAS

**VENTAJAS**

- Menos dependencias y una capa menos.
- La API de OpenAI tal cual, con sus funciones nuevas desde el primer día.
- Errores más cortos y fáciles de leer.

**DESVENTAJAS**

- Cambiar de proveedor es reescribir llm.py.
- Hay que traducir los mensajes en cada llamada.
- El RAG con numpy es explícito en nuestro código y tests.

---

<!-- diapositiva 50 -->

## LangGraph con LangChain

VENTAJAS Y DESVENTAJAS

**VENTAJAS**

- Cambiar de proveedor es cambiar una clase.
- Los mismos mensajes en el estado, el modelo y los tests.
- RAG y MCP con piezas ya hechas.

**DESVENTAJAS**

- Una capa más entre vuestro código y la API.
- Lo nuevo del proveedor llega cuando lo añade LangChain.
- Cambia rápido: la v1 movió lo antiguo a langchain-classic.

Fuente: LangChain, «What's new in LangChain v1»

---

<!-- diapositiva 51 -->

## Desde cero, las specs piden las tres sin nombrarlas

STARTER KIT

1. **LangGraph · arquitectura.md y estado.md**  
   «El turno lo organiza el código, con un estado explícito», separado por conversación.
2. **LangChain · arquitectura.md, requisitos técnicos**  
   Proveedor de modelo intercambiable y un solo formato de mensajes.
3. **Pydantic · intenciones.md y evaluacion.md**  
   «Un objeto con estos campos y estos tipos, validado contra su esquema».

---

<!-- diapositiva 52 -->

# Arquitecturas de voz:  
Cascada o voz a voz

---

<!-- diapositiva 53 -->

## Dos formas de dar voz a un agente

DOS ARQUITECTURAS

<!-- imagen: Cascada: audio → Reconocimiento de voz (STT) → Grafo del agente → Síntesis de voz (TTS) → audio, con un cronómetro más cargado; Voz a voz: audio → Modelo de voz a voz → audio, con un cronómetro más corto -->

---

<!-- diapositiva 54 -->

## En cascada manda el grafo; de voz a voz, el modelo

LO QUE SE GANA Y LO QUE SE PIERDE

**CASCADA (STT → GRAFO → TTS)**

- El grafo controla la conversación.
- Texto en medio: se registra y se evalúa.
- Cada pieza se cambia por separado.  
  Más latencia.

**VOZ A VOZ (REALTIME, GEMINI LIVE)**

- Más natural y rápido; entiende el tono.
- El modelo decide y llama a las herramientas.
- Los flujos pasan a ser instrucciones.

---

<!-- diapositiva 55 -->

## Modelo en cascada: ¿cuándo usar?

**Aseguradora: abrir un parte de accidente**

Matrícula, póliza, lugar y hora tienen que quedar bien, y el parte tiene efectos legales.

Con texto en medio se audita cada turno, y qué pedir y en qué orden lo decide el código.

**Centro de salud: pedir y cambiar citas**

Nombres, fechas y especialidades tienen que entenderse exactos.

Se pone un reconocimiento de voz con vocabulario médico sin tocar el resto, y los datos de salud pueden quedarse en servidores propios.

POR QUÉ

Encaja mejor donde cada error se paga.

Cada pieza se elige, se mide y se cambia por separado, y el texto en medio se audita y se evalúa.

A cambio, la respuesta tarda unos cientos de milisegundos más.

---

<!-- diapositiva 56 -->

## La voz a voz encaja donde manda la naturalidad

**Tutor de idiomas: conversación libre**

Lo que se evalúa es cómo habla el alumno: pronunciación, entonación, dudas.

El modelo de audio oye el sonido; en cascada, el STT lo convierte en texto y esa información se pierde.

**Recepción de un hotel: preguntas abiertas**

Horarios, cómo llegar, qué hacer cerca: muchas preguntas y pocas acciones con efecto.

Pesa que conteste rápido y suene natural; reservar un servicio pasa por una herramienta que valida el servidor.

POR QUÉ

Un solo modelo escucha y habla: menos latencia, interrupciones más naturales y el tono del cliente.

A cambio hay menos control y menos texto que auditar, así que las acciones con efecto se validan fuera del modelo.

Fuente: OpenAI, «Getting started with the Realtime API»

---

<!-- diapositiva 57 -->

## Las reglas críticas se quedan en el servidor

DONDE VIVEN LAS REGLAS

> **Seguridad, devoluciones de más de 1.500 € y pedidos ajenos: en las herramientas o en el código.**

**En cascada**  
Siguen en el grafo y en el servidor MCP, como hasta ahora.

**De voz a voz**  
Pasan a las herramientas, que validan en el servidor lo que pida el modelo.

---

<!-- diapositiva 58 -->

## Actividad · ¿Cascada o voz a voz?

1. **Atención al cliente**  
   Pedidos, citas, devoluciones y baterías que huelen a quemado.
2. **Un banco**  
   Bloquear una tarjeta robada a cualquier hora.
3. **Una pizzería**  
   Tomar pedidos para llevar.

CRITERIOS

Quién controla, qué cuesta un error, si hay que registrar lo dicho y la latencia.

---

<!-- diapositiva 59 -->

## [Anexo] Ondo y el banco, en cascada; la pizzería, de voz a voz

Cuanto más cuesta un error, más control hace falta.

**Atención al cliente · cascada**  
Reglas de seguridad y de dinero en código, y texto para evaluar.

→

**Banco · cascada**  
Bloquear una tarjeta tiene que quedar registrado y confirmado.

→

**Pizzería · voz a voz**  
Un error se corrige en el mismo pedido; importa la naturalidad.

---

<!-- diapositiva 60 -->

## La espera que cuenta acaba en la primera palabra

TRES TRAMOS

Entre personas, el hueco medio entre turnos es de 0,2 segundos. Aquí se suman tres tramos.

1. **Fin de turno y STT**  
   Decidir que ha terminado de hablar y transcribirlo.
2. **Grafo y herramientas**  
   En Ondo, de 2 a 3 segundos: dos llamadas al modelo y el servidor MCP.
3. **TTS**  
   Generar el primer trozo de audio y mandarlo.

Fuente: Stivers et al., PNAS, «Universals and cultural variation in turn-taking in conversation»

---

<!-- diapositiva 61 -->

## Cada tramo tiene su forma de recortarse

TÉCNICAS POR TRAMO

**Fin de turno**  
Un detector que usa audio y contexto, además del silencio.  
Detección por intención y/o por silencio

**Interpretar**  
Un modelo más pequeño y rápido para entender.

**Streaming TTS**  
Streaming: empieza a hablar con la primera frase.

**Frases rápidas para procesos largos**  
Una frase de espera: «Un momento, lo miro».

Medir antes de optimizar, cuánto tarda el modelo en cada turno end-to-end antes de entrar en optimizar cada paso.

---

<!-- diapositiva 62 -->

## Métricas en producción

QUÉ SE MIDE

Se mide la primera palabra, no la media

1. **Llamadas activas**  
   Para escalar
2. **Primera palabra**  
   Percentil 95
3. **Errores**  
   Por proveedor
4. **Coste**  
   Por llamada
5. **Escalados**  
   Por motivo
6. **Calidad**  
   Evaluación del modelo (día 2)

---

<!-- diapositiva 63 -->

## Seis cifras dicen si un agente de voz está listo para clientes

CON QUÉ SE COMPARA

Referencias publicadas; las de proveedor, marcadas.

1. **Latencia voz a voz**  
   Mediana ≤ 0,8 s; se nota a partir de 1,5 s
2. **Éxito de la tarea**  
   ≥ 90 %, mirado en el sistema (proveedor)
3. **Resuelto a la primera (FCR)**  
   ≥ 70 %; excelente desde el 80 %
4. **Satisfacción (CSAT)**  
   85 % muy satisfechos, como una persona
5. **Contención resuelta**  
   Hasta 70 % en tareas acotadas (proveedor)
6. **Errores de transcripción (WER)**  
   Humano al teléfono: del 6 al 11 %

Fuentes: Daily, «Advice on Building Voice AI in June 2025»; Daily, «Voice AI & Voice Agents: An Illustrated Primer»; SQM Group, «What is a Good First Call Resolution Rate?»; SQM Group, «The Top 10 Contact Center Customer Service Metrics to Measure»; Twilio, «What good looks like: CX benchmarks from 5 enterprise deployments»; Xiong et al., «Achieving Human Parity in Conversational Speech Recognition»

---

<!-- diapositiva 64 -->

## Comprad lo que no os diferencia y construid lo que sí

LA DECISIÓN QUE OS VAN A PEDIR

**COMPRAR UNA PLATAFORMA**

- Agente de voz sencillo
- Validación rápida
- Vapi, Retell, ElevenLabs Agents. Dialogflow CX, Amazon Connect.
- Rápido; pago por minuto; menos control.

**CONSTRUIR CON PIEZAS**

- Las reglas de decisión son críticas, o los datos no pueden salir de nuestro servidor
- El volumen de llamadas encarece el precio por minuto
- Pipecat o LiveKit con grafo.propio
- Más ingeniería que operar.

---

<!-- diapositiva 65 -->

## Resumen

Las decisiones de arquitectura de un agente de voz.

1. **Cascada**  
   Control y texto para evaluar
2. **Voz a voz**  
   Naturalidad y latencia
3. **Las reglas**  
   En el servidor, siempre
4. **Latencia**  
   Desde que calla hasta que oye
5. **Técnicas**  
   Fin de turno, streaming, espera
6. **Comprar o construir**

---

<!-- diapositiva 66 -->

# Audio: reconocer y sintetizar  
STT y TTS

---

<!-- diapositiva 67 -->

## Dos conceptos previos

EL AUDIO DIGITAL

**STT**  
Speech-To-Text  
Transcripción de lo que se dice en un audio a texto puro  
Sin intención ni análisis de emociones

**TTS**  
Text-To-Speech  
Convertir a audio (voz) un texto.  
Conversión de la respuesta de un LLM a voz

Fuentes: OpenAI, «Text to speech»; IETF, «RFC 7874: WebRTC Audio Codec and Processing Requirements»

---

<!-- diapositiva 68 -->

## El audio entra en trozos de 20 milisegundos

EL AUDIO DIGITAL

1. **Muestreo**

   Muestras por segundo:

   - 16.000 en la código,
   - 24.000 en la voz de OpenAI
   - 8.000 en el teléfono.

2. **Trozos de 20 ms**

   Cada trozo de audio es un frame

   Unos 50 frames por segundo.

3. **Compresión**

   WebRTC lo manda en Opus  
   Pipecat lo pasa a PCM, sin comprimir.

PARA RECORDAR

El teléfono es otro transporte, con audio a 8 kHz: el reconocimiento oye peor.

Fuentes: OpenAI, «Text to speech»; IETF, «RFC 7874: WebRTC Audio Codec and Processing Requirements»

---

<!-- diapositiva 69 -->

## El detector de voz decide qué es voz y qué es silencio

SILERO VAD

1. **Probabilidad**

   Un modelo pequeño puntúa cada ventana de audio: ¿es voz humana?

2. **Umbrales**

   Voz si la confianza pasa de 0,7 durante 0,2 s  
   Silencio tras 0,2 s sin voz.

3. **Más que volumen**

   Un golpe fuerte puntúa bajo y una voz baja puntúa alto.

PARA RECORDAR

El detector dice si hay voz. Si el turno ha terminado lo decide otra pieza.

Fuente: Pipecat, «Silero VAD»

---

<!-- diapositiva 70 -->

## Text-to-Speech: síntesis de voz

<!-- imagen: logotipo de ElevenLabs -->

Empresa y plataforma líder de inteligencia artificial especializada en síntesis de voz, audio generativo y agentes conversacionales

<!-- imagen: captura de código que elige el TTS: ElevenLabsTTSService con ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID y eleven_flash_v2_5 si cli.voz es "elevenlabs"; si no, OpenAITTSService con la voz coral -->

---

<!-- diapositiva 71 -->

## Fallos de voz que no se perciben en el agente de chat

**Cifras para leer**  
«22 de noviembre de 2026» y «GLS871054694» de un tirón.

**Datos que nadie recuerda**  
El número de seguimiento entero, sin pedirlo.

**Botones que no se ven**  
«Elige uno de estos huecos», sin decir cuáles.

**Silencio**  
De dos a tres segundos sin nada en cada turno.

Los cuatro se arreglan con diseño, en el mismo modelo.

---

<!-- diapositiva 72 -->

## La misma respuesta, escrita para leer y escrita para oír

«¿CÓMO VA MI PEDIDO?», DE LUCÍA

Respuestas reales del 20/11/2026, con el mismo grafo y los mismos datos.

**Prompt de voz**  
«Tu pedido OND-10231 está enviado y llegará el domingo veintidós de noviembre. Lo transporta GLS. ¿Quieres que te diga el número de seguimiento?»

**Prompt del chat**  
«Tu pedido OND-10231 está enviado y se espera que llegue alrededor del 22 de noviembre de 2026. Puedes seguirlo con el número GLS871054694.»

PARA RECORDAR

Mismos datos y mismo grafo: cambia cómo se redacta.

---

<!-- diapositiva 73 -->

## El prompt de voz cambia cómo se redacta, no qué se decide

EN AGENTE/LLM.PY

El canal elige el prompt: «chat» para leer, «voz» para oír.

1. **Forma**  
   Frases cortas, sin formato, una sola pregunta al final.
2. **Cifras**  
   Números, fechas e importes como se dicen; códigos letra a letra.
3. **Datos**  
   Los largos, solo si los pide; los críticos, repetidos para confirmar.

---

<!-- diapositiva 74 -->

## El prompt de voz cambia cómo se redacta, no qué se decide

<!-- imagen: captura de los prompts PERSONA_ONDO (chat) y PERSONA_ONDO_VOZ (voz) de agente/llm.py, con recuadradas las reglas de números, fechas e importes escritos como se dicen y de los datos largos solo si el cliente los pide -->

---

<!-- diapositiva 75 -->

## El TTS dice exactamente lo que le escribís

CIFRAS, FECHAS Y CÓDIGOS

Lo que se escribe para leer suena mal; se escribe como se dice.

| Para el oído | Para la pantalla |
|---|---|
| «el domingo veintidós» | «22/11/2026» |
| «O, N, D, uno, cero, dos…» | «OND-10231» |
| «mil trescientos setenta y nueve euros» | «1.379 €» |

PARA RECORDAR

Cifras, fechas y códigos se escriben como se dicen antes de llegar al TTS.

---

<!-- diapositiva 76 -->

## Resumen

Cada pieza de la cascada, qué la estropea y cómo se arregla.

1. **Audio**  
   Trozos de 20 ms; 8 kHz en el teléfono
2. **Detector de voz**  
   Silero: 0,7 de confianza, 0,2 s
3. **STT**  
   Vocabulario y confirmar
4. **TTS**  
   Voz elegida y texto para el oído
5. **Prompt de voz**  
   Forma, cifras y datos
6. **Medir**  
   Cada tramo, antes de optimizar

---

<!-- diapositiva 77 -->

# Descanso · 5 minutos

---

<!-- diapositiva 78 -->

# Práctica: Cascada desde cero

---

<!-- diapositiva 79 -->

## Práctica: montar, seguir y medir la cascada

QUÉ VAMOS A HACER

1. **Montar la tubería**  
   Siete piezas en fila; el agente os saluda y contesta.
2. **Seguir un turno frame a frame**  
   Sabéis cuándo recibe el modelo vuestro turno.
3. **Medir cada tramo**  
   Cambiar la voz para usar ElevenLabs.

<!-- imagen: página de la guía de la práctica, «2. Parte 1 · Una cascada desde cero», con el esquema de las siete piezas de la tubería -->

---

<!-- diapositiva 80 -->

## Parte 1 · Montad la tubería con el chat

DOCE MINUTOS

**1 · En modo Agent, primero la spec y después el código, en dos conversaciones:**

```
practica/specs/cascada_minima.md → practica/cascada_minima.py
```

**2 · Lo que tiene que quedar en practica/cascada_minima.py:**

```python
stt = OpenAISTTService(...)    llm = OpenAILLMService(...)    tts = OpenAITTSService(...)
turno_cliente, turno_agente = LLMContextAggregatorPair(LLMContext(), ...)
Pipeline([transporte.input(), stt, turno_cliente, llm, tts,
        transporte.output(), turno_agente])
```

SI SALE UN ERROR AL ARRANCAR

El chat se ha inventado un nombre de Pipecat: pasadle el error y que lo busque en .venv.

---

<!-- diapositiva 81 -->

## Funciona si os saluda y os contesta

ARRANCAR Y HABLAR

**1 · Con el entorno activado:**

```
python -m practica.cascada_minima
```

**2 · En el navegador, con auriculares:**

```
Abrid http://localhost:7860/client y pulsad Connect
«¿Qué bicis tenéis para ir por ciudad?»
```

SI NO OS SALUDA

La tubería sigue sin piezas o el fichero no se guardó: mirad git diff practica/.

---

<!-- diapositiva 82 -->

## Un turno, frame a frame

SIETE MINUTOS

**1 · Arrancad la cascada con la traza y haced una pregunta:**

```
python -m practica.cascada_minima --traza
```

**2 · Un turno real, recortado:**

```
12.766 s  VADUserStoppedSpeakingFrame  el detector deja de oíros
13.362 s  TranscriptionFrame           «¿Qué bicicletas vendéis para ciudad?»
13.364 s  LLMContextFrame              la conversación entera va al modelo
13.962 s  LLMTextFrame                 primer trozo de la respuesta: «Vend»
14.079 s  TTSStartedFrame              la síntesis empieza antes de que el modelo acabe
14.885 s  BotStartedSpeakingFrame      el agente empieza a sonar
```

TRES COSAS QUE BUSCAR

Dónde termina vuestro turno, cuándo recibe el modelo la conversación y qué marca una interrupción.

---

<!-- diapositiva 83 -->

## Paso 5 · De 2,3 segundos, el modelo solo pone 0,6

OCHO MINUTOS

**1 · Arrancad la cascada con los tiempos y haced cuatro o cinco preguntas:**

```
python -m practica.cascada_minima --tiempos
```

**2 · Una respuesta real, desde que dejasteis de hablar:**

```
 200 ms  silencio que espera el detector de voz
 597 ms  transcripción (STT)
 595 ms  pensar la respuesta (LLM)
 113 ms  juntar una frase entera para el TTS
 809 ms  síntesis de voz (TTS)
2320 ms  TOTAL, hasta que suena el agente
```

PARA COMPARAR

Entre dos personas, el hueco medio entre turnos ronda los 0,2 segundos.

Fuente: Stivers et al., PNAS, «Universals and cultural variation in turn-taking in conversation»

---

<!-- diapositiva 84 -->

## Paso 6 (opcional) · Cambiar la voz es cambiar una pieza

DIEZ MINUTOS, EN CLASE O EN CASA

**1 · En el .env, vuestra clave y el ID de una voz en español de elevenlabs.io:**

```
ELEVENLABS_API_KEY=…    ELEVENLABS_VOICE_ID=…
```

**2 · En modo Agent, solo el TTS. Después, --tiempos y las mismas preguntas:**

```text
Cambia la spec practica/specs/cascada_minima.md y después
practica/cascada_minima.py para cumplirla: solo el TTS, que pasa a
ElevenLabsTTSService con ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID
y el modelo eleven_flash_v2_5. Ninguna otra pieza.
```

LO QUE DEMUESTRA

La tubería no se entera: git diff cambia la spec, el TTS y su import.

Fuente: ElevenLabs, «Models»

---

<!-- diapositiva 85 -->

# Pipecat: frames, turnos e interrupciones

---

<!-- diapositiva 86 -->

## Pipecat es una tubería de procesadores

LA CASCADA EN CÓDIGO

<!-- imagen: Navegador → audio → Reconocimiento (STT) → texto → Turno del cliente → Grafo de Ondo → Síntesis (TTS) → audio → Navegador, con una flecha de «interrupción» del turno del cliente a la síntesis -->

---

<!-- diapositiva 87 -->

## Todo lo que pasa por la tubería es un frame

TRES FAMILIAS

1. **Datos**

   Audio y texto

   - TranscriptionFrame
   - LLMTextFrame

2. **Control**

   Inicio y fin

   - LLMFullResponseStartFrame
   - TTSStartedFrame.

3. **Sistema**

   Urgentes

   - UserStartedSpeakingFrame
   - InterruptionFrame.

PARA RECORDAR

Los de sistema van por una cola con prioridad: una interrupción no espera al audio pendiente.

Fuente: Pipecat, «Pipeline & Frame Processing»

---

<!-- diapositiva 88 -->

<!-- imagen: captura de una conversación por voz con Ondo (saludo, pregunta del cliente por bicicletas de montaña o de carretera y respuesta del agente) y del registro de eventos con botOutput, userStartedSpeaking, botInterrupted, userTranscript y botStartedSpeaking -->

---

<!-- diapositiva 89 -->

<!-- imagen: captura de la traza de un turno real: transcripciones de Whisper, VADUserStartedSpeakingFrame y VADUserStoppedSpeakingFrame, resultado de smart turn (INCOMPLETE y COMPLETE), LLMContextFrame y el primer LLMTextFrame -->

---

<!-- diapositiva 90 -->

## Quién habla y cuándo lo deciden tres piezas

TURNOS

1. **Detector de voz**

   Silero, el VAD (Voice Actiity Detector) distingue voz de silencio.

2. **Fin de turno**

   Usa audio y contexto: «mi email es…» no ha terminado.

3. **Interrupción**

   Si el cliente habla encima, el TTS se corta y escucha.

PARA RECORDAR

Esperar poco corta al cliente.

Esperar mucho deja silencios.

Fuentes: Pipecat, «Smart Turn Overview»; Pipecat, «Silero VAD»

---

<!-- diapositiva 91 -->

## Fin de turno: por silencio o por significado

**Por silencio**  
Cierra el turno tras unos segundos sin voz nueva.  
Una pausa a media frase corta el turno.

**Por significado**  
Smart turn escucha el final de la frase y decide si suena a terminada.

<!-- imagen: captura de código con la función estrategias_de_fin_de_turno, que devuelve SpeechTimeoutUserTurnStopStrategy con SILENCIO_FIN_DE_TURNO si fin_de_turno es "silencio" y, si no, default_user_turn_stop_strategies() -->

Fuente: Pipecat, «Smart Turn Overview»

---

<!-- diapositiva 92 -->

## Una pausa entre dos frases puede cerrar el turno

UN CASO REAL

> **«Quiero cita en Madrid.» [pausa] «Mi email es…»:**

**Qué ocurre**  
El agente empieza a contestar tras la pausa.  
La segunda frase del email interrumpe al agente

**Consecuencia**  
La respuesta a la primera frase se pierde y el agente sólo oye el email.

La solución es juntar lo que dijo el cliente desde la última respuesta que oyó, aunque haya habido interrupciones

---

<!-- diapositiva 93 -->

## Al interrumpir, el agente se calla y guarda solo lo que dijo

**Qué pasa**  
El agregador del cliente emite un InterruptionFrame y se vacían las colas.

**Qué se guarda**  
El agregador del agente añade a la conversación lo que llegó a sonar.

PARA RECORDAR

En el turno siguiente, el modelo sabe hasta dónde le escuchasteis.

Fuente: Pipecat, «Interruptions»

---

<!-- diapositiva 94 -->

## Esperas

En un agente voz, **dos segundos** de silencio ya parecen un fallo

**Frase de espera**  
«Un momento, lo miro» si el grafo tarda más de dos segundos (en el kit).

**Streaming**  
El TTS empieza con la primera frase de la respuesta, sin esperar al resto.

PARA RECORDAR

El cliente tiene que saber que se le ha oído.

---

<!-- diapositiva 95 -->

## Esperas

<!-- imagen: captura de los tiempos de una respuesta: 200 ms del detector de voz, 502 ms de STT, 9 ms de fin de turno, 606 ms del LLM o grafo, 256 ms de juntar una frase, 1187 ms de TTS y 2762 ms en total -->

Los mayores cuellos de botella son:

- TTS: 1187 ms
- LLM: 606 ms
- STT: 502 ms

---

<!-- diapositiva 96 -->

## Mejoras en el tiempo de espera de un modelo en cascada

**Reducir la latencia del TTS**  
Es el tramo más caro. Si se usa una voz/modelo más rápido, suele ser la mejora más visible.

**Hacer más corta la respuesta del LLM**  
Menos texto implica menos inferencia y menos TTS. El prompt ya empuja a frases cortas, pero se puede reforzar más.

**Bajar el coste del LLM**  
Un modelo más ligero o menos contexto en conversación puede recortar esos 606 ms.

**Emitir audio antes, no esperar tanto a “juntar una frase”**  
Esos 256 ms de agregación se pueden reducir si se empieza a sintetizar antes, cuando el texto ya es pronunciable.

**Ajustar el VAD si se acepta más agresividad**  
Los 200 ms del detector de voz no son lo principal, pero pueden bajar algo el tiempo desde que el cliente calla hasta que arranca el turno.  
Riesgo: cortar antes de tiempo.

---

<!-- diapositiva 97 -->

## Entendiendo el código

<!-- imagen: captura de los ajustes de canales/voz.py: SILENCIO_DETECTOR = 0.2, FIN_DE_TURNO = "significado", SILENCIO_FIN_DE_TURNO = 0.6, FRASE_DE_ESPERA = "Un momento, lo miro." y ESPERA_ANTES_DE_LA_FRASE = 2.0, con sus comentarios -->

---

<!-- diapositiva 98 -->

## Mejoras de audio: listar las opciones

LO QUE EN EL CHAT ERA UN BOTÓN, EN VOZ ES UNA PREGUNTA

Respuestas reales del agente al pedir cita en Madrid.  
Las opciones, se dicen.  
Como mucho, 3 opciones.

**Con reglas específicas de voz**  
«…el sábado veintiuno a las diez, el sábado a las once o el lunes veintitrés a las diez. ¿Cuál prefieres?»

**Con reglas genéricas de respuesta del agente**  
«Por favor, elige uno de estos huecos para tu cita.» Y no dice cuáles.

PARA RECORDAR

Más de tres opciones no caben en la memoria de quien escucha.

---

<!-- diapositiva 99 -->

## Resumen

Lo que pasa dentro de la tubería en cada turno.

1. **Frames**  
   De sistema, de datos y de control
4. **Interrupción**  
   Se calla y guarda solo lo dicho
2. **Fin de turno**  
   Por silencio o por significado
5. **Si tarda o no para**  
   Frase de espera y límite de turno
3. **Opciones**  
   Las dice, como mucho tres

---

<!-- diapositiva 100 -->

# Del navegador al teléfono

---

<!-- diapositiva 101 -->

## Twilio

<!-- imagen: captura de la web de Twilio, «The platform for conversations in the AI era», y logotipos de Vonage, Telnyx y Sinch -->

**Competidores**

---

<!-- diapositiva 102 -->

## Twilio

**Twilio** es una empresa estadounidense de CPaaS (*Communications Platform as a Service*): vende las comunicaciones como APIs.

En lugar de contratar líneas y centralitas, un desarrollador compra números de teléfono y, con unas pocas llamadas a la API, su aplicación puede:

- hacer y recibir llamadas;
- enviar SMS y mensajes de WhatsApp;
- verificar usuarios con códigos;
- montar un centro de contacto.

Cobra por uso: por minuto, por mensaje y por número al mes.

En un agente conversacional, Twilio es lo que lo conecta con la red telefónica y con la mensajería.  
El número recibe la llamada y Twilio la entrega a tu servidor. Hay dos formas:

- **ConversationRelay**: Twilio hace el reconocimiento y la síntesis de voz, y tu servidor solo intercambia texto.
- **Media Streams**: Twilio te manda el audio en bruto y montas tú la cascada, por ejemplo con Pipecat.

---

<!-- diapositiva 103 -->

## Cuatro formas de llevar el agente a Twilio

QUÉ RECIBE VUESTRO CÓDIGO EN CADA UNA

| | Canal | Quién oye y habla | Qué le llega a vuestro código |
|---|---|---|---|
| **Webhook de mensajería** | SMS y WhatsApp | Nadie: es texto | Un POST con Body y From |
| **ConversationRelay** | Llamadas | Twilio: STT y TTS | Texto por WebSocket |
| **Media Streams + Pipecat** | Llamadas | Vuestra cascada | Audio por WebSocket |
| **Twilio Agent Connect** | Voz, SMS, WhatsApp, RCS y chat | Twilio, con ConversationRelay | Mensajes, a través de su SDK |

Para un agente con grafo propio: webhook para el chat y ConversationRelay para el teléfono.

Fuentes: Twilio, «Receive and Reply to Incoming Messages - Python»; Twilio, «Conversation Relay»; Twilio, «TAC overview»

---

<!-- diapositiva 104 -->

## ConversationRelay: Twilio oye y habla; el grafo decide

UNA LLAMADA, POR PIEZAS

**Teléfono** (EL CLIENTE LLAMA) → **Twilio** (STT: DEEPGRAM O GOOGLE) → **WebSocket** (TEXTO EN JSON) → **Agente LangGraph** (AGENTE.RESPONDER) → **Twilio** (TTS: ELEVENLABS, GOOGLE O AMAZON)

LO QUE CAMBIA

El código solo ve texto: el grafo, las herramientas y los tests son los mismos que en Telegram.

0,07 $ por minuto de ConversationRelay, más coste de la llamada  
*Precios de octubre de 2026*

Fuentes: Twilio, «Conversation Relay»; Twilio, «Conversational AI solutions pricing»

---

<!-- diapositiva 105 -->

## ConversationRelay o Media Streams: quién lleva el audio

DOS FORMAS DE ATENDER UNA LLAMADA

**CONVERSATIONRELAY**

- Twilio hace el STT y el TTS.
- El código solo ve texto.
- Menos piezas que mantener.

**MEDIA STREAMS + PIPECAT**

- Audio μ-law a 8 kHz por WebSocket.
- Cascada y código propio: detector, turno y voz.
- Más control y más servidores a mantener.

Fuentes: Twilio, «Conversation Relay»; Twilio, «Media Streams - WebSocket Messages»

---

<!-- diapositiva 106 -->

## Un número español exige papeles; el navegador, no

PARA PRACTICAR Y PARA LA DEMO

**NÚMERO DE TELÉFONO ESPAÑOL**

- Bundle regulatorio a nombre de una empresa.
- Dirección en la zona del prefijo.
- Unos 5,50 $ al mes.

**VOZ EN EL NAVEGADOR**

- Sin número ni trámites.
- Pipecat en local, con WebRTC.

Fuentes: Twilio, «Spain: Regulatory Guidelines»; Twilio, «Programmable Voice Pricing in Spain»

---

<!-- diapositiva 107 -->

# Producción, buenas prácticas y personas

---

<!-- diapositiva 108 -->

## Un minuto de llamada cuesta de 1 a 11 céntimos de dólar

COSTE VARIABLE POR MINUTO DE LLAMADA (USD)

| Arquitectura | $ por minuto | Llamada de 3 min |
|---|---:|---:|
| **Navegador, cascada propia (sin teléfono)** | 0,013 | 0,04 $ |
| **Twilio + cascada propia (OpenAI)** | 0,031 | 0,09 $ |
| **Twilio + cascada propia (voz de ElevenLabs)** | 0,045 | 0,13 $ |
| **Twilio + voz a voz (gpt-realtime-2.1-mini)** | 0,032 | 0,10 $ |
| **Twilio + voz a voz (gpt-realtime-2.1)** | 0,063 | 0,19 $ |
| **Twilio ConversationRelay + LLM propio** | 0,092 | 0,28 $ |
| **Vapi, todo incluido** | 0,100 | 0,30 $ |
| **Retell, todo incluido** | 0,110 | 0,33 $ |

Lo que cambia el precio es quién hace la voz: vuestro código, Twilio o una plataforma.

Fuentes: OpenAI, «Pricing»; Twilio, «Voice pricing: Spain»; Twilio, «Conversations pricing»; ElevenLabs, «API pricing»; Dupple, «Vapi vs Retell AI 2026»

---

<!-- diapositiva 109 -->

## En la cascada propia, lo más caro es la línea, no la IA

QUÉ SE PAGA: TWILIO + CASCADA PROPIA CON LOS MODELOS ACTUALES DE OPENAI

| Pieza | Qué se paga | Precio | Por minuto |
|---|---|---|---:|
| **Línea** | Twilio: recibir la llamada en un número español | 0,0178 $/min | 0,018 $ (48 %) |
| **STT** | gpt-live-transcribe, mientras habla el cliente | 0,017 $/min de audio | 0,008 $ (20 %) |
| **LLM** | gpt-6-luna: interpretar y redactar en cada turno | 0,10 / 0,50 $ por M de tokens | 0,001 $ (3 %) |
| **TTS** | gpt-realtime-2.1-mini, mientras habla el agente | 20 $ por M de tokens de audio | 0,011 $ (29 %) |
| **Número** | Número local español | 5,50 $/mes | fijo |
| **Servidor** | La cascada, hasta unas 20 llamadas a la vez | ~80 $/mes (supuesto) | fijo |
| **Personas** | Desarrollo, mantenimiento, evaluación y casos que pasan a una persona | según el equipo | suele ser lo que más pesa |

Un modelo más barato apenas mueve el total; acortar las llamadas, sí.

Fuentes: OpenAI, «Pricing»; Twilio, «Voice pricing: Spain»

---

<!-- diapositiva 110 -->

## La plataforma gana con poco volumen; la propia, con mucho

COSTE AL MES POR ESCENARIO (USD, CON NÚMERO Y SERVIDORES)

| Arquitectura | Piloto 200 × 3 min | Pyme 2.000 × 3 min | Gran empresa 50.000 × 5 min |
|---|---:|---:|---:|
| **Navegador, cascada propia** | 88 $ | 160 $ | 3.570 $ |
| **Twilio + cascada propia (OpenAI)** | 104 $ | 272 $ | 8.025 $ |
| **Twilio + cascada propia (ElevenLabs)** | 112 $ | 353 $ | 11.400 $ |
| **Twilio + voz a voz mini** | 105 $ | 277 $ | 8.352 $ |
| **Twilio + voz a voz** | 123 $ | 464 $ | 16.396 $ |
| **Twilio ConversationRelay** | 141 $ | 640 $ | 23.332 $ |
| **Vapi** | 60 $ | 600 $ | 25.000 $ |
| **Retell** | 66 $ | 660 $ | 27.500 $ |

Es lo que cuesta el consumo, no el proyecto: el desarrollo y el mantenimiento van aparte.

Fuentes: OpenAI, «Pricing»; Twilio, «Voice pricing: Spain»; Twilio, «Conversations pricing»; ElevenLabs, «API pricing»; Dupple, «Vapi vs Retell AI 2026»

---

<!-- diapositiva 111 -->

## Ocho prácticas para diseñar agentes conversacionales

LO QUE DICEN LAS GUÍAS

Recogidas de las guías de diseño de Google, OpenAI, Anthropic, NN/g y Rasa.

1. **Lo más simple que funcione**  
   Un agente con herramientas antes que varios
2. **Herramientas claras**  
   Nombres sin ambigüedad, como user_id
3. **Saludo con lo que sabe hacer**  
   Temas en el chat; en voz, saludo corto
4. **Turnos cortos**  
   En voz, una o dos frases por turno
5. **Confirmar los datos críticos**  
   «¿Quieres decir X?» antes de actuar
6. **Escalado con reglas**  
   Tras fallos repetidos o acciones de riesgo
7. **Evals desde el primer día**  
   Casos de prueba contra regresiones
8. **Conversaciones reales**  
   Leerlas y entrenar con las más frecuentes

**El primer diseño es una hipótesis que corrigen las conversaciones reales.**

Fuentes: Google Cloud, «General agent design best practices»; Google Cloud, «Voice agent design best practices»; OpenAI, «A practical guide to building agents»; Anthropic, «Building effective agents»; Anthropic, «Writing effective tools for agents»; Nielsen Norman Group, «10 Guidelines for Designing Your Site’s AI Chatbots»; Rasa, «Conversation-Driven Development: 2022 update»

---

<!-- diapositiva 112 -->

## Qué cifras son aceptables en un agente de voz

TABLA RESUMEN · REFERENCIAS PUBLICADAS

| Métrica | Cómo se mide | Aceptable | Objetivo |
|---|---|---:|---:|
| **Latencia voz a voz (mediana)** | Del silencio del cliente al primer audio | ≤ 1,5 s | ≤ 0,8 s |
| **Primer token del modelo** | Desde que llega el texto hasta el primer token | ≤ 0,6 s | ≈ 0,5 s |
| **Errores de transcripción (WER)** | Palabras mal transcritas sobre el total | ≤ 11 % | ≤ 6 % |
| **Éxito de la conversación** | Tarea hecha, comprobada en el sistema | ≈ 90 % | > 99 % |
| **Resolución a la primera (FCR)** | Encuesta al terminar la llamada | 70 a 79 % | ≥ 80 % |
| **Satisfacción (CSAT)** | Muy satisfechos en la encuesta | ≥ 77 % | ≥ 85 % |
| **Contención** | Llamadas cerradas sin persona | Según el alcance | Hasta 70 % |

La contención sola engaña: se lee junto a la resolución y la satisfacción.

Fuentes: Daily, «Advice on Building Voice AI in June 2025»; Daily, «Voice AI & Voice Agents: An Illustrated Primer»; SQM Group, «What is a Good First Call Resolution Rate?»; SQM Group, «The Top 10 Contact Center Customer Service Metrics to Measure»; Twilio, «What good looks like: CX benchmarks from 5 enterprise deployments»; Xiong et al., «Achieving Human Parity in Conversational Speech Recognition»

---

<!-- diapositiva 113 -->

## Ejercicios complementarios

**Ejercicio 1 · Agente desde cero**  
Specs Driven Development de un agente conversacional partiendo desde un encargo inicial.

**Ejercicio 2 · Diseño de agentes**  
Tres escenarios propios y un criterio nuevo del juez. Medir y decidir de quién es cada fallo.

<!-- imagen: portadas de los ejercicios complementarios 1 («Un agente desde cero con specs») y 3 («Diseño de agentes») del día 3 -->

---

<!-- diapositiva 114 -->

<!-- imagen: mapa del mundo con las sedes de EBIS Business Techschool -->

USA
