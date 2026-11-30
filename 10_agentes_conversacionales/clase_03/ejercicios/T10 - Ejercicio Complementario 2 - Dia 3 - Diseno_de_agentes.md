# Tema 10 · Día 3 · Ejercicio complementario 2 · Diseño de agentes

Ejercicio complementario 2 del día 3. Para hacerlo después de la clase, con lo visto en «LangChain, LangGraph y Pydantic: cuál y cuándo» y en «Cascada o voz a voz, y cómo se mide». Es conceptual: no hace falta escribir código ni cambiar ningún fichero.

> ⏱ **Tiempo estimado:** entre 40 y 50 minutos.

## El encargo

Seis empresas quieren un agente conversacional y te piden que decidas cómo construirlo. En los casos 1 a 3 decides si el agente se hace con LangChain (`create_agent`) o con LangGraph. En los casos 4 a 6 el agente es de voz, y decides si va en cascada o de voz a voz. En todos los casos, después de decidir, contestas una segunda pregunta en profundidad: cómo sería el agente por dentro.

## Los criterios de clase

Para LangChain o LangGraph, las cinco preguntas antes de elegir:

| Pregunta | Si la respuesta es sí |
|---|---|
| ¿Hay acciones con efecto? | Reservar, pagar o cancelar piden un sí claro: el flujo va en código |
| ¿Hay reglas que no pueden fallar? | Importes, plazos, seguridad o privacidad: el flujo va en código |
| ¿Se espera un dato concreto? | Hace falta estado: qué se tiene y qué falta |
| ¿Hay que pausar y volver? | Una persona que aprueba, otro día o un reinicio: estado que dura |
| ¿Qué usa ya el equipo? | Observabilidad, despliegue y mantenimiento que ya conoce |

Con un sí en cualquiera de las dos primeras, el flujo va en código: LangGraph. Si todas son no, `create_agent` de LangChain basta. Si dudas, empieza con un agente y pasa a un grafo cuando aparezca la primera regla que no puede fallar.

Para cascada o voz a voz:

| Criterio | Cascada | Voz a voz |
|---|---|---|
| Quién controla la conversación | El código, con el texto en medio | El modelo de audio |
| Qué cuesta un error | Mucho: dinero, datos personales, efectos legales | Poco: se corrige en la misma conversación |
| Registrar y evaluar lo dicho | El texto queda escrito y se evalúa con la suite | Hay que transcribir aparte |
| Naturalidad y latencia | Más latencia por tramo | Menos latencia, interrupciones y tono más naturales |

## Qué tienes que conseguir

Para cada caso:

1. La decisión y su porqué, en tres o cuatro frases que usen los criterios de arriba.
2. La respuesta a la pregunta en profundidad de ese caso.

En los casos 3 y 6 hay más de una respuesta defendible. Di de qué depende la decisión y qué le preguntarías a la empresa para cerrarla.

## Parte 1 · LangChain o LangGraph

### Caso 1 · Un museo arqueológico

Un museo arqueológico de tamaño medio quiere un asistente en su web que conteste dudas de los visitantes: horarios, exposiciones temporales, accesibilidad, visitas guiadas y cómo llegar. Toda la información está en la web y en cuatro folletos en PDF. El asistente no vende entradas: cuando alguien quiere comprarlas, le da el enlace a la taquilla online. Contesta en español, inglés y francés.

**En profundidad.** Si es LangChain: qué herramientas tendría, qué middleware añadirías y qué clase de Pydantic devolvería. Si es LangGraph: qué campos tendría el estado, qué nodos y qué decide la ruta en código.

### Caso 2 · Una cadena de farmacias

Una cadena de veinte farmacias quiere que sus clientes reserven por chat un medicamento para recogerlo en la farmacia que elijan. Si el medicamento necesita receta, el agente comprueba que la receta electrónica del cliente lo incluye antes de reservar. Consulta el stock de cada farmacia y, si no hay, ofrece otras cercanas. La reserva se confirma con un sí y dura 48 horas. Si el cliente pregunta qué tomar para un síntoma, el agente no aconseja: le pasa con un farmacéutico.

**En profundidad.** La misma pregunta que en el caso 1, según lo que decidas.

### Caso 3 · Un portal inmobiliario

Una inmobiliaria tiene un portal de pisos en alquiler y quiere un asistente que ayude a encontrar vivienda: pregunta qué busca la persona (zona, precio, habitaciones), le enseña los pisos que encajan y, si alguno le interesa, organiza una visita. El equipo comercial aún no ha decidido si la visita se reservará directamente en el calendario del comercial o si el asistente solo le pasará los datos para que llame él.

**En profundidad.** Decide para los dos casos: visita reservada en el calendario y visita que se pasa al comercial. Para cada uno, la misma pregunta que en el caso 1.

## Parte 2 · Cascada o voz a voz

### Caso 4 · La cita previa de un ayuntamiento

Un ayuntamiento de 40.000 habitantes quiere atender por teléfono la cita previa para el padrón y las licencias de obra menor. El agente pide el DNI, el nombre, la dirección y el trámite, ofrece huecos y reserva la cita. Muchas de las personas que llaman son mayores. El ayuntamiento tiene que poder demostrar qué se le dijo a cada vecino.

**En profundidad.** Si es cascada: qué datos confirmarías repitiéndolos, qué se registra de cada llamada y qué añadirías al reconocimiento de voz. Si es voz a voz: qué herramientas validarían los datos en el servidor y cómo evaluarías las llamadas.

### Caso 5 · Un simulador de llamadas difíciles

Una empresa de formación comercial quiere un simulador de voz para que sus comerciales practiquen llamadas difíciles: el agente hace de cliente enfadado, de cliente que regatea o de cliente que quiere cancelar. El comercial habla con él durante unos minutos y, al terminar, recibe una valoración de cómo lo ha hecho. El agente no reserva, no cobra ni cambia ningún dato.

**En profundidad.** La misma pregunta que en el caso 4, según lo que decidas.

### Caso 6 · Una cooperativa de taxis

Una cooperativa de 400 taxis quiere un agente que atienda por teléfono las peticiones de taxi: dirección de recogida, hora (ahora o más tarde), número de pasajeros y si necesitan un vehículo adaptado. En hora punta entran 300 llamadas a la hora y la gente llama con prisa, a menudo desde la calle. Un taxi enviado a una dirección equivocada es un cliente perdido y un viaje en vacío.

**En profundidad.** La misma pregunta que en el caso 4, según lo que decidas, y además: qué harías con la latencia en hora punta.

## Entrega

- No es necesario entregar ningún documento.
- Es la última sesión del tema: la actividad no se comentará en clase.
- Se entregará una posible corrección en los materiales de los alumnos.
