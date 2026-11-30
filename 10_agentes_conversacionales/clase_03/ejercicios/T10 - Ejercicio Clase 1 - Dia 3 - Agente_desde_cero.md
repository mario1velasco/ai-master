# Tema 10 · Día 3 · Un agente conversacional desde cero

En esta práctica construyes un agente conversacional partiendo solo de una nota del cliente. No hay specs, ni `AGENTS.md`, ni código: todo sale de la intención del negocio, con prompts al chat de VS Code.

- Descargas el starter kit, que solo trae el encargo de Ondo.
- Pides al asistente que encuentre lo que el encargo no decide, y decides tú.
- Conviertes el encargo y tus respuestas en especificaciones (specs) por dominio y las revisas.
- Eliges con el asistente qué instalar y por qué, y escribes el `AGENTS.md` con la convención de agents.md y el plan de construcción.
- Construyes las primeras tareas del plan, con los tests primero, hasta hablar con el agente en la consola.
- En casa, terminas el plan y comparas tu resultado con la solución de referencia.

Los prompts se escriben en el chat de VS Code, con tu clave de OpenAI: en modo **Ask** para preguntar y revisar, y en modo **Agent** para escribir ficheros. No hace falta ninguna cuenta nueva.

<!-- imagen: iconos del recorrido, del encargo a las preguntas, la carpeta de specs, la lista de tareas y la consola -->

**Qué vamos a construir**

El agente de atención al cliente de Ondo, la tienda ficticia de bicicletas eléctricas del tema: pedidos, citas en talleres, devoluciones, dudas y paso a una persona, por chat y por voz. La diferencia con el kit de clase está en el punto de partida. Aquí empiezas con lo que tendría un equipo el primer día: el texto en el que el cliente cuenta qué quiere.

<!-- imagen: encargo.md → respuestas.md → specs/ → requirements.txt · AGENTS.md · PLAN.md → el agente, con el modo (Ask o Agent) de cada paso -->

Cada fichero tiene un trabajo distinto:

| Fichero | Para quién | Qué dice |
|---|---|---|
| `encargo.md` | Todos | Qué quiere el cliente, con sus palabras y sus huecos |
| `respuestas.md` | Todos | Las preguntas al encargo y lo que se decidió en cada una |
| `specs/` | El asistente y el equipo | Qué hace el agente, por dominio, con reglas que se pueden probar |
| `AGENTS.md` | El asistente | Cómo trabajar en este proyecto: instalar, probar, estilo, seguridad |
| `PLAN.md` | El asistente y tú | En qué orden se construye, tarea a tarea |

## 1. Antes de empezar

Necesitas:

- Python 3.11 o superior, git, VS Code con el chat configurado y tu clave de OpenAI, como en los días anteriores.
- Una carpeta nueva. No trabajes dentro del kit de clase.

Cada prompt consume tokens de tu clave. Como referencia, al probar esta guía con Codex (un asistente de OpenAI) cada prompt gastó entre 17.000 y 55.000 tokens, en su mayoría de caché.

### Paso 1 - Descarga el starter kit

Con git, en tu carpeta de trabajo:

```bash
git clone -b starter-kit https://github.com/alamasfu10/ondo-agente.git ondo-starter-kit
cd ondo-starter-kit
```

La rama `starter-kit` está separada del resto del repositorio: no trae nada del kit de clase.

Abre la carpeta en VS Code con **File › Open Folder**.

> ✓ **Compruébalo:** en la carpeta solo hay `README.md`, `encargo.md` y `.gitignore`.

### Paso 2 - Lee el encargo (3 minutos)

Abre `encargo.md` y léelo como si te lo hubiera mandado un cliente. Fíjate en tres cosas:

1. «Qué queremos»: las cuatro gestiones que tiene que resolver el agente.
2. «Lo que nos preocupa»: son las reglas que no se pueden romper, aunque no lleven cifras.
3. Los anexos: es la información de Ondo de cara al cliente. Tiene los datos y, como cualquier documento real, algún descuido.

> ✓ **Compruébalo:** sabes contestar a dos preguntas. ¿Qué tiene que pasar si un cliente cuenta, sin prisa, que su batería huele a quemado? ¿Qué cifras faltan para saber qué devoluciones revisa una persona?

## <!-- original: segundo_lector.txt -->2. Del encargo a las specs<!-- /original -->

Un encargo siempre tiene huecos: lo que el cliente da por sabido, lo que se contradice, lo que nadie ha pensado. Si el asistente los encuentra programando, los rellena él a su manera. Por eso el primer prompt no escribe nada: pregunta.

### Paso 3 - Pregunta al encargo (modo Ask, 5 minutos)

Abre una conversación nueva del chat en modo **Ask** y pega:

```text
Lee encargo.md. No escribas ni cambies ningún fichero. Voy a
construir el agente conversacional que pide Ondo y antes necesito
saber qué no está decidido. Dame tres listas, citando la frase del
encargo en cada punto:
1. Huecos: lo que falta para poder construirlo.
2. Contradicciones entre partes del encargo.
3. Decisiones que tendrías que inventar si empezaras ya.
Para cada punto, escribe la pregunta concreta que le harías a Ondo
y la respuesta que propondrías.
```

Al probarlo, Codex encontró ocho huecos (cómo se identifica al titular, qué pasa fuera de horario, cómo se reserva en un taller…), tres contradicciones (entre ellas, el envío gratis a partir de 100 € en la política y de 120 € en las preguntas frecuentes) y siete decisiones que tendría que inventar (qué es una bicicleta cara, cuándo se rinde con un cliente que no se explica…). Tu lista será distinta.

> ✓ **Compruébalo:** cada punto cita una frase del encargo y trae una pregunta y una propuesta.

### Paso 4 - Decide los huecos (modo Agent, 5 minutos)

Las respuestas son decisiones de negocio: en un proyecto real, las da el cliente. Aquí las das tú. Si quieres ir rápido, usa estas, que son las de la solución de referencia:

```text
- Titular: El cliente se identifica con el email de la compra antes de
cualquier gestión sobre sus pedidos

- Fuente de verdad de pedidos: Usar un sistema de pedidos simulado/definido
con estados cerrados; si falta el dato, responder que no se puede confirmar y
pasar a una persona.

- Criterios de escalado: Incluir intención, datos clave, urgencia, idioma,
acciones ya hechas y extracto breve de la conversación.

- Flujo de devoluciones: Verificar plazo, tipo de producto y estado, confirmar
que se devuelve el pedido entero, y generar una solicitud de recogida.

- Incidencias de seguridad: Mensaje fijo de seguridad, sin preguntas
innecesarias, y escalado inmediato con prioridad máxima.

- Multilingue: Detectar idioma y responder en el mismo, con fallback al inglés
si no se identifica.

- Contradicciones entre politicas y Q&A: Tomar como válido el texto principal
de políticas

- Estados de pedidos: creado, preparado, enviado, en tránsito, en reparto,
entregado, incidencia

- Respuesta ante falta de datos: Decir que no hay confirmación suficiente, no
adivinar, y derivar a una persona

- Resumen de traspaso a personas: Etiquetar por urgencia: seguridad > pedido
bloqueado > devolución > consulta general

- Tono y personalidad: Cercano y claro, pero sin fingir humanidad; recordar
que es una IA solo si hace falta.

- Canal del piloto Telegram: Empezar solo con texto y botones simples;
adjuntos y voz fuera del piloto

- Qué hacer con casos dubitativos: Tratar como escalado manual cualquier
bicicleta y cualquier incidencia de daño visible al recibir.
```

1. En la misma conversación, cambia a modo **Agent** y pega este prompt, seguido de tus respuestas (una por línea, con un guion delante):

```text
Crea respuestas.md con una tabla por cada una de tus tres listas (Pregunta |
Respuesta | Decide), con todas las preguntas que me has hecho. Usa estas
respuestas mías; donde no haya respondido, deja tu propuesta y pon «propuesta»
en la columna Decide. Donde sí, pon «Ondo».
```

> ⚠ **IMPORTANTE:** no le pidas al asistente que «decida lo que falte» sin más. Las respuestas marcadas «propuesta» son suyas: léelas y cambia las que no compartas antes de seguir.

> ✓ **Compruébalo:** `respuestas.md` tiene tres tablas y cada fila dice quién la decide.

### Paso 5 - Propón la estructura de las specs (modo Ask, 3 minutos)

Conversación nueva, modo **Ask**:

```text
Lee encargo.md y respuestas.md. Propón cómo organizar las especificaciones del
agente en una carpeta specs/, con un fichero por dominio:
  - qué hace el producto y qué no
  - cómo habla
  - qué entiende de cada mensaje
  - qué recuerda entre turnos
  - cómo se decide cada turno
  - las políticas de Ondo
  - los datos simulados
  - las herramientas
  - un fichero por flujo de conversación
  - el paso a una persona
  - los canales
  - la evaluación

Para cada fichero, una línea con lo que fija y de qué parte del encargo o de
respuestas.md sale.
```

Revisa la propuesta. Si falta un dominio o sobra uno, díselo antes de seguir.

> ✓ **Compruébalo:** cada fichero propuesto tiene un solo trabajo y dice de dónde sale.

### Paso 6 - Escribe las specs (modo Agent, 10 minutos)

1. En la misma conversación, cambia a modo **Agent**:

```text
Escribe en specs/ las especificaciones que has propuesto. Tienen que ser tan
concretas que con ellas se puedan escribir los tests sin preguntar nada.

Reglas:
  - Describen el comportamiento del agente, no el código: sin nombres de
    ficheros de código, clases ni funciones.
  - Nada de números de paso, de tarea ni de orden de construcción.
  - Cada regla de negocio sale de encargo.md o de respuestas.md, con las
    mismas cifras. Las cifras se escriben en la spec de políticas y las demás
    remiten a ella.
  - Empieza por los datos simulados: casos con nombre (cliente, email, pedido
    con estado, importe y días desde la entrega, y para qué sirve) que cubran
    todo lo que preocupa a Ondo. Los ejemplos de las demás specs usan esos
    casos.
  - Cada flujo tiene tres apartados: «Recorrido», una lista numerada con un
    solo dato por momento y qué hace el agente con cada respuesta posible del
    cliente (incluidas la que no se entiende y la ambigua); «Reglas», cada
    una comprobable con un test; y «Conversaciones de ejemplo», al menos
    tres, con datos de los casos con nombre: una que acaba bien, una que
    falla y una que pasa a una persona.
  - La spec de herramientas fija, para cada una, sus entradas, lo que
    devuelve si va bien y cada error posible. Las herramientas no deciden la
    política: la decide el agente.
  - La spec de cómo se decide cada turno dice qué decide el modelo (entender
    el mensaje y redactar) y qué decide el código (todo lo demás), y el orden
    de prioridad entre seguridad, persona, no entendido y cada gestión.
  - Las acciones con efecto (reservar, devolver) se confirman con un sí
    claro, y una respuesta ambigua no cuenta.
  - Si necesitas algo que no está en encargo.md ni en respuestas.md, no lo
    inventes: añádelo al final de respuestas.md como pregunta abierta.

Al terminar, dame la lista de ficheros y las preguntas abiertas que hayas
añadido.
```

El prompt es largo porque fija la forma de las specs. Sin esas reglas, al probarlo, cada flujo salió en un solo párrafo, imposible de convertir en tests.

> ✓ **Compruébalo:** hay una spec por dominio y una por flujo; cada flujo tiene «Recorrido», «Reglas» y «Conversaciones de ejemplo»; y ninguna spec nombra ficheros de código ni números de paso.

### Paso 7 - Revisa las specs (modo Ask, 5 minutos)

1. Guarda: `git add -A` y `git commit -m "Specs"`.
2. Conversación nueva, modo **Ask**:

<!-- original: segundo_lector.txt -->
```text
Revisa specs/ como lo haría quien va a programar el agente con ellas. No
cambies nada. Dime, citando fichero y frase:
1. Qué falta para poder escribir los tests.
2. Qué se contradice entre specs, o con encargo.md y respuestas.md.
3. Qué regla no se podría comprobar con un test, y cómo la reescribirías.

Ordena los puntos de más a menos grave y quédate con los diez más importantes.
```
<!-- /original -->

3. Elige los dos o tres puntos más graves, decide tú la respuesta y pídele en modo **Agent** que la escriba en la spec que corresponda y en `respuestas.md`.

Al probarlo, la revisión encontró, entre otros, que conocer un email no demuestra ser el titular de un pedido, que no estaba definido qué hacer si falla el aviso urgente y que «30 días» no decía qué pasa justo el día 30.

> ✓ **Compruébalo:** cada cambio que has hecho en `specs/` tiene su fila en `respuestas.md`.

## 3. Del texto al proyecto

Con las specs cerradas, faltan tres piezas: qué se instala, cómo debe trabajar el asistente en este proyecto y en qué orden se construye.

### Paso 8 - Elige el stack (modo Ask y Agent, 10 minutos)

1. Conversación nueva, modo **Ask**:

```text
Lee specs/. Propón el stack en Python para construir este agente:
  - qué librería usarías para organizar el turno y guardar el estado de cada
    conversación
  - para llamar al modelo de OpenAI
  - para validar lo que devuelve el modelo
  - para exponer y llamar a las herramientas (con MCP)
  - para la base de conocimiento,
  - para Telegram
  - para la voz en el navegador
  - para los tests.

Para cada una: la regla de las specs que la justifica y una alternativa que
descartas, con el motivo. Pocas librerías: que cada una se gane su sitio.
```

2. Lee la propuesta.
3. Cuando estés de acuerdo, en la misma conversación y en modo **Agent**:

```text
De acuerdo con tu propuesta.

Escribe requirements.txt solo con las dependencias directas y versiones
exactas, crea el entorno virtual en .venv, instala y comprueba que cada
librería se importa.
Si una versión no existe o falla, cámbiala por la última que funcione y dime
cuál. Crea también .env.example con las variables que van a hacer falta, sin
valores secretos.
```

4. Copia `.env.example` como `.env` y pega tu clave detrás de `OPENAI_API_KEY=`. Elige el intérprete de `.venv` con **Python: Select Interpreter**.

> ⚠ Si el asistente no puede instalar porque no tiene red, crea tú el entorno: `python3 -m venv .venv` y `.venv/bin/python -m pip install -r requirements.txt` (en Windows, `py -m venv .venv` y `.venv\Scripts\python -m pip install -r requirements.txt`).

> ✓ **Compruébalo:** `requirements.txt` tiene pocas líneas, todas con `==`, y la instalación terminó sin errores.

### Paso 9 - Escribe el AGENTS.md (modo Agent, 5 minutos)

`AGENTS.md` es un formato abierto que leen la mayoría de asistentes de programación: un «README para agentes», en Markdown, con lo que necesita saber quien llega nuevo al proyecto. No lleva campos obligatorios, pero sí unas secciones habituales. No repite las specs: dice cómo trabajar con ellas.

1. Guarda: `git add -A` y `git commit -m "Stack"`.
2. Conversación nueva, modo **Agent**:

```text
Crea AGENTS.md en la raíz siguiendo la convención de https://agents.md/:

Un «README para agentes» en Markdown, con viñetas cortas y los comandos entre
comillas invertidas. Encabezados en inglés y contenido en español. Secciones:
  - Project overview (qué es, dónde están el encargo, las respuestas y las
    specs, y la estructura de carpetas que vas a usar)
  - Setup commands (entorno virtual, instalación, .env)
  - Build and test commands
  - Code style guidelines
  - Testing instructions
  - Security considerations
  - Las que hagan falta, como Working with specs o Commit instructions.

Reglas:
  - No copies reglas de negocio ni cifras: remite a specs/.
  - Di que specs/ manda: si falta algo o dos specs se contradicen, el
    asistente para y pregunta, citando fichero y frase.
  - Tests primero, sin red ni clave: el modelo y las herramientas se
    sustituyen por versiones falsas.
  - Lo que decide el código y lo que decide el modelo, según la spec que lo
    fija.
  - Los comandos que aún no existen, márcalos como «cuando exista».
```

> ✓ **Compruébalo:** `AGENTS.md` tiene las secciones de agents.md con encabezados en inglés, no contiene ninguna cifra de las políticas y dice qué hacer si falta algo en las specs.

### Paso 10 - Escribe el plan (modo Agent, 5 minutos)

1. Guarda: `git add -A` y `git commit -m "AGENTS.md"`.
2. Conversación nueva, modo **Agent**:

```text
Lee AGENTS.md y specs/.

Escribe PLAN.md con las tareas de construcción del agente, en orden:
  - primero lo que no depende del modelo (datos simulados, herramientas)
  - después el primer turno del agente con una consola de texto para hablar
    con él, cada flujo, la evaluación y, al final, Telegram y la voz.

Para cada tarea:
  - specs que la gobiernan
  - qué se construye
  - qué tests se escriben primero,
  - cuándo está hecha, con algo que se pueda comprobar en la consola o con
    los tests.

La tarea del primer turno conecta el modelo real de OpenAI con la clave
de .env; los tests usan uno falso.

Tareas que quepan en una conversación con el asistente. Añade al AGENTS.md los
comandos que vayan a existir. No escribas código. Los números de tarea solo
existen en PLAN.md: no los añadas a las specs.
```

El orden importa: quien empieza por la voz depura dos cosas a la vez. Al probarlo, el plan salió con quince tareas, la consola en la quinta.

> ✓ **Compruébalo:** cada tarea cita sus specs, dice qué tests van primero y cómo se comprueba que está hecha; y las specs siguen sin números de tarea.

## 4. Construir tarea a tarea

Desde aquí el método se repite: un commit antes, una conversación nueva en modo **Agent** con el mismo prompt cambiando el número, los tests en verde y una revisión en modo **Ask** al terminar.

### Paso 11 - Las primeras tareas (en clase, hasta donde llegues)

1. Guarda: `git add -A` y `git commit -m "Antes de la tarea 1"`.
2. Conversación nueva, modo **Agent**:

```text
Haz la tarea 1 de PLAN.md siguiendo AGENTS.md. Lee primero las
specs que cita. Escribe los tests, comprueba que fallan por la razón
esperada, implementa lo mínimo para que pasen y ejecuta todos los
tests. Al terminar, resume qué ficheros has cambiado, qué regla
cubre cada test y qué dudas te quedan de las specs.
```

3. Ejecuta tú los tests: `.venv/bin/python -m pytest` (en Windows, `.venv\Scripts\python -m pytest`).
4. Conversación nueva, modo **Ask**, para la revisión:

```text
Compara lo hecho en la tarea 1 de PLAN.md con las specs que cita.
Dime qué regla no se cumple o no tiene test, citando la spec. No
cambies nada.
```

5. Si la revisión encuentra algo, pídelo en modo **Agent** citando la spec y la regla. Después, `git add -A` y `git commit -m "Tarea 1"`, y sigue con la tarea 2.

Al probarlo con Codex, las cinco primeras tareas del plan (los datos simulados, tres de herramientas y el primer turno con la consola) salieron a la primera, con 13, 26, 43, 62 y 79 tests en verde y entre 30.000 y 36.000 tokens por tarea. Con la clave, la consola se presentó como el asistente de IA de Ondo y contestó en inglés a un mensaje en inglés. Las gestiones todavía respondían «no disponibles»: llegan en las tareas siguientes.

> ⚠ Si la consola responde siempre lo mismo y no gasta tokens, está usando el modelo falso de los tests. Pídele que conecte el modelo real con la clave de `.env` y que los tests sigan con el falso. Al probar esta guía pasó con un plan que no lo pedía.

> ✓ **Compruébalo:** los tests de cada tarea pasan, los de las anteriores también, y hay un commit antes y después de cada tarea.

## 5. En casa: el resto del plan y la comparación

Sigue el plan con el mismo prompt hasta la última tarea: los flujos, la evaluación, Telegram y la voz. Cuando tengas la consola, prueba los casos con nombre de tu spec de datos: el pedido en camino, el pedido ajeno, la devolución fuera de plazo, la batería que huele a quemado.

Al terminar, compara con la solución de referencia, que está en otra rama del mismo repositorio:

```bash
git fetch origin starter-kit-solucion
git diff mi-agente origin/starter-kit-solucion --stat -- respuestas.md specs/ AGENTS.md PLAN.md requirements.txt
```

Y en modo **Ask**:

<!-- original: segundo_lector.txt -->
```text
Compara mis respuestas.md, specs/, AGENTS.md y PLAN.md con los de la
rama origin/starter-kit-solucion (puedes leerlos con
git show origin/starter-kit-solucion:<fichero>). Dime qué decidí
distinto, qué regla tiene la solución que a mí me falta y qué tengo
yo que la solución no tiene. No cambies nada.
```
<!-- /original -->

Tu versión no tiene que coincidir. Lo que importa es que cada diferencia venga de una decisión que puedes explicar.

## Comprobaciones finales

- El starter kit está clonado en una carpeta propia, en tu rama `mi-agente`.
- `respuestas.md` recoge las preguntas al encargo y quién decidió cada una.
- `specs/` tiene una spec por dominio y por flujo, con recorrido, reglas y ejemplos, sin nombres de código ni números de paso.
- `requirements.txt` tiene las dependencias directas con versiones exactas y cada una tiene un porqué.
- `AGENTS.md` sigue la convención de agents.md y remite a las specs.
- `PLAN.md` ordena la construcción y cada tarea dice cómo se comprueba.
- Las primeras tareas están hechas, con los tests en verde y un commit antes de cada una.

## Si algo falla

| Síntoma | Causa habitual y solución |
|---|---|
| El asistente escribe specs o código en el paso 3 | Estabas en modo Agent: descarta con `git restore .` y `git clean -fd`, y repite en modo Ask |
| Las specs salen en párrafos sin recorrido ni ejemplos | Repite el prompt del paso 6 completo, con todas sus reglas |
| Una spec nombra ficheros de código o números de paso | Pídele que lo quite citando la regla del paso 6 |
| El asistente rellena un hueco sin preguntar | Escribe tú la decisión en `respuestas.md` y en la spec, y repite el prompt |
| `pip install` falla | Versión de Python antigua: usa 3.11 o superior y vuelve a crear `.venv`. Si es una versión de una librería, pídele que pruebe la última que funcione |
| El asistente inventa una función de una librería | Pídele que busque el nombre en `.venv/lib/python*/site-packages/` antes de usarlo |
| Los tests piden clave o red | `AGENTS.md` dice que los tests usan modelo y herramientas falsos: pídele que lo corrija citando esa regla |
| El asistente adelanta trabajo de otras tareas | Descarta con `git restore .` y repite el prompt en una conversación nueva, añadiendo «solo esta tarea» |
| La consola responde sin usar el modelo | Usa el modelo falso de los tests: pídele que conecte el modelo real con la clave de `.env` |
| La consola no encuentra la clave | El código no carga `.env`: pídele que lo cargue al arrancar, como dice `AGENTS.md` |
| `ModuleNotFoundError` al ejecutar | Ejecuta con `.venv/bin/python` (en Windows, `.venv\Scripts\python`) |

## Referencia

- Punto de partida: rama `starter-kit` del repositorio `github.com/alamasfu10/ondo-agente`.
- Solución de referencia (respuestas, specs, `AGENTS.md`, plan y stack): rama `starter-kit-solucion`.
- El agente terminado del kit de clase, que implementa esas mismas specs: rama `dia3`.
- La convención de `AGENTS.md`: agents.md.
