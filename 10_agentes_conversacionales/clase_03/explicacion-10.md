# Sesión 3: Un agente desde cero, la voz y el teléfono

Explicación sencilla del día 3 del Tema 10, centrada en las ideas principales. Se construye a partir de los `.md` de `clase_03/`: las diapositivas de la sesión, los dos ejercicios de clase («Agente desde cero» y «Agente de voz por dentro») y los dos ejercicios complementarios con su corrección. Lo que se cuenta del código sale de esos materiales; la práctica de voz usa el kit del día 3 (la rama `dia3` del repositorio del profesor), no la copia de `../ondo-agente/`.

---

## 0. Dónde estamos

### El mapa del tema

| Día | Bloque | Qué se hace |
|---|---|---|
| 1 · 23/11 | Diseño y chat | Reglas para diseñar una conversación, el agente de Ondo por dentro y el bot de Telegram |
| 2 · 25/11 | Tests y evaluación | Completar la cita y la devolución con tests primero y medir el agente |
| **3 · 30/11** | **Desde cero, voz y teléfono** | Construir un agente partiendo solo del encargo, elegir librerías, dar voz al agente con Pipecat y llevarlo al teléfono (esta sesión) |

### La idea de toda la sesión

Hasta hoy el agente de Ondo **venía hecho** y se completaba. Hoy se responden tres preguntas que aparecen cuando el agente es tuyo:

1. **¿Cómo lo empiezo desde cero?** Primero la intención del cliente, después las *specs* (especificaciones) y al final el código, que escribe el asistente tarea a tarea.
2. **¿Con qué lo construyo?** LangChain, LangGraph y Pydantic no compiten: cada una cubre una capa. Lo que se elige es **quién decide el siguiente paso**: el modelo o el código.
3. **¿Cómo le doy voz?** Una **cascada** (oír → texto → grafo → texto → hablar) o un modelo **de voz a voz**. Cuanto más cuesta un error, más control hace falta.

Y un hilo que lo atraviesa todo: **lo que no puede fallar va en código o en el servidor, nunca solo en el prompt**.

### Las nueve partes de la clase

1. Repaso
2. Un agente desde cero (Specs Driven Development)
3. LangChain, LangGraph y Pydantic
4. Arquitecturas de voz: cascada o voz a voz
5. Reconocer y sintetizar audio: STT y TTS
6. [Práctica] Audio en cascada
7. Dentro de Pipecat
8. Del navegador al teléfono: Twilio y competidores
9. Producción, buenas prácticas y personas

---

## 1. Repaso: dónde vive cada regla y quién ve cada fallo

Es la corrección del complementario 1 del día 2. Está explicado con detalle en la sección 7.1 de `../clase_02/explicacion-10.md`; aquí, lo esencial.

**Dónde vive una regla.** En Navidad el plazo de devolución pasa de 30 a 45 días. Hay que cambiar **dos sitios**: la política (`devoluciones.md`, lo que **explica** el RAG) y `PLAZO_DIAS` (lo que **decide** el código). Si cambias solo uno, el agente dice «45 días» y aplica 30.

**Quién ve cada fallo.** Hay ocho fallos y cuatro «vigilantes»: los tests ven **un paso**, las comprobaciones de la suite miran **los datos**, el juez **lee** la conversación y lo demás solo lo ves **leyendo tú**. Por ejemplo, que el agente prometa cambiar una dirección sin tener herramienta para eso no lo marca nadie.

**El ciclo de medir.** En clase se repitió con el asistente: «analiza los últimos resultados de la suite, dime qué falla, en qué punto exacto y cómo mejorarlo», y después «convierte el análisis en una lista de cambios concretos por fichero». Antes: 7 de 10 escenarios y 8 de 10 pasos a persona correctos. Después: **10 de 10** en los dos, y de 5,2 a 3,7 turnos de media. Luego se ampliaron los escenarios (una conversación de viajes que no tiene nada que ver con Ondo y un pedido que el agente no puede hacer).

**Evaluar al juez.** Se votaron tres conversaciones reales. El juez acertó en una (el bucle de `pedido_ajeno`) y falló en dos, **siempre hacia el mismo lado**:

> **El juez es más estricto que su propia rúbrica.** Un juez también se evalúa.

---

## 2. Un agente desde cero: Specs Driven Development

### 2.1 La pregunta

> «¿Cómo creo un agente conversacional desde cero, con un asistente de IA?»

La respuesta de la clase es **Specs Driven Development** (desarrollo guiado por especificaciones): **primero la intención, después las specs**. El código lo escribe el asistente, **tarea a tarea y con tests**.

Es lo mismo que el día 2 («los tests son la especificación»), pero un paso antes: el día 2 ya había un agente y unas reglas escritas; hoy solo hay **una nota del cliente**.

### 2.2 El recorrido

```
encargo.md  →  respuestas.md  →  specs/  →  requirements.txt · AGENTS.md · PLAN.md  →  el agente
(la intención    (lo que decides    (qué tiene que     (qué se instala, cómo trabaja      (tarea a tarea,
 de Ondo)         tú)                hacer el agente)    el asistente, en qué orden)        tests primero)
```

| Fichero | Para quién | Qué dice |
|---|---|---|
| `encargo.md` | Todos | Qué quiere el cliente, con sus palabras **y sus huecos** |
| `respuestas.md` | Todos | Las preguntas al encargo y lo que se decidió en cada una |
| `specs/` | El asistente y el equipo | Qué hace el agente, por dominio, con reglas que se pueden probar |
| `AGENTS.md` | El asistente | Cómo trabajar en el proyecto: instalar, probar, estilo, seguridad |
| `PLAN.md` | El asistente y tú | En qué orden se construye, tarea a tarea |

### 2.3 `AGENTS.md` dice cómo trabajar; las specs, qué construir

Son dos ficheros con dos trabajos distintos, y no se mezclan:

| `AGENTS.md` | `specs/` |
|---|---|
| Formato de agents.md: setup, tests, estilo, seguridad | Qué hace el agente y qué no |
| Tests primero, después el código | Las reglas de negocio, **en un sitio** |
| **Remite a las specs: no copia reglas** | Conversaciones de ejemplo por flujo |

Si `AGENTS.md` copiara una cifra («30 días») y luego cambiara la política, tendrías la regla en dos sitios: justo el problema del repaso.

La carpeta de specs de referencia tiene un fichero por dominio: `producto`, `conversacion`, `intenciones`, `estado`, `politicas` (plazos, importes, garantía, horario: **la fuente de las reglas**), `datos`, `herramientas`, `escalado`, `evaluacion` y una carpeta `flujos/` con `pedido`, `cita`, `devolucion` e `informacion`.

### 2.4 El punto de partida solo tiene el encargo

La rama `starter-kit` del repositorio es una rama aparte **sin nada del kit**: `README.md`, `encargo.md` y `.gitignore`. **Ni specs, ni `AGENTS.md`, ni código.** Todo sale del encargo, con prompts.

### 2.5 Dos specs que merecen atención

**Los datos simulados también se especifican** (`specs/datos.md`):

- **Casos con nombre**: Javier devuelve a los 12 días y Marta a los 45. Cada test tiene su cliente.
- **Fecha de referencia**: los pedidos guardan «hace N días» y `ONDO_HOY` fija el día de los tests.
- **Semilla fija**: el generador produce siempre los mismos ficheros.
- **Una sola fuente**: `politicas.md` da las cifras al código y a la base de conocimiento.

> Las conversaciones que queréis probar dicen qué datos hacen falta.

**Una spec de flujo se puede leer como tests** (`specs/flujos/cita.md`): un recorrido con **un dato cada vez** (motivo → ciudad → huecos → elección → confirmación → reserva) y conversaciones de ejemplo que acaban siendo tests.

> **Si una regla no se puede comprobar con un test o un escenario, está mal escrita.**

### 2.6 Seis fases, del encargo al agente

| Fase | Qué se hace |
|---|---|
| 1 · Preguntas al encargo | Modo Ask: huecos y contradicciones |
| 2 · Respuestas y specs | Decides tú y el asistente escribe `specs/` |
| 3 · Revisión y stack | Qué falta y qué instalar, con su porqué |
| 4 · `AGENTS.md` y plan | Convención de agents.md y `PLAN.md` |
| 5 · Construir | Tarea a tarea, con los tests primero |
| 6 · Evaluar y canales | Escenarios, Telegram y voz |

### 2.7 El ejercicio de clase 1 · Agente desde cero

La guía recorre las seis fases con prompts listos para pegar en el chat de VS Code. Lo importante de cada paso, sin los prompts:

| Paso | Qué haces | La clave |
|---|---|---|
| 1 · Descargar | `git clone -b starter-kit …` en una carpeta nueva | Solo hay `README.md`, `encargo.md` y `.gitignore` |
| 2 · Leer el encargo | Fíjate en «Qué queremos», «Lo que nos preocupa» y los anexos | Lo que preocupa son reglas **aunque no lleven cifras**, y los anexos tienen algún descuido, como un documento real |
| 3 · Preguntar al encargo | Modo **Ask**: huecos, contradicciones y decisiones que habría que inventar, **citando la frase** | El primer prompt **no escribe nada: pregunta**. Al probarlo salieron ocho huecos, tres contradicciones (envío gratis desde 100 € en la política y desde 120 € en las preguntas frecuentes) y siete decisiones |
| 4 · Decidir los huecos | Modo **Agent**: `respuestas.md` con una columna «Decide» (Ondo o propuesta) | **No le pidas que «decida lo que falte»**: lo marcado «propuesta» es suyo; léelo y cambia lo que no compartas |
| 5 · Proponer la estructura | Modo Ask: un fichero por dominio y de dónde sale | Cada fichero, un solo trabajo |
| 6 · Escribir las specs | Modo Agent, con reglas estrictas de forma | Cada flujo con «Recorrido», «Reglas» y «Conversaciones de ejemplo»; sin nombres de código ni números de paso; lo que no esté decidido, **pregunta abierta**, no inventado. Sin esas reglas, cada flujo salió en un párrafo imposible de convertir en tests |
| 7 · Revisar las specs | Modo Ask, «como lo haría quien va a programar»: qué falta, qué se contradice, qué no se puede probar | Salió que conocer un email **no demuestra ser el titular**, que no se sabía qué hacer si falla el aviso urgente y qué pasa **justo el día 30** |
| 8 · Elegir el stack | Para cada librería, la regla de las specs que la justifica y una alternativa descartada | **Pocas librerías: que cada una se gane su sitio**. `requirements.txt` con versiones exactas (`==`) |
| 9 · `AGENTS.md` | Convención de agents.md, encabezados en inglés | **Sin cifras**: remite a `specs/`. Si falta algo o dos specs se contradicen, el asistente **para y pregunta** |
| 10 · El plan | `PLAN.md` en orden: primero lo que no depende del modelo, después el primer turno con una consola, los flujos, la evaluación y al final Telegram y la voz | **Quien empieza por la voz depura dos cosas a la vez**. Salió con quince tareas, la consola en la quinta |
| 11 · Construir | Por tarea: commit antes, conversación nueva en modo Agent, tests en verde y revisión en modo Ask | Las cinco primeras tareas salieron a la primera (de 13 a 79 tests en verde) |

Dos avisos de la guía que valen para cualquier proyecto:

- Si la consola **responde siempre lo mismo y no gasta tokens**, está usando el **modelo falso** de los tests. Hay que pedirle que conecte el real con la clave del `.env` y que los tests sigan con el falso.
- En casa se termina el plan y se compara con la solución de referencia (rama `starter-kit-solucion`). **Tu versión no tiene que coincidir**: lo que importa es que cada diferencia venga de una decisión que puedes explicar.

---

## 3. LangChain, LangGraph y Pydantic: cuál y cuándo

### 3.1 La pregunta

> «¿Cómo sé cuándo elegir LangGraph, LangChain o Pydantic para un agente conversacional?»

**Respuesta:** cada una cubre una capa, y un agente conversacional puede usar las tres. **Lo que se elige es quién decide el siguiente paso.** Pydantic es «la que siempre está»: valida los datos que entran y salen del modelo, y las otras dos se apoyan en ella.

### 3.2 Qué es cada una

| | LangChain | LangGraph | Pydantic |
|---|---|---|---|
| **Qué es** | Piezas para hablar con modelos de cualquier proveedor (mensajes, herramientas, RAG, salida estructurada) y un agente hecho | Motor de grafos con estado: el flujo como nodos y rutas **en código** | Librería de validación de datos con tipos |
| **Pieza central** | `create_agent` y middleware | `StateGraph`: estado, nodos y aristas | `BaseModel`: una clase con tipos y su esquema |
| **Quién decide el paso** | **El modelo**, en un bucle: en cada paso decide qué herramienta llamar | **El código**, en la ruta | No decide: valida lo que devuelve el modelo |
| **Entre turnos** | El checkpointer de LangGraph | Checkpointer por conversación | No guarda nada |

LangGraph es la capa de más bajo nivel sobre la que corre LangChain, y además permite **pausas** para que intervenga una persona, streaming y **retomar** una conversación donde se dejó.

Pydantic sirve, sobre todo, para la **salida estructurada**: el esquema le dice al modelo qué campos devolver (`email: str | None`, `confirma: bool`) y la validación garantiza que el código recibe **exactamente eso**, en vez de texto libre que habría que interpretar. Si algo no cuadra, dice qué campo falla y por qué.

### 3.3 Cuándo encaja cada una

| Situación | LangChain (`create_agent`) | LangGraph |
|---|---|---|
| Responder dudas con una base de conocimiento | **Encaja** | Sobra |
| Acciones con efecto que piden un sí claro | Se queda corto | **Encaja** |
| Reglas de dinero, seguridad o privacidad | Se queda corto | **Encaja** |
| Pausar y retomar la conversación | Con checkpointer y middleware | **Encaja** |
| Prototipo de una tarde | **Encaja** | Sobra |

«Se queda corto» = hace falta código alrededor. «Sobra» = más trabajo del necesario.

Y Pydantic **siempre** que el código lea lo que devuelve el modelo, una herramienta reciba argumentos o los datos crucen una frontera (API, MCP, ficheros). Bien usada: valores cerrados con `Literal`, una descripción en cada campo y **nada de texto libre para decidir**.

### 3.4 Cinco preguntas antes de elegir

1. ¿Hay **acciones con efecto**? (reservar, devolver, pagar: piden un sí claro)
2. ¿Hay **reglas que no pueden fallar**? (importes, plazos, seguridad, privacidad)
3. ¿Se espera **un dato concreto**? (email, ciudad, hueco: hace falta estado)
4. ¿Hay que **pausar y volver**? (una persona, otro día, un reinicio)
5. ¿Qué **usa ya el equipo**? (observabilidad, despliegue, mantenimiento)

> Un **sí** en cualquiera de las dos primeras → **el flujo va en código (LangGraph)**. Si dudáis, empezad con un agente y pasad a un grafo cuando aparezca la primera regla que no puede fallar.

### 3.5 Los dos casos de clase

| Caso | Decisión | Por qué |
|---|---|---|
| **RR. HH. de Corporación Tarsis**: dudas sobre vacaciones, teletrabajo y nóminas; solo consulta; algunos empleados pegan su DNI o IBAN | **LangChain**, con dos middleware: uno para datos personales (`PIIMiddleware`) y otro que resume el historial | Solo consulta y equivocarse sale barato. **Si mañana pudiera pedir vacaciones, pasaría a LangGraph** |
| **Reservas de Brasa Norte**: reservar, cambiar o cancelar mesa por WhatsApp; las mesas de más de ocho las aprueba el encargado | **LangGraph**, con una pausa: si hay más de 8 comensales, el grafo se detiene hasta que el encargado aprueba | Datos en orden, una reserva que no puede quedar a medias y una regla de grupos que **no debe depender del prompt** |

Lo que se repite: LangChain cuando **solo se consulta** y el error sale barato; LangGraph cuando hay **acción con efecto**, datos en orden y reglas que deciden la ruta.

Casos reales publicados: Snyk y Morningstar usan el agente de LangChain; Klarna, Lyft y LinkedIn usan LangGraph; y AppFolio **empezó con LangChain y pasó a LangGraph al crecer**.

### 3.6 Y en Ondo

Cada pieza trabaja en su capa:

```
Pipecat        →  LangChain         →  Pydantic                →  LangGraph       →  MCP
oye y habla       llama al modelo      valida lo que entiende     decide el paso     hace la acción
```

Un turno de Ondo es **código entre dos llamadas al modelo**: interpretar (modelo y Pydantic) → ruta (código) → nodo (flujo o escalar) → herramientas (MCP) → redactar (modelo). Lo que no se negocia (confirmar antes de reservar, comprobar el titular, escalar la seguridad, aplicar plazo e importe) va **en código y con tests**.

> Ondo dice **sí a las cuatro primeras preguntas**: por eso es un grafo.

Dos formas de montar el mismo grafo:

| | LangGraph con el SDK del proveedor | LangGraph con LangChain |
|---|---|---|
| **A favor** | Menos dependencias; la API de OpenAI tal cual, con lo nuevo desde el primer día; errores más cortos | Cambiar de proveedor es cambiar una clase; los mismos mensajes en el estado, el modelo y los tests; RAG y MCP con piezas hechas |
| **En contra** | Cambiar de proveedor es reescribir `llm.py`; hay que traducir los mensajes en cada llamada | Una capa más; lo nuevo llega cuando lo añade LangChain; cambia rápido |
| **Cuándo** | Un solo proveedor y un equipo pequeño | Varios modelos o cambiar de proveedor |

Y al hacer el agente desde cero, las specs **piden las tres sin nombrarlas**: «el turno lo organiza el código, con un estado explícito» (LangGraph), «proveedor de modelo intercambiable» (LangChain) y «un objeto con estos campos y estos tipos, validado contra su esquema» (Pydantic).

---

## 4. Arquitecturas de voz: cascada o voz a voz

### 4.1 Dos formas de dar voz a un agente

- **Cascada**: audio → **reconocimiento de voz (STT)** → texto → **el grafo del agente** → texto → **síntesis de voz (TTS)** → audio.
- **Voz a voz**: audio → **un solo modelo** que oye, piensa y habla → audio (Realtime de OpenAI, Gemini Live).

| Cascada | Voz a voz |
|---|---|
| **El grafo controla** la conversación | Más natural y rápido; **entiende el tono** |
| **Texto en medio**: se registra y se evalúa | **El modelo decide** y llama a las herramientas |
| Cada pieza se cambia por separado | Los flujos pasan a ser **instrucciones** |
| Más latencia | Menos control y menos texto que auditar |

### 4.2 Cuándo cada una

**Cascada, donde cada error se paga.** Una aseguradora que abre un parte de accidente (matrícula, póliza, lugar y hora tienen que quedar bien y el parte tiene efectos legales) o un centro de salud que da citas (se puede poner un reconocimiento con **vocabulario médico** sin tocar el resto, y los datos de salud pueden quedarse en servidores propios). A cambio, la respuesta tarda unos cientos de milisegundos más.

**Voz a voz, donde manda la naturalidad.** Un tutor de idiomas (lo que se evalúa es **cómo habla** el alumno; en cascada, el STT lo convierte en texto y esa información se pierde) o la recepción de un hotel (muchas preguntas y pocas acciones con efecto). Las acciones con efecto se validan **fuera del modelo**.

> **Cuanto más cuesta un error, más control hace falta.** En la actividad de clase: atención al cliente de Ondo y bloquear una tarjeta robada en un banco → **cascada**; tomar pedidos en una pizzería → **voz a voz** (un error se corrige en el mismo pedido).

### 4.3 Las reglas críticas se quedan en el servidor

Seguridad, devoluciones de más de 1.500 € y pedidos ajenos van **en las herramientas o en el código**:

- **En cascada**, siguen donde estaban: en el grafo y en el servidor MCP.
- **De voz a voz**, pasan a **las herramientas**, que validan en el servidor lo que pida el modelo.

### 4.4 La espera que cuenta acaba en la primera palabra

Entre personas, el hueco medio entre un turno y el siguiente es de **0,2 segundos**. En una cascada se suman tres tramos:

1. **Fin de turno y STT**: decidir que ha terminado de hablar y transcribirlo.
2. **Grafo y herramientas**: en Ondo, **de 2 a 3 segundos** (dos llamadas al modelo y el servidor MCP).
3. **TTS**: generar el primer trozo de audio y mandarlo.

Cada tramo se recorta a su manera: un **detector de fin de turno** que usa audio y contexto, no solo silencio; un **modelo más pequeño** para interpretar; **streaming** del TTS (empieza a hablar con la primera frase); y una **frase de espera** («Un momento, lo miro») para los procesos largos.

> **Medir antes de optimizar**: cuánto tarda cada turno de principio a fin antes de ponerse a recortar cada paso.

### 4.5 Qué se mide en producción y con qué se compara

Se mide **la primera palabra, no la media** (percentil 95), y además llamadas activas, errores por proveedor, coste por llamada, escalados por motivo y la calidad (la evaluación del día 2).

Referencias publicadas para saber si un agente de voz está listo:

| Cifra | Referencia |
|---|---|
| Latencia voz a voz | Mediana ≤ 0,8 s; se nota a partir de 1,5 s |
| Éxito de la tarea | ≥ 90 %, mirado en el sistema (dato de proveedor) |
| Resuelto a la primera (FCR) | ≥ 70 %; excelente desde el 80 % |
| Satisfacción (CSAT) | 85 % muy satisfechos, como una persona |
| Contención | Hasta 70 % en tareas acotadas (dato de proveedor) |
| Errores de transcripción (WER) | Una persona al teléfono: del 6 al 11 % |

### 4.6 Comprar o construir

| Comprar una plataforma | Construir con piezas |
|---|---|
| Agente de voz sencillo, validación rápida | Reglas de decisión críticas, o datos que no pueden salir de vuestro servidor |
| Vapi, Retell, ElevenLabs Agents, Dialogflow CX, Amazon Connect | Pipecat o LiveKit con un grafo propio |
| Rápido; pago por minuto; menos control | El volumen de llamadas encarece el precio por minuto; más ingeniería que operar |

> **Comprad lo que no os diferencia y construid lo que sí.**

---

## 5. Audio: reconocer y sintetizar (STT y TTS)

### 5.1 Dos conceptos

- **STT** (*Speech-To-Text*): transcribe a texto lo que se dice en un audio. **Solo el texto**: sin intención ni emociones.
- **TTS** (*Text-To-Speech*): convierte un texto en voz; aquí, la respuesta del modelo.

### 5.2 El audio entra en trozos de 20 milisegundos

- **Muestreo**: cuántas muestras por segundo. La voz de OpenAI va a 24.000; **el teléfono, a 8.000**.
- **Trozos de 20 ms**: cada trozo es un **frame**, unos **50 por segundo**.
- **Compresión**: el navegador lo manda comprimido (Opus, por WebRTC) y Pipecat lo pasa a PCM, sin comprimir.

> El teléfono es otro transporte, con audio a 8 kHz: **el reconocimiento oye peor**.

### 5.3 El detector de voz (Silero VAD)

Un modelo pequeño puntúa cada ventana de audio: **¿es voz humana?** Hay voz si la confianza pasa de **0,7** durante 0,2 s, y silencio tras 0,2 s sin voz. **No es volumen**: un golpe fuerte puntúa bajo y una voz baja puntúa alto.

> El detector dice **si hay voz**. **Si el turno ha terminado** lo decide otra pieza.

### 5.4 Fallos de voz que en el chat no se notan

| Fallo | Ejemplo |
|---|---|
| **Cifras para leer** | «22 de noviembre de 2026» y «GLS871054694» de un tirón |
| **Datos que nadie recuerda** | El número de seguimiento entero, sin pedirlo |
| **Botones que no se ven** | «Elige uno de estos huecos», sin decir cuáles |
| **Silencio** | De dos a tres segundos sin nada en cada turno |

Los cuatro se arreglan **con diseño**, con el mismo modelo.

### 5.5 El prompt de voz cambia cómo se redacta, no qué se decide

La misma pregunta de Lucía («¿cómo va mi pedido?»), con el mismo grafo y los mismos datos:

| Prompt de voz | Prompt del chat |
|---|---|
| «Tu pedido OND-10231 está enviado y llegará **el domingo veintidós de noviembre**. Lo transporta GLS. **¿Quieres que te diga el número de seguimiento?**» | «Tu pedido OND-10231 está enviado y se espera que llegue alrededor del **22 de noviembre de 2026**. Puedes seguirlo con el número **GLS871054694**.» |

En `agente/llm.py` el canal elige el prompt (`PERSONA_ONDO` para leer, `PERSONA_ONDO_VOZ` para oír). El de voz cambia tres cosas:

1. **Forma**: frases cortas, sin formato, una sola pregunta al final.
2. **Cifras**: números, fechas e importes **como se dicen**; los códigos, letra a letra.
3. **Datos**: los largos, solo si los pide; los críticos, repetidos para confirmar.

Porque **el TTS dice exactamente lo que le escribes**:

| Para el oído | Para la pantalla |
|---|---|
| «el domingo veintidós» | «22/11/2026» |
| «O, N, D, uno, cero, dos…» | «OND-10231» |
| «mil trescientos setenta y nueve euros» | «1.379 €» |

Para la voz se presentó **ElevenLabs**, una empresa especializada en síntesis de voz, como alternativa al TTS de OpenAI.

---

## 6. Práctica: la cascada desde cero (ejercicio de clase 2, parte 1)

### 6.1 Qué se construye

Una **cascada mínima de siete piezas**, sin el grafo de Ondo, para verla por dentro:

| Pieza | Qué hace | En Pipecat |
|---|---|---|
| Transporte | Lleva el audio entre el navegador y tu ordenador, en local | `SmallWebRTCTransport` (`input()` y `output()`) |
| Reconocimiento (STT) | Convierte lo que dices en texto | `OpenAISTTService` |
| Turno del cliente | Con el detector de voz, decide cuándo has terminado y pasa **la conversación entera** al modelo | El agregador del cliente de `LLMContextAggregatorPair` |
| Modelo | Decide qué contestar | `OpenAILLMService` (en la parte 2, `AgenteOndoVoz` con el grafo) |
| Síntesis (TTS) | Convierte la respuesta en voz | `OpenAITTSService` o `ElevenLabsTTSService` |
| Turno del agente | Guarda lo que el agente **llegó a decir** | El agregador del agente |

Una cascada es una **fila de piezas** por la que pasan **frames**: trozos de audio, texto y avisos («el cliente ha empezado a hablar»). Cada pieza recibe un frame, hace su trabajo y empuja el resultado a la siguiente.

Se trabaja con el kit del día 3 (`git clone -b dia3 …` en una carpeta nueva), con **auriculares** (sin ellos, el agente se oye a sí mismo y se interrumpe).

### 6.2 Paso 3 · De la spec a la tubería

**No se empieza por el código, sino por la spec**, como en el agente desde cero. Primero el chat escribe `practica/specs/cascada_minima.md` (objetivo, piezas en orden, el prompt de sistema completo, qué queda fuera y criterios de aceptación). La lees, la cambias si algo no te convence, y **después**, en otra conversación, el chat construye `practica/cascada_minima.py` a partir de ella.

Funciona si al conectar en `http://localhost:7860/client` **te saluda y te contesta**. Si sale un error de import o de un argumento que no existe, **el chat se ha inventado un nombre** de Pipecat: se le pasa el error para que busque el nombre correcto en `.venv`.

### 6.3 Paso 4 · Un turno, frame a frame

Con `--traza` se ve la historia de un turno:

```
12.766 s  VADUserStoppedSpeakingFrame  el detector deja de oíros
13.362 s  TranscriptionFrame           «¿Qué bicicletas vendéis para ciudad?»
13.364 s  LLMContextFrame              la conversación entera va al modelo
13.962 s  LLMTextFrame                 primer trozo de la respuesta: «Vend»
14.079 s  TTSStartedFrame              la síntesis empieza antes de que el modelo acabe
14.885 s  BotStartedSpeakingFrame      el agente empieza a sonar
```

Tres cosas que hay que saber encontrar:

- **El orden**: el detector deja de oírte, llega la transcripción y entonces se manda la conversación entera al modelo.
- **El modelo contesta en trozos**, y la síntesis **empieza antes de que termine**: espera solo a la primera frase.
- Si hablas encima o haces una pausa larga, aparece un **`InterruptionFrame`**: el agente deja lo que estaba diciendo.

¿Por qué **dos agregadores**? El del cliente añade lo que has dicho y lanza la respuesta; el del agente añade **lo que el agente dijo de verdad**. Si le interrumpes, solo queda **lo que llegó a sonar**, y el modelo lo sabe en el turno siguiente.

### 6.4 Paso 5 · En qué se va el tiempo

Con `--tiempos`, una respuesta real de clase:

| Tramo | Tiempo |
|---|---|
| Silencio que espera el detector de voz | 200 ms |
| Transcripción (STT) | 597 ms |
| Pensar la respuesta (LLM) | 595 ms |
| Juntar una frase entera para el TTS | 113 ms |
| Síntesis de voz (TTS) | 809 ms |
| **Total, hasta que suena el agente** | **2.320 ms** |

> **De 2,3 segundos, el modelo solo pone 0,6.** Entre dos personas, el hueco ronda los 0,2 segundos.

### 6.5 Paso 6 (opcional) · Cambiar la voz es cambiar una pieza

Se cambia el TTS por ElevenLabs (modelo `eleven_flash_v2_5`, pensado para tardar poco en empezar a hablar), primero en la spec y después en el código, y se repiten las mismas preguntas con `--tiempos`.

> **La tubería no se entera**: `git diff` solo cambia la spec, el TTS y su import.

---

## 7. Dentro de Pipecat: frames, turnos e interrupciones

### 7.1 Todo lo que pasa por la tubería es un frame

| Familia | Qué lleva | Ejemplos |
|---|---|---|
| **Datos** | Audio y texto | `TranscriptionFrame`, `LLMTextFrame` |
| **Control** | Inicio y fin | `LLMFullResponseStartFrame`, `TTSStartedFrame` |
| **Sistema** | Urgentes | `UserStartedSpeakingFrame`, `InterruptionFrame` |

> Los de sistema van por **una cola con prioridad**: una interrupción no espera al audio pendiente.

### 7.2 Quién habla y cuándo lo deciden tres piezas

1. **Detector de voz** (Silero): distingue voz de silencio.
2. **Fin de turno**: usa audio y contexto. «Mi email es…» **no ha terminado**.
3. **Interrupción**: si el cliente habla encima, el TTS se corta y escucha.

> **Esperar poco corta al cliente. Esperar mucho deja silencios.**

### 7.3 Fin de turno: por silencio o por significado

| Por silencio | Por significado |
|---|---|
| Cierra el turno tras unos segundos sin voz nueva | Un modelo pequeño que corre en tu ordenador (**smart turn**) escucha el final de la frase y decide si **suena a terminada** |
| Una pausa a media frase **corta el turno** | La pausa tras «quiero cambiar la cita del…» no cierra el turno |

En el kit se elige con `FIN_DE_TURNO` en `canales/voz.py` (`"significado"` por defecto).

**Un caso real**: «Quiero cita en Madrid.» [pausa] «Mi email es…». El agente empieza a contestar tras la pausa, la segunda frase le interrumpe, y la respuesta a la primera frase se pierde: **solo oye el email**. La solución es **juntar todo lo que dijo el cliente desde la última respuesta que oyó**, aunque haya habido interrupciones.

### 7.4 Al interrumpir, se calla y guarda solo lo que dijo

El agregador del cliente emite un `InterruptionFrame` y **se vacían las colas**; el del agente añade a la conversación **lo que llegó a sonar**. En el turno siguiente, el modelo sabe hasta dónde le escuchaste.

### 7.5 Las esperas

En un agente de voz, **dos segundos de silencio ya parecen un fallo**. Dos remedios:

- **Frase de espera**: «Un momento, lo miro» si el grafo tarda más de dos segundos (ya está en el kit).
- **Streaming**: el TTS empieza con la primera frase, sin esperar al resto.

> El cliente tiene que saber que se le ha oído.

En una medida de clase con el agente de Ondo, los mayores cuellos de botella fueron el **TTS (1.187 ms)**, el **LLM (606 ms)** y el **STT (502 ms)**. Las mejoras, de más a menos visibles:

1. **Un TTS más rápido**: es el tramo más caro.
2. **Respuestas más cortas**: menos texto es menos modelo y menos TTS.
3. **Un modelo más ligero** o menos contexto.
4. **Empezar a sintetizar antes**, sin esperar tanto a juntar una frase (ahí había 256 ms).
5. **Un detector de voz más agresivo**, con el riesgo de **cortar antes de tiempo**.

### 7.6 Las opciones, en voz, se dicen

Lo que en el chat era un botón, en voz es una pregunta:

| Con reglas específicas de voz | Con las reglas genéricas |
|---|---|
| «…el sábado veintiuno a las diez, el sábado a las once o el lunes veintitrés a las diez. ¿Cuál prefieres?» | «Por favor, elige uno de estos huecos para tu cita.» **Y no dice cuáles** |

> **Como mucho tres opciones**: más no caben en la memoria de quien escucha.

### 7.7 La parte 2 del ejercicio de clase 2 (en casa)

Se pone **el agente de Ondo en la misma tubería** (`python -m canales.voz --traza --tiempos`) y se ve qué cambia:

| Paso | Qué haces | Lo que se aprende |
|---|---|---|
| 7 · Comparar tuberías | Preguntar al chat qué pieza ocupa el lugar del modelo | `AgenteOndoVoz` recibe la conversación, saca lo que has dicho y llama al grafo. El grafo devuelve **la respuesta entera de una vez** (un solo trozo de texto), así que «pensar la respuesta» tarda bastante más; si pasan dos segundos, dice la frase de espera |
| 8 · Fin de turno | Decir «Quiero cambiar la cita del… jueves por la tarde» con una pausa, primero por significado y después por silencio | Por significado salió **un turno**; por silencio, **tres** (con dos interrupciones), y el grafo trabajó tres veces y gastó tokens tres veces |
| 9 · Frase de espera | Diez frases al azar, sin repetir la misma dos veces seguidas, con su test | Si siempre dice lo mismo, suena a máquina |
| 10 · Decir las opciones | Una regla en `PERSONA_ONDO_VOZ`: si hay opciones, las dice él, como mucho tres, en una sola pregunta | El agente no decía los huecos porque el flujo se los pasa como **botones**, y en voz no hay botones |
| 11 · Streaming parcial (opcional, solo preguntando) | ¿Qué habría que cambiar para que hable mientras redacta? | Tocar `llm.py`, `agente.py` y `canales/voz.py`. Se gana el primer audio antes, pero **la frase de espera sigue haciendo falta**, porque interpretar y las herramientas van antes |

---

## 8. Del navegador al teléfono: Twilio

### 8.1 Qué es Twilio

Una empresa de **CPaaS** (*Communications Platform as a Service*): vende las comunicaciones **como APIs**. En vez de contratar líneas y centralitas, compras números de teléfono y, con unas pocas llamadas a su API, tu aplicación hace y recibe llamadas, envía SMS y WhatsApp, verifica usuarios con códigos o monta un centro de contacto. Cobra **por uso** (minuto, mensaje y número al mes). Competidores: Vonage, Telnyx y Sinch.

En un agente conversacional, Twilio es **lo que lo conecta con la red telefónica y con la mensajería**: el número recibe la llamada y Twilio la entrega a tu servidor.

### 8.2 Cuatro formas de llevar el agente a Twilio

| Forma | Canal | Quién oye y habla | Qué le llega a tu código |
|---|---|---|---|
| **Webhook de mensajería** | SMS y WhatsApp | Nadie: es texto | Un POST con el mensaje y el remitente |
| **ConversationRelay** | Llamadas | **Twilio** hace el STT y el TTS | **Texto** por WebSocket |
| **Media Streams + Pipecat** | Llamadas | **Tu cascada** | **Audio** por WebSocket |
| **Twilio Agent Connect** | Voz, SMS, WhatsApp, RCS y chat | Twilio, con ConversationRelay | Mensajes, a través de su SDK |

> Para un agente con grafo propio: **webhook para el chat y ConversationRelay para el teléfono**.

### 8.3 ConversationRelay: Twilio oye y habla; el grafo decide

```
Teléfono  →  Twilio (STT)  →  WebSocket (texto)  →  Agente LangGraph  →  Twilio (TTS)
```

Lo que cambia: **tu código solo ve texto**, así que el grafo, las herramientas y los tests son **los mismos que en Telegram**. Cuesta 0,07 $ por minuto, más la llamada (precios de octubre de 2026).

| ConversationRelay | Media Streams + Pipecat |
|---|---|
| Twilio hace el STT y el TTS | Audio a 8 kHz por WebSocket |
| El código solo ve texto | Cascada y código propio: detector, turno y voz |
| Menos piezas que mantener | Más control y más servidores que mantener |

### 8.4 Para practicar, el navegador

Un **número español exige papeles**: un trámite regulatorio a nombre de una empresa, una dirección en la zona del prefijo y unos 5,50 $ al mes. **La voz en el navegador no**: sin número ni trámites, con Pipecat en local. Por eso la práctica es en el navegador.

---

## 9. Producción, buenas prácticas y personas

### 9.1 Cuánto cuesta un minuto de llamada

Entre **1 y 11 céntimos de dólar** por minuto, según **quién hace la voz**:

| Arquitectura | $ por minuto | Llamada de 3 min |
|---|---:|---:|
| Navegador, cascada propia (sin teléfono) | 0,013 | 0,04 $ |
| Twilio + cascada propia (OpenAI) | 0,031 | 0,09 $ |
| Twilio + voz a voz (mini) | 0,032 | 0,10 $ |
| Twilio + cascada propia (voz de ElevenLabs) | 0,045 | 0,13 $ |
| Twilio ConversationRelay + LLM propio | 0,092 | 0,28 $ |
| Vapi o Retell, todo incluido | 0,10–0,11 | 0,30–0,33 $ |

En una cascada propia, **lo más caro es la línea, no la IA**: la línea de Twilio es el 48 % del minuto, el STT el 20 %, el TTS el 29 % y **el modelo solo el 3 %**. Y fuera del minuto: el número, el servidor y, sobre todo, **las personas** (desarrollo, mantenimiento, evaluación y los casos que pasan a una persona), que suelen ser lo que más pesa.

> **Un modelo más barato apenas mueve el total; acortar las llamadas, sí.**

Por volumen: con un piloto (200 llamadas de 3 minutos al mes) **gana la plataforma** (Vapi, unos 60 $); con una gran empresa (50.000 llamadas de 5 minutos) **gana la propia** (de 3.570 $ en el navegador a 8.025 $ con Twilio, frente a 25.000 $ en Vapi). Es el consumo, no el proyecto: el desarrollo va aparte.

### 9.2 Ocho prácticas para diseñar agentes conversacionales

Recogidas de las guías de Google, OpenAI, Anthropic, Nielsen Norman Group y Rasa:

1. **Lo más simple que funcione**: un agente con herramientas antes que varios.
2. **Herramientas claras**: nombres sin ambigüedad, como `user_id`.
3. **Saludo con lo que sabe hacer**: los temas en el chat; en voz, un saludo corto.
4. **Turnos cortos**: en voz, una o dos frases.
5. **Confirmar los datos críticos**: «¿Quieres decir X?» antes de actuar.
6. **Escalado con reglas**: tras fallos repetidos o acciones de riesgo.
7. **Evals desde el primer día**: casos de prueba contra regresiones.
8. **Conversaciones reales**: leerlas y mejorar con las más frecuentes.

> **El primer diseño es una hipótesis que corrigen las conversaciones reales.**

### 9.3 Qué cifras son aceptables

| Métrica | Aceptable | Objetivo |
|---|---:|---:|
| Latencia voz a voz (mediana, del silencio del cliente al primer audio) | ≤ 1,5 s | ≤ 0,8 s |
| Primer token del modelo | ≤ 0,6 s | ≈ 0,5 s |
| Errores de transcripción (WER) | ≤ 11 % | ≤ 6 % |
| Éxito de la conversación (comprobado en el sistema) | ≈ 90 % | > 99 % |
| Resolución a la primera (FCR) | 70 a 79 % | ≥ 80 % |
| Satisfacción (CSAT) | ≥ 77 % | ≥ 85 % |
| Contención (llamadas cerradas sin persona) | Según el alcance | Hasta 70 % |

> **La contención sola engaña**: un agente que nunca pasa a una persona «contiene» mucho y resuelve poco. Se lee junto a la resolución y la satisfacción.

---

## 10. Ejercicios complementarios

Son la última sesión del tema: no se comentan en clase y no hay que entregar nada.

### 10.1 Complementario 1 · Un agente desde cero con specs

El recorrido del starter kit, con **otro cliente** y sin escribir código: una cadena de **catorce gimnasios** en Madrid, Valencia y Sevilla que quiere un agente por WhatsApp (hoy cuatro personas contestan unos 1.900 mensajes a la semana y no llegan). La nota del cliente trae cuotas (Flexible, Anual con permanencia y penalización, Joven), bajas antes del día 20, congelaciones, reservas de clases, urgencias en el centro y dos idiomas, **y le faltan cosas a propósito**.

Hay que contestar quince preguntas guiadas (una por spec), hacer la lista de specs y escribir completas `producto.md`, `politicas.md` y `flujos/baja.md`.

Lo que enseña la corrección:

- **El modelo entiende y redacta; el código decide.** Si la baja llega antes del día 20, si toca penalización y de cuánto, que la oferta de congelar se haga **una sola vez** y cuándo pasar a una persona: todo en código. Por eso el turno lo organiza el código, con estado explícito (un grafo).
- **Casos frontera**: «Quiero darme de baja de la clase de spinning del jueves» es **cancelar una reserva**; «Quiero darme de baja» es **la baja del gimnasio**. Las separa que se mencione una clase, un día o una hora. Y una lesión que ya pasó, fuera del centro, es **congelar**; un daño en el centro, ahora, es **urgencia**.
- **El estado recuerda** si ya se ofreció congelar, para que «¿y cuánto me costaría?» se entienda como una pregunta sobre esa oferta.
- **Una regla legal se escribe con sus palabras**: la nota dice «una oferta como mucho, y si dice que no, se tramita». Si la spec dice «intentará retener al socio» sin límite, no hay test que lo compruebe.
- **Cada hueco se decide y se marca** como «decisión tras preguntar al cliente»: por ejemplo, «antes del día 20» es **hasta el 19 incluido**; los meses congelados alargan la permanencia; fuera de horario, una urgencia va al responsable del centro.
- **Una urgencia no pide el número de socio antes**: primero «si es grave, llama al 112» y el aviso urgente.
- **Una respuesta ambigua no tramita**: «Bueno, ya veré» no es un sí.

### 10.2 Complementario 2 · Diseño de agentes

Seis empresas, dos decisiones. En cada caso: la decisión con su porqué y cómo sería el agente por dentro.

| Caso | Decisión | Por qué |
|---|---|---|
| 1 · Museo arqueológico: dudas de visitantes en tres idiomas; no vende entradas | **LangChain** | Las cinco preguntas dan no; equivocarse sale barato. Error típico: LangGraph «por si acaso» |
| 2 · Cadena de farmacias: reservar medicamentos, comprobar la receta, no aconsejar | **LangGraph** | Acción con efecto y reglas que no pueden fallar. «No aconsejes medicamentos» solo en el prompt es el error típico: **va en la ruta y tiene su test** |
| 3 · Portal inmobiliario: buscar pisos y organizar visitas | **Depende de la visita** | Si se reserva en el calendario del comercial, LangGraph (acción con efecto); si solo se le pasan los datos para que llame, LangChain |
| 4 · Cita previa de un ayuntamiento, con muchas personas mayores | **Cascada** | Hay que **demostrar qué se le dijo a cada vecino**: texto escrito y guardado. Confirmar el DNI letra a letra, vocabulario del municipio en el STT y un fin de turno más paciente |
| 5 · Simulador de llamadas difíciles para comerciales | **Voz a voz** | Se entrena **la conversación misma**: el tono, las interrupciones. No hay nada que reservar ni cobrar. Error típico: cascada por costumbre, que suena a contestador |
| 6 · Cooperativa de taxis, 300 llamadas a la hora en hora punta | **Cascada, con una alternativa defendible** | Un taxi a una dirección equivocada es un viaje en vacío: la dirección tiene que quedar validada y confirmada. La alternativa: voz a voz con herramientas que validan la dirección en el servidor |

Lo que se repite en los seis:

- **Lo que decide la arquitectura es cuánto cuesta un error.**
- Las reglas que no pueden fallar van **en código o en una herramienta que valida en el servidor**; nunca solo en el prompt.
- Cuando la respuesta depende de un dato que no tienes, **se dice de qué depende y se pregunta**.

---

## Idea clave

> **Lo que no puede fallar va en código o en el servidor; el modelo entiende y redacta.**

Para construir un agente desde cero, primero se convierte la intención del cliente en **specs** que se pueden probar, decidiendo tú los huecos, y después el asistente escribe el código tarea a tarea, con tests. Para elegir las herramientas, la pregunta es **quién decide el siguiente paso**: si hay acciones con efecto o reglas que no pueden fallar, el código (LangGraph), con Pydantic validando lo que devuelve el modelo. Y para la voz pasa lo mismo: **cuanto más cuesta un error, más control** (cascada, con texto en medio para registrar y evaluar); cuanto más importa la naturalidad, voz a voz, con las reglas en las herramientas. En voz, además, **el tiempo hasta la primera palabra** y **cómo se dice** (cifras, opciones, datos largos) importan tanto como lo que se dice.

## Resumen de la sesión

- **Repaso**: una regla vive en varios sitios (política y código); cada pieza de la evaluación ve un fallo distinto, y el juez también se equivoca (por estricto).
- **Specs Driven Development**: encargo → preguntas y respuestas → specs → stack, `AGENTS.md` y plan → código tarea a tarea. `AGENTS.md` dice **cómo trabajar**; las specs, **qué construir**. Una regla que no se puede comprobar con un test está mal escrita.
- **LangChain, LangGraph y Pydantic**: LangChain cuando el modelo puede decidir el paso (consultas, prototipos); LangGraph cuando hay acciones con efecto o reglas que no pueden fallar; Pydantic siempre que el modelo devuelve datos. Ondo es un grafo.
- **Cascada o voz a voz**: control y texto para evaluar frente a naturalidad y latencia. Las reglas críticas, siempre en el servidor.
- **Latencia**: se mide la primera palabra; en la cascada de clase, de 2,3 segundos el modelo solo puso 0,6. Se recorta con fin de turno inteligente, streaming, modelos más rápidos y frase de espera.
- **STT y TTS**: el teléfono oye peor (8 kHz); el detector de voz dice si hay voz, no si el turno ha terminado; el TTS dice exactamente lo que le escribes, así que el prompt de voz escribe para el oído.
- **Pipecat**: todo son frames; los de sistema (interrupciones) tienen prioridad; el fin de turno puede ser por silencio o por significado; al interrumpir solo se guarda lo que llegó a sonar; en voz, las opciones se dicen, como mucho tres.
- **Twilio**: conecta el agente con el teléfono; con ConversationRelay tu código solo ve texto y el grafo no cambia.
- **Producción**: en una cascada propia lo caro es la línea, no la IA; la plataforma gana con poco volumen y la propia con mucho; la contención sola engaña.
