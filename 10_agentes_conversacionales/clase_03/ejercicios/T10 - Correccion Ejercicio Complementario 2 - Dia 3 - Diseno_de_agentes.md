# Tema 10 · Día 3 · Corrección del ejercicio complementario 2 · Diseño de agentes

Esta es una posible corrección. Cuenta el criterio: otra decisión vale si se apoya en los criterios de clase y la parte en profundidad es coherente con ella. Los nombres de campos y nodos son orientativos.

## Parte 1 · LangChain o LangGraph

### Caso 1 · El museo: LangChain

**Por qué.** Las cinco preguntas dan no. No hay acciones con efecto (no vende entradas, solo da un enlace), no hay reglas de dinero ni de seguridad, no espera un dato concreto y no hay nada que pausar. Equivocarse sale barato: el visitante vuelve a preguntar o mira la web. Un `create_agent` con una herramienta de búsqueda sobre la web y los folletos resuelve el caso con menos código que un grafo.

**En profundidad.**

```python
tools = [buscar_en_web_y_folletos, enlace_taquilla]

class Respuesta(BaseModel):
    texto: str
    idioma: Literal["es", "en", "fr"]
    fuentes: list[str]        # página o folleto de donde sale

agente = create_agent(modelo, tools,
    middleware=[SummarizationMiddleware(...),
                ModelFallbackMiddleware(...)],
    response_format=Respuesta)
```

- `buscar_en_web_y_folletos` es el RAG: devuelve fragmentos con su página o folleto de origen.
- `SummarizationMiddleware` resume el historial cuando una conversación se alarga, y `ModelFallbackMiddleware` cambia a un modelo de reserva si el principal falla: el museo prefiere contestar siempre.
- `fuentes` en la salida deja comprobar de dónde sale cada respuesta y medir cuántas no tienen fuente.

**Error típico.** Elegir LangGraph «por si acaso». Un grafo para un asistente de dudas es más código que mantener sin una regla que lo justifique.

### Caso 2 · La cadena de farmacias: LangGraph

**Por qué.** Dos sí claros. Hay una acción con efecto (reservar un medicamento) que pide un sí, y hay reglas que no pueden fallar: no reservar un medicamento con receta si la receta no lo incluye y no dar consejo médico. Además se espera un dato concreto (el medicamento, la farmacia) y el stock decide el camino. Con un agente que elige solo, la comprobación de la receta quedaría en el prompt.

**En profundidad.**

```python
class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    cliente: dict | None          # identificado
    medicamento: dict | None      # nombre, necesita_receta
    receta_valida: bool | None
    farmacia: dict | None
    alternativas: list[dict]      # farmacias cercanas con stock
    reserva: dict | None          # id y caducidad (48 h)
    pendiente: str | None

interpretar -> ruta -> identificar -> elegir_medicamento
  -> comprobar_receta -> buscar_stock -> ofrecer_farmacias
  -> confirmar -> reservar -> redactar
interpretar -> ruta -> pasar_a_farmaceutico   # síntomas
```

Lo que decide la ruta en código:

- Si la intención es un síntoma o una pregunta de qué tomar, va a `pasar_a_farmaceutico`, diga lo que diga el modelo después.
- Si `necesita_receta` es verdadero y `receta_valida` no es verdadero, no se llega nunca a `reservar`.
- Sin stock en la farmacia elegida, va a `ofrecer_farmacias`; `reservar` solo con un sí claro.

**Error típico.** Poner «no aconsejes medicamentos» solo en el prompt. Es una regla de seguridad: va en la ruta y tiene su test.

### Caso 3 · El portal inmobiliario: depende de la visita

**Por qué.** La búsqueda de pisos es de consulta: con eso solo, LangChain basta. Lo que decide es la visita.

| Si la visita... | Decisión | Por qué |
|---|---|---|
| Se reserva en el calendario del comercial | LangGraph | Es una acción con efecto que pide un sí claro, con datos que hay que recoger en orden (nombre, teléfono, hueco) y una regla: no reservar dos visitas a la misma hora |
| Se pasa al comercial para que llame él | LangChain | No hay efecto en ningún sistema: el asistente recoge los datos y los envía. Un error se corrige en la llamada del comercial |

**En profundidad, con la visita reservada (LangGraph).**

```python
class Estado(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    criterios: dict          # zona, precio_max, habitaciones
    pisos_mostrados: list[dict]
    piso_elegido: dict | None
    contacto: dict | None    # nombre y teléfono
    huecos: list[dict]
    visita: dict | None

interpretar -> ruta -> buscar_pisos -> mostrar
  -> elegir_piso -> pedir_contacto -> ofrecer_huecos
  -> confirmar -> reservar_visita -> redactar
```

La ruta en código decide que no se reserva sin contacto completo ni sin un sí, y que si el hueco ya está ocupado al reservar se ofrecen otros.

**En profundidad, con la visita pasada al comercial (LangChain).**

```python
tools = [buscar_pisos, enviar_contacto_al_comercial]

class Respuesta(BaseModel):
    texto: str
    pisos: list[str]                  # referencias mostradas
    contacto_enviado: bool

agente = create_agent(modelo, tools,
    middleware=[PIIMiddleware(...)],  # teléfono y email en registros
    response_format=Respuesta)
```

`PIIMiddleware` trata el teléfono y el email antes de que lleguen a los registros, porque el asistente recoge datos personales aunque no reserve.

**Qué preguntar a la inmobiliaria.** ¿La visita se reserva en un calendario o la gestiona el comercial? ¿Un mismo cliente puede tener varias visitas pendientes? Con esas dos respuestas la decisión se cierra.

## Parte 2 · Cascada o voz a voz

### Caso 4 · La cita previa del ayuntamiento: cascada

**Por qué.** El ayuntamiento tiene que demostrar qué se le dijo a cada vecino, y eso pide el texto de cada turno escrito y guardado. Hay datos personales (DNI, dirección) que no pueden quedar mal y una acción con efecto (reservar la cita). Un error cuesta un desplazamiento en balde de una persona mayor. La latencia importa menos que la claridad: se compensa con una frase de espera.

**En profundidad.**

- Se confirman repitiéndolos: el DNI, letra por letra al final («Te repito: cuatro, cinco, uno… letra jota. ¿Es correcto?»), el trámite y la fecha y la hora de la cita, con el día de la semana.
- Se registra de cada llamada: la transcripción de los dos lados, la cita reservada y el identificador de la llamada, con el aviso de grabación al principio.
- Al reconocimiento de voz se le pasan las palabras que tiene que acertar: «padrón», «empadronamiento», «licencia de obra menor», los nombres de las calles del municipio y las letras del DNI dichas como se dicen.
- Para las personas mayores: frases cortas, una pregunta por turno, un detector de fin de turno que espere un poco más antes de cerrar el turno y, al segundo intento sin entender, pasar a una persona.

**Error típico.** Elegir voz a voz por la naturalidad sin decir cómo se demuestra después qué se le dijo al vecino.

### Caso 5 · El simulador de llamadas difíciles: voz a voz

**Por qué.** Lo que se entrena es la conversación misma: el tono, las interrupciones, los silencios incómodos. Un modelo de voz a voz oye el tono del comercial y responde con tono, y su latencia baja hace que la discusión suene real. No hay acciones con efecto ni datos que proteger: un error del agente solo hace la práctica menos realista.

**En profundidad.**

- Herramientas que validan en el servidor: `elegir_escenario` al empezar (el servidor da el personaje y sus instrucciones, que el modelo no puede cambiar), `terminar_sesion` cuando se acaba el tiempo y `guardar_valoracion`, que valida la valoración contra un esquema (criterios fijos, puntuación de 1 a 5, una frase de evidencia por criterio).
- Cómo se evalúa: se transcribe aparte el audio de cada sesión y un juez revisa si el personaje se mantuvo en su papel y si la valoración cita frases que el comercial dijo de verdad.
- Lo que se pierde frente a la cascada: no hay un texto intermedio que controlar turno a turno. Aquí se acepta, porque no hay nada que reservar ni cobrar.

**Error típico.** Elegir cascada por costumbre. Funcionaría, pero la latencia y la falta de tono hacen que la práctica suene a contestador.

### Caso 6 · La cooperativa de taxis: cascada, con una alternativa defendible

**Por qué.** Un taxi a una dirección equivocada es un viaje en vacío, así que la dirección tiene que quedar escrita, validada y confirmada antes de enviar el taxi: eso pide cascada. Lo que tira hacia voz a voz es la latencia: 300 llamadas a la hora de gente con prisa.

**En profundidad.**

- Se confirma repitiéndolo: la dirección de recogida ya validada («Calle Mayor, 14, esquina con Sol. ¿Es ahí?»), la hora si no es ahora y si necesita vehículo adaptado.
- Se registra: la transcripción, la dirección geocodificada y el taxi asignado.
- Al reconocimiento de voz se le pasan los nombres de calles, plazas y lugares conocidos de la ciudad.
- La latencia en hora punta: una frase de espera corta mientras se valida la dirección, streaming de la síntesis de voz, un modelo pequeño para interpretar y servidores dimensionados para la hora punta.

**La alternativa.** Voz a voz para conversar, con una herramienta `validar_direccion` en el servidor que geocodifica la dirección y la devuelve para confirmarla, y otra `pedir_taxi` que solo acepta direcciones validadas. Es defendible si la cooperativa prioriza la rapidez y acepta transcribir aparte para auditar.

**Qué preguntar a la cooperativa.** ¿Cuánto cuesta de verdad un viaje en vacío frente a una llamada que se cuelga por esperar? ¿Tienen que guardar lo que dijo cada cliente? La respuesta inclina la decisión.

## Lo que se repite en los seis casos

- Lo que decide la arquitectura es cuánto cuesta un error.
- Las reglas que no pueden fallar van en código o en una herramienta que valida en el servidor; nunca solo en el prompt.
- Cuando la respuesta depende de un dato que no tienes, se dice de qué depende y se pregunta.
