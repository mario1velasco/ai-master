# Tema 10 · Día 3 · El agente de voz por dentro

En esta práctica montas una cascada de voz pieza a pieza. En casa, con el ejercicio complementario 2, miras por dentro cómo conversa por voz el agente de Ondo.

- Escribes la spec de una cascada de voz mínima con Pipecat y el chat de VS Code la construye a partir de ella, sin el grafo de Ondo: transporte, reconocimiento de voz, turno, modelo, síntesis de voz.
- Sigues un turno frame a frame con la traza y mides en qué se va el tiempo de cada respuesta.
- Si quieres, cambias la voz por una de ElevenLabs y comparas cuánto tarda.
- En casa (parte 2), pones el agente de Ondo en la misma tubería y ves qué cambia.
- Comparas el fin de turno por significado con el fin de turno por silencio, y miras qué pasa al interrumpir al agente.
- Haces que la frase de espera cambie cada vez y que el agente diga en voz alta las opciones que en el chat eran botones. Si te sobra tiempo, piensas qué haría falta para que hablara en streaming.

<!-- imagen: una persona con auriculares habla al portátil; una cinta transportadora lleva su voz por «Escucha», «Espera tu turno», «Agente de Ondo» y «Habla» -->

El código se lo pides en lenguaje natural al chat de VS Code, con tu clave de OpenAI: en modo Ask para entender el código y en modo Agent para cambiarlo.

No hace falta ninguna cuenta nueva: la parte de ElevenLabs es opcional.

### Qué vamos a construir

Ondo es una tienda online ficticia de bicicletas eléctricas. Su agente consulta pedidos, da cita en talleres asociados, gestiona devoluciones y pasa a una persona lo que no puede o no debe resolver.

Hasta ahora atendía por escrito; hoy atiende por voz, con una cascada hecha con Pipecat, un framework de código abierto para agentes de voz en tiempo real.

Una cascada es una fila de piezas. Por ella pasan **frames**: trozos de audio de 20 milisegundos, texto, y avisos como «el cliente ha empezado a hablar» o «el agente ha terminado de hablar». Cada pieza recibe un frame, hace su trabajo y empuja el resultado a la siguiente.

<!-- imagen: Navegador → audio → Reconocimiento de voz (STT) → texto → Turno del cliente → Agente de Ondo (grafo + herramientas MCP) → texto → Síntesis de voz (TTS) → audio → Navegador -->

| Pieza | Qué hace | En Pipecat |
|---|---|---|
| Transporte | Lleva el audio entre el navegador y tu ordenador, en local | `SmallWebRTCTransport`, con su `input()` y su `output()` |
| Reconocimiento de voz (STT) | Convierte lo que dices en texto | `OpenAISTTService` (`gpt-transcribe`) |
| Turno del cliente | Con el detector de voz, decide cuándo has terminado; añade lo que has dicho a la conversación y se la pasa al modelo | El agregador del cliente de `LLMContextAggregatorPair`, con `SileroVADAnalyzer` |
| Modelo | Decide qué contestar | En la parte 1, `OpenAILLMService`; en la parte 2, `AgenteOndoVoz` con el grafo de Ondo |
| Síntesis de voz (TTS) | Convierte la respuesta en voz | `OpenAITTSService` (`gpt-4o-mini-tts`) o `ElevenLabsTTSService` |
| Turno del agente | Guarda en la conversación lo que el agente llegó a decir | El agregador del agente de `LLMContextAggregatorPair` |

## 1. Antes de empezar

Necesitas:

- El entorno de los días anteriores: Python, git, VS Code con el chat configurado y tu clave de OpenAI.
- **Auriculares**: sin ellos, el agente se oye a sí mismo por el micrófono y se interrumpe.
- Chrome, Edge o Firefox.

El kit del día 3 trae ya resueltos los flujos de cita y devolución de la práctica del día 2, para que todos partáis del mismo punto.

### Paso 1 - Descarga el kit del día 3

Con git, en tu carpeta de trabajo:

```bash
git clone -b dia3 https://github.com/alamasfu10/ondo-agente.git ondo-agente-dia3
cd ondo-agente-dia3
```

### Paso 2 - Instala las dependencias de voz

Crea el entorno virtual e instala las dependencias. Hay dependencias nuevas para la voz (Pipecat y lo que necesita para el audio y WebRTC) y la instalación tarda unos minutos. En macOS y Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

En Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

1. Copia el `.env` de tu carpeta del día 2 a la carpeta nueva. Si no lo tienes, copia `.env.example` como `.env` y pega tu clave detrás de `OPENAI_API_KEY=`, sin espacios ni comillas.
2. Abre la carpeta nueva en VS Code con **File › Open Folder** y elige el intérprete de `.venv` con **Python: Select Interpreter**.
3. Comprueba el entorno con `python scripts/comprobar_entorno.py`.

> ✓ **Compruébalo:** el comprobador termina en «Todo listo». El aviso de ngrok no importa: no lo usas en este tema.

## <!-- original: segundo_lector.txt -->2. Parte 1 · Una cascada desde cero<!-- /original -->

En esta parte montas una cascada de voz de siete piezas, sin el grafo de Ondo, y la miras por dentro: qué frames pasan en un turno y cuánto tarda cada pieza.

### Paso 3 - De la spec a la tubería (12 minutos)

No empiezas por el código, sino por la spec. Primero describes con el chat qué tiene que hacer la cascada, en `practica/specs/cascada_minima.md`; después el chat la construye a partir de esa spec. El kit no trae `practica/cascada_minima.py`: lo crea el chat.

1. <!-- original: segundo_lector.txt -->Guarda una copia (git add -A y git commit -m "Antes de la spec") y pide la spec al chat en modo Agent:<!-- /original -->

```text
Escribe la spec practica/specs/cascada_minima.md de una cascada de
voz mínima en el navegador, con Pipecat. No
escribas código. Lo que quiero:

- Se arranca con python local. Con --traza imprime los frames de cada turno,
con su hora; con --tiempos, en qué se va el tiempo de cada respuesta.
- Siete piezas en fila: transporte.input() → STT → turno del cliente → LLM →
TTS → transporte.output() → turno del agente.
- STT de OpenAI, en español.
- Turno del cliente: VAD de Silero, decide cuándo ha terminado de hablar el
cliente, añade lo que ha dicho a la conversación y se la pasa entera al LLM.
- LLM de OpenAI, con el modelo de OPENAI_MODEL del .env y un prompt de sistema
de asistente de voz de Ondo: frases cortas, sin formato, números dichos como
se dicen, sin acceso a pedidos ni citas, y saluda en una frase al empezar.
- TTS de OpenAI, con la voz coral.
- Turno del agente: guarda en la conversación lo que el agente llegó a decir.
Los dos turnos comparten la misma conversación.
- El agente saluda en cuanto el cliente conecta y la conversación termina
cuando se desconecta.

La spec tiene:
  - Objetivo
  - Cómo se usa
  - Piezas en orden
  - Con qué recibe y qué envía cada una
  - La configuración del .env
  - El prompt de sistema completo
  - Qué queda fuera
  - Criterios de aceptación que se puedan comprobar a mano o con un test.
```

2. Lee `practica/specs/cascada_minima.md`. Comprueba que tiene las siete piezas en orden, el prompt de sistema completo y criterios de aceptación que puedas comprobar. Si algo no te convence, cámbialo en la spec antes de seguir: es lo que el chat va a construir.
3. Guarda la spec (`git add -A` y `git commit -m "Spec de la cascada"`) y abre una conversación nueva en modo Agent para construirla:

```text
Lee practica/specs/cascada_minima.md, implementa practica/cascada_minima.py,
que la cumpla, junto con tests en practica/tests/test_cascada.py. Usa la API
de Pipecat.
Al terminar, dime qué criterio de aceptación cubre cada parte del código y
cuáles solo se pueden comprobar hablando.
```

4. Revisa el cambio con `git status`. Tiene que haber un fichero nuevo, `practica/cascada_minima.py`, con tres servicios, la conversación con sus dos agregadores y un `Pipeline` con siete piezas.
5. Arráncala:

```bash
python -m practica.cascada_minima
```

6. Espera a que la terminal muestre `http://localhost:7860/client`, abre esa dirección, ponte los auriculares y pulsa **Connect**. Acepta el permiso del micrófono. El agente te saluda: pregúntale qué bicis tiene Ondo para ciudad.

> ⚠ **IMPORTANTE:** si al arrancar sale un error de import o de un argumento que no existe, el chat se ha inventado un nombre. Cópiale el error en modo Agent («Corrige este error buscando el nombre correcto en .venv»). Si el error viene de algo que la spec no decía, añádelo antes a la spec.

> ✓ **Compruébalo:** el agente te saluda, le preguntas y te contesta con voz. Para terminar, **Disconnect** en la página y **Ctrl+C** en la terminal.

### Paso 4 - Sigue un turno frame a frame (7 minutos)

Arráncala con la traza, que imprime los frames que cuentan la historia de cada turno (el audio no, porque pasa en trozos de 20 ms):

```bash
python -m practica.cascada_minima --traza
```

Conecta, espera al saludo y haz una pregunta. Cada línea dice cuándo pasa el frame (segundos desde el primero y milisegundos desde el anterior), qué pieza lo empuja a cuál, y qué es. Un turno se parece a esto (recortado):

```text
[traza] 9.085 s LLMUserAggregator#0 → OpenAILLMService#0
UserStartedSpeakingFrame: empieza el turno del cliente
[traza] 12.766 s LLMUserAggregator#0 → OpenAILLMService#0
VADUserStoppedSpeakingFrame: el detector de voz deja de oír al cliente
[traza] 13.362 s OpenAISTTService#0 → LLMUserAggregator#0
TranscriptionFrame: transcripción «¿Qué bicicletas eléctricas vendéis para
ciudad?»
[traza] 13.364 s LLMUserAggregator#0 → OpenAILLMService#0 LLMContextFrame:
la conversación entera va al cerebro
[traza] 13.365 s OpenAILLMService#0 → OpenAITTSService#0
LLMFullResponseStartFrame: empieza la respuesta
[traza] 13.962 s OpenAILLMService#0 → OpenAITTSService#0 LLMTextFrame:
primer trozo de texto de la respuesta «Vend»
[traza] 14.079 s OpenAITTSService#0 → SmallWebRTCOutputTransport#0
TTSStartedFrame: la síntesis empieza
[traza] 14.230 s OpenAILLMService#0 → OpenAITTSService#0
LLMFullResponseEndFrame: termina la respuesta (29 trozos de texto)
[traza] 14.884 s OpenAITTSService#0 → SmallWebRTCOutputTransport#0
TTSAudioRawFrame: primer audio de la respuesta
[traza] 14.885 s SmallWebRTCOutputTransport#0 → LLMAssistantAggregator#0
BotStartedSpeakingFrame: el agente empieza a sonar
```

Busca en tu traza tres cosas:

- El orden del turno: el detector deja de oírte, llega la transcripción y entonces el agregador del cliente manda la conversación entera (`LLMContextFrame`) al modelo.
- El modelo contesta en trozos (`LLMTextFrame`), y la síntesis empieza antes de que el modelo termine: no espera a la respuesta entera, solo a la primera frase.
- Si haces una pausa larga a media frase, o hablas mientras el agente contesta, aparece `InterruptionFrame`: el agente deja lo que estaba diciendo o pensando.

Después pregunta al chat en modo Ask:

```text
Sin cambiar ningún fichero: en practica/cascada_minima.py, ¿por qué hay dos
agregadores (cliente y agente) y qué guarda cada uno en la conversación?
Si interrumpo al agente a mitad de respuesta, ¿qué queda guardado de lo que iba
a decir?
```

Lo que tiene que salir: el del cliente añade lo que has dicho y lanza la respuesta; el del agente añade lo que el agente dijo de verdad. Si le interrumpes, solo queda lo que llegó a sonar, y el modelo lo sabe en el turno siguiente.

> ✓ **Compruébalo:** sabes señalar en tu traza el momento en que el modelo recibe tu turno y el momento en que el agente empieza a sonar.

### Paso 5 - Mide en qué se va el tiempo (8 minutos)

Arráncala ahora con los tiempos:

```bash
python -m practica.cascada_minima --tiempos
```

Cada vez que el agente empieza a sonar, la terminal desglosa cuánto ha tardado desde que dejaste de hablar. En nuestras pruebas:

```text
[tiempos] 200 ms silencio que espera el detector de voz config: VAD stop_secs
[tiempos] 597 ms transcripción (STT) OpenAISTTService#0
[tiempos] 5 ms decidir que el turno ha terminado config: user turn
strategies
[tiempos] 595 ms pensar la respuesta (LLM o grafo) OpenAILLMService#0
[tiempos] 113 ms juntar una frase entera para el TTS config:
text_aggregation_mode
[tiempos] 809 ms síntesis de voz (TTS) OpenAITTSService#0
[tiempos] 2320 ms TOTAL, desde que el cliente dejó de hablar, hasta que suena el
agente
```

1. Haz cuatro o cinco preguntas y apunta el total y los tres tramos más largos.
2. Compáralo con una conversación entre personas: el hueco medio entre el final de un turno y el principio del siguiente ronda los 0,2 segundos.
3. Piensa qué cambiarías para bajar cada tramo: otra voz, un modelo más rápido, un reconocimiento que transcribe mientras hablas.

```text
Con estos tiempos de espera, cómo se puede mejorar el tiempo de respuesta?
```

La primera línea que sale al conectar mide el saludo desde que conectaste, no desde que dejaste de hablar: no la compares con las demás.

> ✓ **Compruébalo:** sabes qué tramo pesa más en tu cascada y cuánto tarda en total una respuesta.

### Paso 6 - Opcional: cambia la voz a ElevenLabs (10 minutos)

ElevenLabs es un proveedor de voces sintéticas con plan gratuito. Su modelo `eleven_flash_v2_5` está pensado para tardar poco en empezar a hablar.

1. Crea una cuenta gratuita en elevenlabs.io. En **API Keys** crea una clave y, en **Voices**, crea una voz en español con Voice Design y copia su ID (con la cuenta gratuita, la API no deja usar las voces de la biblioteca).
2. Ponlas en el `.env`: `ELEVENLABS_API_KEY=` y `ELEVENLABS_VOICE_ID=`, sin espacios ni comillas.
3. Guarda una copia con `git add -A` y `git commit -m "Cascada con la voz de OpenAI"`, y pídeselo al chat en modo Agent:

```text
Añade una opción de tts de ElevenLabs (clave y voice id en .env), arrancar el
script con el flag --elevenlabs
```

4. Arráncala con `--tiempos`, haz las mismas preguntas que en el paso 5 y compara el tramo de síntesis de voz.

> ✓ **Compruébalo:** oyes la voz nueva y git diff solo cambia la spec, el TTS y su import. El resto de la tubería no se entera del cambio.

## <!-- original: segundo_lector.txt -->3. Parte 2 · El agente de Ondo en la tubería (en casa)<!-- /original -->

Esta parte es el ejercicio complementario 2 y se hace en casa. El agente de Ondo usa la misma cascada que acabas de montar, con dos diferencias: en lugar del modelo va el grafo de Ondo, y el turno del cliente decide mejor cuándo has terminado. En esta parte lo comparas, cambias cómo se decide el fin de turno, haces que la frase de espera no se repita y arreglas algo que solo pasa en voz.

### Paso 7 - Compara las dos tuberías (5 minutos)

Arranca el agente de Ondo con la traza y los tiempos (para tu cascada antes con **Ctrl+C**: las dos usan el puerto 7860):

```bash
python -m canales.voz --traza --tiempos
```

Conecta y pídele algo que use sus herramientas: «Hola, quiero saber cómo va mi pedido. Mi email es lucía punto martín arroba example punto com». Después pregunta al chat en modo Ask:

```text
Sin cambiar ningún fichero: compara canales/voz.py con practica
cascada_minima.py.

¿Qué pieza ocupa el lugar del LLM, qué frame recibe y qué frames devuelve? ¿Por
qué la respuesta llega en un solo trozo de texto? ¿Qué es la frase de espera y
cuándo se dice?

Nombra las clases y funciones.
```

<!-- imagen: Entrada → STT → Turno del cliente (smart turn, límite de turno) → AgenteOndoVoz (interpretar, flujo, herramientas MCP, redactar) → TTS → Salida; si tarda más de 2 s, «Un momento, lo miro»; tiempos: STT 0,6 s, grafo 1,8 a 2,7 s, TTS 0,8 s hasta el primer audio -->

Lo que tiene que salir, y puedes comprobar en tu traza:

- `AgenteOndoVoz` ocupa el lugar del LLM. Recibe el `LLMContextFrame`, saca lo que has dicho con `ultimo_mensaje_del_cliente` y llama al grafo con `agente.responder(..., canal="voz")`.
- El grafo devuelve la respuesta entera de una vez, así que sale un solo `LLMTextFrame`. Con `--tiempos` verás que «pensar la respuesta» tarda bastante más que en tu cascada: el grafo hace dos llamadas al modelo y, a veces, consulta herramientas del servidor MCP.
- Si el grafo tarda más de dos segundos, `AgenteOndoVoz` empuja un `TTSSpeakFrame` con «Un momento, lo miro» para que no oigas silencio.

> ✓ **Compruébalo:** sabes decir qué pieza cambia entre las dos tuberías y por qué el agente de Ondo tarda más en empezar a contestar.

### Paso 8 - Fin de turno e interrupciones (5 minutos)

Al principio de `canales/voz.py` hay dos ajustes que deciden cuándo has terminado de hablar:

- `SILENCIO_DETECTOR`: el silencio que espera el detector de voz (Silero) antes de marcar que has dejado de hablar. Está en 0,2 segundos.
- `FIN_DE_TURNO`: quién decide después que el turno ha terminado. Con `"significado"`, un modelo pequeño que corre en tu ordenador (smart turn) escucha el final de tu frase y decide si suena a terminada. Con `"silencio"`, el turno se cierra tras `SILENCIO_FIN_DE_TURNO` segundos sin voz nueva, digas lo que digas.

1. Con `python -m canales.voz --traza`, di con una pausa de un segundo en medio: «Quiero cambiar la cita del… jueves por la tarde, que no puedo ir». Mira en la terminal cuántas líneas `Cliente:` salen.
2. Cambia `FIN_DE_TURNO = "significado"` por `FIN_DE_TURNO = "silencio"`, vuelve a arrancar y repite la frase con la misma pausa.
3. Ahora interrumpe al agente a mitad de una respuesta larga y mira en la traza el `InterruptionFrame`.
4. Deja `FIN_DE_TURNO` como estaba con `git restore canales/voz.py`.

En nuestras pruebas, por significado salió un solo turno. Por silencio salieron tres: «Quiero cambiar la cita del.», luego eso más «Jueves por la tarde.», y por último la frase entera, con dos interrupciones entre medias. El grafo trabajó tres veces para una sola pregunta, y cada vez gastó tokens. Fíjate también en que los tres turnos se juntan: `ultimo_mensaje_del_cliente` reúne lo que has dicho desde la última respuesta que llegaste a oír.

> ✓ **Compruébalo:** has visto la diferencia entre los dos modos de fin de turno y sabes qué frame marca una interrupción.

### Paso 9 - Que la frase de espera cambie (5 minutos)

Si el grafo tarda más de dos segundos, el agente dice siempre «Un momento, lo miro». En una conversación con varias consultas se repite y suena a máquina. Vas a darle diez frases para que elija una al azar.

Guarda una copia con `git add -A` y `git commit -m "Antes de las frases de espera"`, y pídeselo al chat en modo Agent:

```text
En canales/voz.py la frase de espera es siempre la misma.
Cámbiala por una lista con estas diez frases y haz que AgenteOndoVoz elija una
al azar cada vez que la dice, sin repetir la misma dos veces seguidas:
- «Un momento, lo miro.»
- «Dame un segundo, que lo compruebo.»
- «Vale, lo estoy mirando.»
- «Espera un momento, que lo consulto.»
- «Ahora mismo te lo digo.»
- «Déjame que lo revise.»
- «Un segundito, que lo busco.»
- «Lo miro ahora mismo.»
- «Voy a comprobarlo, un momento.»
- «Un momento, que lo estoy consultando.»
Añade un test en tests/test_voz.py que compruebe que nunca sale la misma dos
veces seguidas. No toques nada más.
```

Revisa el cambio con `git diff`: solo tienen que cambiar `canales/voz.py` y `tests/test_voz.py`. Pasa los tests con `python -m pytest` y arranca `python -m canales.voz`. Pide el estado del pedido de Lucía y haz dos preguntas más que consulten datos, como «¿Y cuándo me llega?» o una cita en Madrid. En la terminal, mira las líneas `Frase de espera:`.

En nuestra prueba, en tres turnos que consultaban herramientas, el agente dijo «Espera un momento, que lo consulto», «Voy a comprobarlo, un momento» y «Un segundito, que lo busco».

> ✓ **Compruébalo:** la frase de espera cambia de un turno a otro y nunca sale la misma dos veces seguidas.

### Paso 10 - Que el agente diga las opciones (8 minutos)

Por voz no hay botones. Lo que en Telegram eran opciones debajo del mensaje, el agente tiene que decirlo.

1. Arranca `python -m canales.voz`, conecta y pide una cita: «Quiero pedir cita para una revisión de mi bici en Madrid. Mi email es lucía punto martín arroba example punto com».
2. Escucha cómo te ofrece los huecos. Lo normal es algo así: «El taller que te corresponde es Ondo Taller Madrid Centro, en la calle del Prado doce. Por favor, elige uno de estos huecos para tu cita». No dice cuáles.
3. Guarda una copia: `git add -A` y `git commit -m "Antes de la regla de las opciones"`.
4. Pídeselo al chat en modo Agent:

```text
En agente/llm.py, añade una regla a PERSONA_ONDO_VOZ: en voz no hay botones,
así que si el sistema le pasa opciones, el agente las dice él, como mucho tres,
en una sola pregunta (por ejemplo, «¿Te va mejor el jueves a las diez o el
viernes a las doce?»), y si hay más, ofrece otras después. Cambia solo ese
prompt.
```

5. Vuelve a pedir la cita, elige uno de los huecos con tus palabras («el primero», «el del sábado») y confirma.

El agente no decía los huecos porque el flujo de cita se los pasa como opciones (botones en Telegram) y el prompt de voz no le decía que, sin botones, tiene que decirlos él.

> ⚠ Cada cita que reservas ocupa su hueco. Para repetir la prueba desde cero, borra el fichero `data/estado/citas.json`.

> ✓ **Compruébalo:** el agente dice como mucho tres huecos en una pregunta y repite fecha y hora antes de reservar.

### Paso 11 - Opcional: de la frase de espera al streaming parcial

La frase de espera tapa un silencio: el grafo devuelve la respuesta entera de una vez y el TTS no puede empezar hasta tenerla. Con streaming parcial, el agente empezaría a hablar con la primera frase mientras redacta el resto, como la cascada mínima del paso 4.

No hace falta programarlo: pregúntale al chat en modo Ask qué habría que cambiar.

```text
Sin cambiar ningún fichero: ¿qué habría que cambiar en agente/llm.py,
agente/agente.py y canales/voz.py para que el agente de Ondo hable en
streaming parcial, es decir, que empiece a decir la respuesta mientras
la redacta en lugar de esperar a tenerla entera? Dime los pasos en
orden, qué se gana y qué no.
```

Lo que tiene que salir, más o menos en este orden:

1. En `agente/llm.py`, `redactar` pide al modelo una salida estructurada (texto y opciones) con `with_structured_output`, y esa respuesta solo se puede usar cuando está completa. En voz, `redactar` tendría que pedir texto plano y decir las opciones dentro del texto, como ya hace la regla del paso 10.
2. En `agente/agente.py`, `responder` usa `ainvoke` y espera al final del grafo. Habría que recorrerlo con `astream(stream_mode="messages")` y quedarse con los trozos de texto que salen del nodo `redactar`, no de `interpretar`.
3. En `canales/voz.py`, `AgenteOndoVoz` empujaría `LLMFullResponseStartFrame` al empezar, un `LLMTextFrame` por cada trozo según llega y `LLMFullResponseEndFrame` al terminar. El TTS ya junta los trozos hasta tener una frase entera y empieza a hablar con la primera.
4. Si el cliente interrumpe, hay que cancelar el recorrido del grafo, como hoy se cancela la tarea.
5. Lo que no sale del texto (las opciones, el caso pasado a una persona) se sigue leyendo del estado al terminar, con `aget_state`.

Lo que se gana: el primer audio llega en cuanto el modelo escribe la primera frase de `redactar`. Lo que no se gana: `interpretar` y las herramientas del servidor MCP siguen yendo antes, así que la frase de espera sigue haciendo falta cuando una herramienta tarda. Con `--tiempos` verías bajar el tramo «pensar la respuesta» en las respuestas largas.

> ✓ **Compruébalo:** sabes decir qué tres ficheros cambiarían y por qué la frase de espera no desaparece del todo.

## Comprobaciones finales

- Tu spec `practica/specs/cascada_minima.md` describe la cascada, y tu `practica/cascada_minima.py`, hecho a partir de ella, tiene siete piezas en el `Pipeline`, te saluda y te contesta con voz.
- Sabes leer una traza: dónde termina tu turno, cuándo recibe el modelo la conversación, cuándo empieza a sonar el agente y qué marca una interrupción.
- Sabes qué tramo pesa más en tu cascada. En casa (parte 2): también en la del agente de Ondo, y por qué el grafo tarda más que un modelo solo.
- En casa (parte 2): has visto la diferencia entre el fin de turno por significado y por silencio, y la frase de espera cambia de un turno a otro.
- En casa (parte 2): al pedir una cita, el agente dice como mucho tres huecos en una pregunta y repite fecha y hora antes de reservar.
- Tienes un commit antes de cada cambio pedido al chat.

## Si quieres ir más allá

- Escucha el prompt de voz contra el del chat: `python -m canales.voz --como-chat` usa el prompt del chat tal cual (fechas con año, el número de seguimiento entero) y no dice la frase de espera. Haz la pregunta del pedido de Lucía con los dos y apunta lo que suena mal.
- Afina `PERSONA_ONDO_VOZ` para que el agente no diga el número de seguimiento ni direcciones completas si el cliente no los pide, y las fechas sin el año. Prueba tres veces: un prompt orienta al modelo, pero no le obliga.
- Pon un podcast o un vídeo hablando cerca del micrófono. Al pasar de 70 palabras sin dejarle contestar, el agente corta y pide que se lo resuman (`MAX_PALABRAS_TURNO` en `canales/voz.py`).
- Añade al vocabulario del reconocimiento de voz (`VOCABULARIO` en `canales/voz.py`) los nombres de los talleres y prueba a decirlos.
- Cambia `SILENCIO_DETECTOR` a 0,8 segundos y mira con `--tiempos` cuánto sube el primer tramo.
- En tu cascada, añade el detector de fin de turno por significado al agregador del cliente, como en `parametros_de_turno` de `canales/voz.py`, y repite la frase con la pausa del paso 8.

## Si algo falla

| Síntoma | Causa habitual y solución |
|---|---|
| El navegador no pide permiso para el micrófono o sale «Microphone blocked» | El permiso está denegado para `localhost`: pulsa el candado de la barra de direcciones, permite el micrófono y recarga |
| El agente se interrumpe solo o repite lo que dice | Sin auriculares, el micrófono capta la voz del agente: usa auriculares |
| `Address already in use` o la página no carga | Hay otra cascada o otro `canales.voz` abierto: ciérralo con **Ctrl+C** o arranca con `--port 7861` y abre esa dirección |
| La cascada arranca, pero el agente ni saluda ni contesta | El código no cumple la spec, o el chat no ha guardado el fichero: mira `git status` y pide en modo Ask qué criterio de aceptación de la spec no se cumple |
| `ImportError`, `AttributeError` o `unexpected keyword argument` al arrancar la cascada | El chat ha usado un nombre que no existe en Pipecat 1.15: cópiale el error y pídele que busque el nombre correcto en `.venv` |
| `ModuleNotFoundError: No module named 'pipecat'` | Faltan las dependencias del día 3 o el entorno no está activado: activa `.venv` y repite `python -m pip install -r requirements.txt` |
| `does not have access to model gpt-transcribe` o `gpt-4o-mini-tts` | Tu clave no permite los modelos de audio: avisa al profesor con el mensaje completo |
| `--traza` o `--tiempos` no imprimen nada | Faltan en la línea de comandos, o aún no has hablado: los tiempos salen cuando el agente empieza a sonar |
| El agente no entiende tu email | Dictar un email es frágil: mira en la terminal qué ha entendido, deletréalo más despacio o escríbelo en el cuadro de texto de la página |
| `Ese hueco ya no está libre` o no salen huecos | Las citas de pruebas anteriores ocupan los huecos: borra `data/estado/citas.json` |
| Con `--voz elevenlabs` o tu TTS de ElevenLabs, error 401 | La clave o el ID de voz del `.env` no son correctos, o tienen espacios |
| En Windows, `Activate.ps1 no se puede cargar` | La política de PowerShell bloquea los scripts: ejecuta una vez `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` y vuelve a activar el entorno |

## Referencia

Lo que escriba el chat cambia de una vez a otra: no tiene que coincidir con esto, solo cumplir las comprobaciones. La spec de referencia está en `practica/solucion/cascada_minima.md`; compárala con la tuya cuando la tengas escrita. La tubería de la solución (`practica/solucion/cascada_minima.py`, que además trae la voz de ElevenLabs con --voz elevenlabs):

```python
stt = OpenAISTTService(
    api_key=os.getenv("OPENAI_API_KEY"),
    settings=OpenAISTTService.Settings(language=Language.ES),
)
llm = OpenAILLMService(
    api_key=os.getenv("OPENAI_API_KEY"),
    settings=OpenAILLMService.Settings(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        system_instruction=PROMPT,
    ),
)
tts = OpenAITTSService(
    api_key=os.getenv("OPENAI_API_KEY"),
    settings=OpenAITTSService.Settings(voice="coral"),
)
contexto = LLMContext()
turno_cliente, turno_agente = LLMContextAggregatorPair(
    contexto,
user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer())
)
pipeline = Pipeline([
    transporte.input(),    # audio del navegador
    stt,                   # voz → texto
    turno_cliente,         # ¿ha terminado de hablar? → conversación al LLM
    llm,                   # piensa la respuesta
    tts,                   # texto → voz
    transporte.output(),   # audio al navegador
    turno_agente,          # guarda lo que el agente ha dicho
])
```

La regla de las opciones que se probó en PERSONA_ONDO_VOZ (paso 10):

```text
- En voz no hay botones. Si el sistema te pasa opciones, dilas tú:
  como mucho tres, en una sola pregunta («¿Te va mejor el jueves a
  las diez o el viernes a las doce?»). Si hay más, ofrece otras después.
```

Con esa regla, en nuestras pruebas el agente dijo: «Por favor, elige uno de estos horarios para tu revisión: sábado veintiuno de noviembre a las diez, sábado veintiuno de noviembre a las once, o lunes veintitrés de noviembre a las diez. ¿Cuál prefieres?».
