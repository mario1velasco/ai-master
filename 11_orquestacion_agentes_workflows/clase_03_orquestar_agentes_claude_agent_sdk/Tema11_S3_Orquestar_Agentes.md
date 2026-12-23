<!-- diapositiva 1 -->

# Tema 11: Orquestación de agentes y workflows

Sesión 3 · Orquestar agentes con Claude Code y el Agent SDK

---

<!-- diapositiva 2 -->

## Contenidos

- De un agente a varios
- Patrones de orquestación
- Caché de prompt
- Claude Code como orquestador
- Git: aislar y coordinar agentes
- Claude Agent SDK
- Flujo de trabajo: planes y oleadas
- Riesgos y límites

---

<!-- diapositiva 3 -->

<!-- transcripcion: img/partes/01_pag_003.md -->
# De un agente a varios
<!-- /transcripcion -->

---

<!-- diapositiva 4 -->

## Una tarea que desborda a un único agente

**Encargo:** *«Audita este repositorio heredado: seguridad, tests, rendimiento y documentación»*

**Un único agente lo hace en serie**

<!-- imagen: el agente, con flechas a las cuatro revisiones una detrás de otra -->

| Seguridad | 1.º |
| --- | --- |
| Tests | 2.º |
| Rendimiento | 3.º |
| Documentación | 4.º |

**Agente** un contexto

**Repositorio heredado**

| 200 | 4 | 1 |
| --- | --- | --- |
| ficheros | especialidades | informe único |

- Lee **todo** para opinar de **todo**
- Tarda **la suma** de las cuatro revisiones
- Mezcla cuatro especialidades en un informe

**¿Y si lo repartimos entre varios agentes?**

---

<!-- diapositiva 5 -->

## Límites de un agente único (1/2): la ventana de contexto

Todo lo que el agente **lee y ejecuta** se acumula en su contexto, que tiene un tamaño máximo

**Ventana de contexto del agente durante la auditoría**

<!-- imagen: barra de contexto que se llena de izquierda a derecha con seis tramos de color -->

Prompt · Ficheros de seguridad · Salida de los tests · Ficheros de rendimiento · Documentación · Razonamiento

*vacío* · *lleno*

| Todo se acumula | Con el contexto lleno baja la calidad | La compactación pierde detalle |
| --- | --- | --- |
| Ficheros leídos, salidas y razonamiento ocupan sitio hasta el final | Olvida instrucciones y mezcla hallazgos de varias revisiones | Resume para liberar sitio; lo resumido ya no se consulta |

**El contexto es el recurso escaso de un agente**

*Cada fichero leído para una especialidad ocupa sitio que necesitan las demás*

---

<!-- diapositiva 6 -->

## Límites de un agente único (2/2): especialización y tiempo

Tres límites más, distintos del contexto, cuando un único agente hace las cuatro revisiones

| Especialización | Tiempo | Permisos |
| --- | --- | --- |
| *Un único prompt para todo* | *Cuatro revisiones en serie* | *Un agente con todas las tools* |
| • Instrucciones largas y genéricas<br>• Auditor y redactor técnico comparten el mismo papel | • Duración total = suma de las cuatro<br>• Las revisiones son independientes, pero esperan su turno | • Necesita leer, ejecutar y escribir<br>• Recibe una terminal que solo hace falta para los tests |
| **Un especialista por tarea** | **Revisiones a la vez** | **Tools mínimas por tarea** |

**En serie** Seguridad · Tests · Rendimiento · Documentación = suma de las cuatro

**Cada límite tiene después su solución concreta**

---

<!-- diapositiva 7 -->

## ¿Qué es un sistema multiagente?

**Sistema multiagente:** varios agentes, cada uno con **su objetivo, su contexto y sus tools**, que cooperan en una tarea

<!-- imagen: el orquestador arriba, con flechas de encargo hacia los cuatro trabajadores y flechas de informe de vuelta -->

> **Orquestador**
> Reparte el trabajo, espera los resultados y redacta la respuesta final

**Orquestador** reparte y sintetiza

→ encargo · informe ⇠

> **Trabajador (subagente)**
> Recibe un **encargo**, lo resuelve con sus propias tools y termina

Seguridad · Tests · Rendimiento · Documentación

> **Informe**
> Cada trabajador devuelve **un informe**, no su historial de trabajo

*Cada trabajador tiene su propia ventana de contexto*

---

<!-- diapositiva 8 -->

## Contexto aislado: qué viaja y qué no

Entre el orquestador y cada trabajador hay una **frontera**: solo la cruzan dos textos

<!-- imagen: dos cajas separadas por una línea; la flecha «encargo (texto)» va al trabajador y la flecha «mensaje final» vuelve al orquestador -->

| Contexto del orquestador | | Contexto del trabajador |
| --- | --- | --- |
| • Conversación con el usuario<br>• Ficheros que ya ha leído<br>• Informes de otros trabajadores | encargo (texto)<br>mensaje final | • Su system prompt<br>• El texto del encargo<br>• Lo que él lea y ejecute |

| Viaja | No viaja |
| --- | --- |
| • De ida: **solo el texto del encargo** (más las instrucciones del proyecto)<br>• De vuelta: **solo el mensaje final** del trabajador | • El historial del orquestador y los ficheros que leyó<br>• Las salidas intermedias del trabajador |

**Consecuencia:** el encargo debe ser **autosuficiente**: objetivo, **ficheros que puede leer y tocar**, criterio y formato

---

<!-- diapositiva 9 -->

## ¿Qué es orquestar agentes?

**Orquestar agentes:** decidir quién hace cada parte, en qué orden, cómo se comprueba y qué ocurre si algo falla

| Repartir | Ordenar | Verificar | Recuperar |
| --- | --- | --- | --- |
| quién y con qué encargo | en paralelo o en espera | antes de seguir | fallos y presupuesto |
| **Qué agente hace cada parte**<br>Tools, modelo y texto del encargo | **Qué va a la vez y qué espera**<br>Lo independiente, en paralelo | **Comprobar cada resultado**<br>Tests, esquema o revisión | **Qué pasa si uno falla**<br>Reintentar y fijar un tope de gasto |

> **Igual que con servicios**
> Se reparte, se ordena y se vigila desde un punto central

> **La diferencia**
> Cada paso es un agente: su salida **no es determinista** y hay que comprobarla

**Orquestar = repartir, ordenar, verificar y recuperar**

---

<!-- diapositiva 10 -->

<!-- transcripcion: img/partes/02_pag_010.md -->
# Patrones de orquestación
<!-- /transcripcion -->

---

<!-- diapositiva 11 -->

## Dos formas de orquestar: por código o por LLM

La diferencia está en **quién decide los pasos**: el programador o el modelo

| Por código (workflow) | Por LLM (agente orquestador) |
| --- | --- |
| Paso 1 LLM · Comprobar · Paso 2 LLM | Agente · subtarea A · subtarea B · ¿subtarea C? |
| *El camino está escrito antes de ejecutar* | *Las flechas se deciden durante la ejecución* |
| • El camino está **escrito en código**<br>• El LLM trabaja **dentro de cada paso**<br>• Mismo recorrido en cada ejecución | • El modelo **decide los pasos**<br>• Decide también **a quién delega**<br>• El recorrido cambia según el caso |
| **Ejemplo:** factura → extraer → validar → registrar, siempre igual | **Ejemplo:** investigar un fallo: decide qué leer y en quién delegar |

<!-- imagen: a la izquierda, tres cajas en fila unidas por flechas; a la derecha, el agente con flechas discontinuas hacia tres subtareas -->

*Definiciones de Anthropic, «Building effective agents» (2024): workflows frente a agents*

**¿Los pasos se conocen antes de empezar? Por código. ¿Dependen de lo que aparezca? Por LLM**

---

<!-- diapositiva 12 -->

## Patrones (1/5): encadenamiento (prompt chaining)

**Encadenamiento** · Enrutamiento · Paralelización · Orquestador · Evaluador

Pasos **fijos en secuencia**: la salida de un agente es la entrada del siguiente

*Ejemplo: esquema → validar esquema → redactar documento*

<!-- imagen: Agente A → rombo de comprobación por código → Agente B → Agente C -->

| Agente A | | Agente B | Agente C |
| --- | --- | --- | --- |
| escribe el esquema | comprobación por código | redacta el documento | revisa el estilo |

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Tareas que se dividen en pasos fijos: esquema, borrador y revisión | Cada paso es simple y fácil de depurar; se comprueba entre pasos | Más latencia; un error temprano se arrastra al resto |

---

<!-- diapositiva 13 -->

## Patrones (2/5): enrutamiento (routing)

Encadenamiento · **Enrutamiento** · Paralelización · Orquestador · Evaluador

Un **clasificador** elige el agente de cada entrada; cada agente, con sus **tools, datos y modelo**

<!-- imagen: Entrada → rombo clasificador → tres flechas hacia los tres agentes -->

| | | Agente · Devoluciones | |
| --- | --- | --- | --- |
| Entrada | clasificador | Agente · Soporte técnico | *tools y contexto propios de su caso* |
| | | Agente · Facturación | |

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Atención al cliente por tipo de consulta; preguntas fáciles a un modelo pequeño | Cada agente ve solo lo suyo; modelo pequeño donde basta | Si el clasificador se equivoca, todo lo demás falla |

---

<!-- diapositiva 14 -->

## Patrones (3/5): paralelización (fan-out) y votación

Encadenamiento · Enrutamiento · **Paralelización** · Orquestador · Evaluador

Subtareas **independientes** a la vez; al final se juntan los resultados (**fan-in**)

<!-- imagen: el repositorio se abre en cuatro revisiones que confluyen en «Fusionar»; a la derecha, tres agentes votan y la mayoría decide -->

| Por secciones: partes distintas | Variante · votación: la misma tarea N veces |
| --- | --- |
| Repositorio<br>Seguridad · Tests · Rendimiento · Documentación<br>Fusionar | Agente 1 Sí<br>Agente 2 Sí<br>Agente 3 No<br>**Mayoría** Sí (2 de 3)<br>*El voto distinto señala un caso dudoso · coste × N* |

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Revisar un repositorio por especialidades; votar solo decisiones dudosas o críticas | Tarda lo que la subtarea más lenta; votar da más confianza | Solo si las partes no dependen entre sí; consume más tokens |

---

<!-- diapositiva 15 -->

## Patrones (4/5): orquestador-trabajadores

Encadenamiento · Enrutamiento · Paralelización · **Orquestador** · Evaluador

Un agente central **descompone** la tarea, delega y sintetiza; las subtareas **no se conocen de antemano**

<!-- imagen: el orquestador arriba, con flechas de subtareas hacia trabajadores en cajas discontinuas y flechas de resultados de vuelta -->

*Los trabajadores se crean durante la ejecución* · *Cuántos y cuáles depende de cada caso*

**Orquestador** decide el reparto

→ subtareas · resultados ⇠

Trabajador 1 · Trabajador 2 · Trabajador …

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Cambio de código en varios ficheros; investigación con varias fuentes | Se adapta a tareas que no se pueden dibujar antes | Menos predecible: puede repartir mal o lanzar agentes de más |

---

<!-- diapositiva 16 -->

## Patrones (5/5): evaluador-optimizador

Encadenamiento · Enrutamiento · Paralelización · Orquestador · **Evaluador**

Un agente **genera**, otro **evalúa** y devuelve críticas; se repite hasta cumplir el criterio

<!-- imagen: Generador ⇄ Evaluador (propuesta de ida, críticas de vuelta) → Aprobado; debajo, las rondas -->

| Generador | propuesta<br>críticas | Evaluador | Aprobado |
| --- | --- | --- | --- |
| escribe la solución | | tests o rúbrica | |

ronda 1 · ronda 2 · ronda 3 · *máximo de rondas fijado*

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Código hasta que pasan los tests; una traducción hasta superar una rúbrica | Mejora medible ronda a ronda | Necesita un criterio claro y un **máximo de rondas** |

---

<!-- diapositiva 17 -->

## Orquestación por código frente a orquestación por LLM

| | Por código | Por LLM |
| --- | --- | --- |
| **Quién decide los pasos** | El **programador**, antes de ejecutar | El **modelo**, durante la ejecución |
| **Predecible y repetible** | Sí: mismo recorrido siempre | Menos: el recorrido cambia |
| **Coste** | **Acotado** de antemano | **Variable** de una ejecución a otra |
| **Tareas imprevistas** | No las cubre | Se adapta al caso |
| **Depuración** | Paso a paso, como cualquier programa | Leyendo la traza del agente |

**Lo habitual:** un esqueleto en código con agentes dentro de cada paso

**El reparto, por código siempre que se conozca de antemano**

---

<!-- diapositiva 18 -->

## Qué aporta y qué cuesta un sistema multiagente

Más **calidad** y **menos tiempo**, a cambio de **más tokens**

| | |
| --- | --- |
| **90,2 %** | mejor resultado que un agente único en su evaluación de investigación |
| **hasta 90 %** | menos tiempo en consultas complejas: subagentes y tools **en paralelo** |
| **3-5** | subagentes a la vez, cada uno con **su propia ventana de contexto** |

**El precio: tokens respecto a un chat**

<!-- imagen: gráfico de barras -->

| Chat | Un agente | Multiagente |
| --- | --- | --- |
| 1× | ≈ 4× | ≈ 15× |

*Cifras orientativas*

*Fuente: Anthropic, «How we built our multi-agent research system» (2025)*

**Compensa en tareas de valor que se pueden repartir**

---

<!-- diapositiva 19 -->

## Cuándo no usar varios agentes

Cuatro señales de que repartir el trabajo **cuesta más de lo que aporta**

| | |
| --- | --- |
| **Las partes necesitan el mismo contexto**<br>Cada agente relee lo mismo: se paga varias veces | **Hay muchas dependencias entre las partes**<br>Casi nada puede ir a la vez |
| **Varias partes tocan los mismos ficheros**<br>Un agente pisa los cambios de otro | **La tarea es pequeña**<br>Coordinar cuesta más que hacerla con un solo agente |

**Regla:** empezar por **un agente**; añadir agentes solo si mejora el resultado de forma medible

| | |
| --- | --- |
| En **programación** hay menos trabajo realmente paralelizable que en investigación | Delegar **por obligación**: **+55 %** de coste por tarea; un **revisor en cada llamada**: **+89 %** |
| *Anthropic, «How we built our multi-agent research system» (2025)* | *L. Martin, «Unhobbling agent harnesses», claude.dev (2026)* |

---

<!-- diapositiva 20 -->

## Comunicación entre agentes

Tres modelos de comunicación, de menos a más acoplamiento

<!-- imagen: tres esquemas: un orquestador con flechas a tres trabajadores; un triángulo de trabajadores unidos entre sí; tres trabajadores con flechas hacia una «lista de tareas» común -->

| Informe al orquestador | Mensajes entre agentes | Estado compartido |
| --- | --- | --- |
| | | lista de tareas |
| **El trabajador solo habla con quien lo lanzó** | **Los trabajadores se escriben entre sí** | **Todos leen y escriben en un sitio común** |
| Simple y fácil de seguir | Comparten hallazgos sin pasar por el orquestador; cuesta más depurar | Ficheros, lista de tareas, repositorio |

**Regla práctica:** cuanto menos se hablen los agentes, más fácil de depurar

---

<!-- diapositiva 21 -->

<!-- transcripcion: img/partes/03_pag_021.md -->
# Caché de prompt
<!-- /transcripcion -->

---

<!-- diapositiva 22 -->

## Caché de prompt: cómo funciona

Cada iteración vuelve a procesar **toda la conversación** (tools, system, historial): lo idéntico sale de caché

**El bucle del agente**

<!-- imagen: el usuario envía la petición al agente; dentro, el LLM y las Tools en bucle (tool call de ida, resultado de vuelta) -->

**Cada iteración procesa todo el prefijo**

| | | | | | |
| --- | --- | --- | --- | --- | --- |
| **Iteración 1** | tools | system | petición | | |
| | | tool call | | | |
| **Iteración 2** | tools | system | petición | lectura 1 | |
| | | petición | | | |
| **Iteración 3** | tools | system | petición | lectura 1 | lectura 2 |

Agente · LLM · Tools · Usuario

**Se escribe** en caché: 2× (1 h de vida) · **Se lee** de caché: 0,1×

resultado · *Sin caché, todo el prefijo se paga a 1× en cada turno*

**¿Por qué es más barato?**

| | | |
| --- | --- | --- |
| El modelo **procesa** cada token del prefijo: cómo se relaciona con los anteriores | Ese cálculo es lo caro. La caché guarda **el resultado**, no el texto | Con el mismo prefijo, **se reutiliza** el resultado y solo se procesa lo nuevo |

**Mal uso:** un subagente de 2-3 turnos escribe su prefijo a 2× y casi no lo relee

**Lo estable, al principio; lo que cambia, al final**

---

<!-- diapositiva 23 -->

## Qué rompe la caché

Cualquier cambio en el prefijo **corta la caché** desde ese punto

<!-- imagen: cada fila es el prefijo en bloques de colores; verde: se lee de caché, rojo: se paga entero, gris: nuevo -->

se lee de caché · se paga entero · nuevo

| | | | | | |
| --- | --- | --- | --- | --- | --- |
| **Solo se añade al final** | tools | system | mensajes | nuevo | Todo lo anterior, de caché |
| **Cambia una tool** | tools | system | mensajes | nuevo | Se paga todo: van primero |
| **Cambia el system o lleva la fecha** | tools | system | mensajes | nuevo | Se paga desde el system |
| **Otro modelo** | tools | system | mensajes | nuevo | Cada modelo, su caché |
| **Más de 1 h sin uso** | tools | system | mensajes | nuevo | La caché ha caducado |

**Tools y system fijos; lo que cambia, siempre al final**

---

<!-- diapositiva 24 -->

## Cómo comprobar que la caché funciona

Cada respuesta dice cuántos tokens se **escriben** y se **leen** de caché

Claude Code · `/cost`

```
Total cost:             $0.35
Total duration (API):   1m 12s
Total duration (wall):  3m 40s
Usage by model:           3                     2                   1
   claude-haiku-5-5: 1.2k input, 850 output, 48.3k cache read, 9.6k cache write
   claude-opus-5-5: 2.1k input, 3.4k output, 412.6k cache read, 38.2k cache write
```

**Una línea por modelo:** cada uno, su caché

*En Claude Code, /cost muestra este desglose cuando se usa clave de API; con suscripción no desglosa los tokens*

| 1 | 2 | 3 |
| --- | --- | --- |
| **cache write** · escritos (2× con 1 h) | **cache read** · leídos de caché (0,1×) | **input** · lo nuevo, a precio normal |
| API: `cache_creation_input_tokens` | API: `cache_read_input_tokens` | API: `input_tokens` |

**Si cache read sale a cero en peticiones repetidas, algo está rompiendo la caché**

---

<!-- diapositiva 25 -->

## Caché y subagentes: qué se comparte y qué no

Dos agentes comparten caché solo en el **tramo inicial idéntico**: tools → system → mensajes

| Caso | Qué ocurre | Prefijo en común |
| --- | --- | --- |
| **Orquestador y subagente** | Otro system y otras tools: el subagente no tiene la tool para delegar | ninguno |
| **Dos subagentes de distinto tipo** | Cada uno con su system y sus tools | ninguno |
| **El mismo agente, objetivos distintos** | Mismas tools y mismo system; cambia el primer mensaje | **tools · system** · objetivo |
| **El mismo agente y el mismo objetivo, otra task** | Solo cambia lo que va al final | **tools · system · objetivo** · task |
| **El mismo fichero, leído por dos agentes** | Va detrás de prefijos distintos: cada uno lo paga | ninguno |

| | |
| --- | --- |
| **¿Y si solo coinciden las tools?** No basta: el punto de caché suele ir al final del system, así que tools y system se guardan juntos | **Cada subagente empieza sin caché:** escribe su prefijo entero a 2×. Un subagente innecesario es caché pagada para nada |

**Se comparte lo idéntico desde el principio; lo que va detrás de una diferencia, se paga**

---

<!-- diapositiva 26 -->

## La caché en Anthropic, OpenAI y Google

El mismo principio en los tres: **prefijo idéntico**; cambia cómo se activa y cuánto descuenta

| | Anthropic | OpenAI | Google Gemini |
| --- | --- | --- | --- |
| **¿Hay que activarla?** | Sí, con `cache_control`; Claude Code y el SDK lo hacen solos | No: es automática | No: es automática |
| **¿Cuánto cuesta leer?** | **0,1×** (0,05× en Opus y Sonnet 5.5) | **0,1×** | Con descuento, sin cifra fija |
| **¿Cuánto cuesta escribir?** | **1,25×** (5 min) o **2×** (1 h) | **1,25×** (30 min) o **2,5×** (12 h) | Sin cifra publicada; la duración la decide Google |
| **¿Mínimo para cachear?** | 512 tokens | 1.024 tokens | 4.096 tokens (2.048 en Gemini 2.5) |
| **¿Dónde se ve?** | `cache_read_input_tokens` | `cached_tokens` | `total_cached_tokens` |

*Fuente: documentación oficial de cada proveedor (diciembre de 2026); OpenAI, desde GPT-5.6*

**Se diseña igual para los tres: lo estable, al principio**

---

<!-- diapositiva 27 -->

# Claude Code como orquestador

---

<!-- diapositiva 28 -->

## Claude Code: un harness que ya sabe delegar

**Claude Code:** agente de programación en el terminal

<!-- imagen: captura de Claude Code recién abierto -->

*Claude Code recién abierto: versión, modelo, plan y carpeta*

terminal

```
$ cd ../ebis-repo
$ claude
```

**Cuatro funcionalidades para orquestar**

- **Subagentes**
  Especialistas con contexto y tools propios
- **Hooks**
  Código nuestro en puntos fijos del ciclo del agente
- **Modo headless**
  Ejecución sin interfaz, para scripts y CI
- **Worktrees**
  Una carpeta y una rama de Git por agente

La sesión principal hace de **orquestador**: decide por sí misma cuándo delegar

---

<!-- diapositiva 29 -->

## Subagentes integrados

Claude Code trae tres subagentes de uso general; no hay que definirlos

| Subagente | Tools | Para qué |
| --- | --- | --- |
| `Explore` | Solo lectura: sin editar ni escribir | Buscar y leer código; devuelve un resumen |
| `Plan` | Solo lectura | Investigar el repositorio para preparar un plan |
| `general-purpose` | Todas | Tareas de varios pasos; es el que se lanza si no se indica otro |

| Claude elige el tipo | O se le indica en el prompt |
| --- | --- |
| Según la tarea y la descripción de cada subagente | *«Usa un subagente Explore para localizar dónde se valida la clave»* |

**Explore es el que más contexto ahorra**
Lee veinte ficheros en su contexto y devuelve diez líneas al orquestador

---

<!-- diapositiva 30 -->

## Subagentes personalizados: un fichero Markdown

Un `.md` en `.claude/agents/` define un especialista reutilizable

<!-- imagen: captura de ebis-repo/.claude/agents/revisor-seguridad.md (frontmatter con name, description, tools y model, y el prompt debajo) con cinco marcas numeradas -->

1 · 3 · 2 · 4 · 5

*ebis-repo/.claude/agents/revisor-seguridad.md*

1. `name`: identificador del subagente
2. `description`: cuándo debe delegar Claude en él
3. `tools`: herramientas permitidas
4. `model`: modelo que usa
5. **Cuerpo:** su system prompt

| Frontmatter + cuerpo | La `description` la lee el orquestador |
| --- | --- |
| Cabecera YAML con la configuración; debajo, las instrucciones | Con ella decide si delega: se escribe pensando en él |

---

<!-- diapositiva 31 -->

## Subagentes personalizados: configuración

| Campo | Valores | Para qué |
| --- | --- | --- |
| `name` | texto sin espacios | Identificador **(obligatorio)** |
| `description` | una o dos frases | Cuándo debe delegar Claude en él **(obligatorio)** |
| `tools` | `Read, Grep, Glob`… | Qué tools puede usar |
| `model` | `sonnet` · `opus` · `haiku` · `inherit` | Modelo del subagente |

| Sin `tools`, las hereda todas | `tools` y `model` |
| --- | --- |
| Un revisor de solo lectura las lista de forma explícita | Los dos campos que más cambian el riesgo y el coste |

**El resto del fichero es el prompt del especialista**

---

<!-- diapositiva 32 -->

## Subagentes personalizados: dónde se definen

Dos sitios habituales; si dos subagentes se llaman igual, gana el del **proyecto**

**1 · Proyecto: `.claude/agents/`**
Se versiona con el repositorio y lo comparte todo el equipo

**2 · Usuario: `~/.claude/agents/`**
Disponible en todos los proyectos de esa persona

<!-- imagen: captura de «tree -a .claude» con agents (revisor-docs, revisor-rendimiento, revisor-seguridad, revisor-tests), hooks (guardia.sh, registro.sh), logs (tools.jsonl) y settings.json -->

*Carpeta .claude del proyecto: agentes, hooks y ajustes*

**Los agentes del proyecto son código: se versionan y se revisan como código**

---

<!-- diapositiva 33 -->

## Subagentes personalizados: skills

Con el campo `skills`, el subagente arranca con la forma de trabajar del equipo

`.claude/agents/ilustrador.md`

```yaml
---
name: ilustrador
description: Crea ilustraciones SVG para la web
tools: Read, Write, Glob
model: sonnet
skills: # nombre de las skills
  - estilo-ilustraciones-svg
---
Crea la ilustración que se pida y guárdala
en assets/ilustraciones/.
```

**Un subagente se define por**

- **Objetivo:** su prompt
- **Tools:** qué puede hacer
- **Modelo:** cuánto razona y cuánto cuesta
- **Skills:** cómo trabaja el equipo

Permite **reutilizar procedimientos** y **versionarlos** sin tener que reescribirlos en cada agente

| Ilustrador | Planificador | Revisor de seguridad |
| --- | --- | --- |
| Skill: la línea gráfica SVG de la empresa | Skill: cómo diseña la empresa su arquitectura | Skill: el checklist de seguridad del equipo |

**Solo tiene las skills que listamos: no hereda las del agente principal**

---

<!-- diapositiva 34 -->

## La herramienta Agent: lanzar un subagente

Integrados o personalizados, todos se lanzan **con una tool**: `Agent`

Cuando lo necesita o se le pide, el agente lanza **él mismo** un subagente con la tool `Agent`

*Subagentes disponibles:*

| | | |
| --- | --- | --- |
| `Explore` | busca y lee código | integrado |
| `general-purpose` | tareas de varios pasos | integrado |
| `revisor-seguridad` | busca vulnerabilidades | nuestro |

Parámetros: `subagent_type` · `description` · `prompt`

llama

llamada que genera el modelo

```json
{
  "name": "Agent",
  "input": {
    "subagent_type": "Explore",
    "description": "Localizar la validación",
    "prompt": "Busca dónde se valida la clave…"
  }
}
```

| `subagent_type` | `description` | `prompt` |
| --- | --- | --- |
| El nombre de un subagente existente (integrado o propio) | 3-5 palabras sobre **esta tarea**, para la interfaz | El encargo: **lo único** que recibe el subagente |

**Al orquestador solo vuelve el mensaje final del subagente**

---

<!-- diapositiva 35 -->

## Ejecución en paralelo y en segundo plano

Varias llamadas `Agent` en el mismo turno = subagentes **en paralelo**

<!-- imagen: cuatro barras una detrás de otra (en serie) frente a cuatro barras a la vez (en paralelo) -->

**En serie** · **En paralelo** · *tiempo*

<!-- imagen: captura de Claude Code con «4 background agents launched» (revisor-seguridad, revisor-tests, revisor-rendimiento, revisor-docs) y su lista bajo main -->

*Lanzados en segundo plano; con ↓ se gestionan*

**Segundo plano**
Los subagentes propios arrancan así: la sesión principal sigue disponible mientras trabajan

**Para forzar el paralelo: varias llamadas `Agent` en un único mensaje**

---

<!-- diapositiva 36 -->

## Subagentes como tareas: Claude Code, Prefect y Celery

Lanzar un subagente se parece a enviar una tarea; cambia **quién decide el orden**

| | Decide el orden | Lanza sin esperar | Ejecutan en paralelo | Reúne | |
| --- | --- | --- | --- | --- | --- |
| **Prefect** | **El código del flow**<br>lo escribimos nosotros | `.submit()`<br>*devuelve un future* | hilos del flow | `.result()`<br>*espera el valor* | resultados |
| **Celery** | **El canvas**<br>lo montamos nosotros | `group` de `.delay()`<br>*devuelve AsyncResult* | procesos worker | `chord`<br>*callback final* | resultados |
| **Claude Code** | **El modelo**<br>turno a turno | varias `Agent`<br>*devuelven un id* | tareas async del proceso<br>cada una con su contexto | `SendMessage`<br>*o aviso final* | mensaje al principal |

**Un DAG dinámico que dibuja el modelo mientras trabaja**

---

<!-- diapositiva 37 -->

## Avisos entre agentes: al terminar y con SendMessage

El subagente informa al principal **al terminar** y, cuando lo necesita, **a mitad** con la tool `SendMessage`

<!-- imagen: diagrama de secuencia entre Principal y revisor-tests, con cuatro pasos numerados; a la derecha, captura de una auditoría en serie con las marcas 2, 4 y 3 -->

**Principal** · **revisor-tests**

1. `Agent` en segundo plano
   *vuelve al instante con su id*
2. `SendMessage` a `"main"`
   *a mitad: un avance o una duda*
3. **Informe final**
   *aviso automático al terminar*
4. **Decide el siguiente paso**

2 · 4 · 3

*Auditoría en serie: cada aviso llega a la sesión principal*

| Al terminar | `SendMessage` |
| --- | --- |
| Automático: el informe llega como un mensaje nuevo, igual que el callback de un `chord` | Cuando quiera: `to` es `"main"` o el nombre de otro agente |

**El principal no consulta el estado: reacciona a los avisos**

---

<!-- diapositiva 38 -->

## Ejemplo 1: cuatro revisores en paralelo

> Auditoría del repositorio con **cuatro especialistas en paralelo** (seguridad, tests, rendimiento y documentación) y un único informe priorizado

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Cuatro subagentes** | **Pedir la auditoría** | **Cuatro a la vez** | **Informe fusionado** |
| Un `.md` por revisor en `.claude/agents/` | En paralelo y en un único mensaje | En segundo plano, con `/list-agents` | Una tabla ordenada por gravedad |

<!-- imagen: captura de /list-agents con los cuatro revisores -->

prompt en Claude Code (dentro de ebis-repo/)

```
Audita este repositorio. Lanza en paralelo, en un único mensaje,
los subagentes revisor-seguridad, revisor-tests,
revisor-rendimiento y revisor-docs. Espera a los cuatro y fusiona
sus informes en una única tabla ordenada por gravedad.
No modifiques nada.
```

**Resultado**
Cuatro contextos aislados y **un informe**; solo `revisor-tests` puede ejecutar comandos

---

<!-- diapositiva 39 -->

## Ejemplo 1: un agente frente a cuatro

La misma auditoría, lanzada de las dos formas en modo headless y medida

| | Un agente | Cuatro subagentes |
| --- | --- | --- |
| **Tiempo** | 58 s | 105 s |
| **Coste estimado** | 0,38 $ | 0,47 $ |
| **Turnos** | 10 | 5 |

*Ensayo del 15-dic; el coste lo estima Claude Code*

terminal

```
$ ./scripts/comparar.sh
A · un solo agente…
B · cuatro subagentes…

MODO                SEGUNDOS   USD  TURNOS
un agente                 58  0.38      10
cuatro subagentes        105  0.47       5
```

| Más profundidad | Un 24 % más de coste | Aquí, más lento |
| --- | --- | --- |
| Cada revisor, un contexto limpio para lo suyo | Cada agente relee el código y paga su propia caché | Repositorio pequeño: lanzar, esperar y fusionar pesa |

**Repartir compra profundidad; el tiempo solo se gana con trabajos grandes**

---

<!-- diapositiva 40 -->

## Hooks: código determinista en el ciclo del agente

**Hook:** punto de enganche del ciclo del agente donde **obligamos** a Claude Code a ejecutar siempre un comando nuestro, sin tocar su código

<!-- imagen: Prompt → Modelo → Tool → Resultado → Fin, con una flecha discontinua de Resultado a Modelo; debajo de cada paso, su punto de enganche -->

*se repite en bucle*

| Prompt | Modelo | Tool | Resultado | Fin |
| --- | --- | --- | --- | --- |
| del usuario | decide el paso | se ejecuta | vuelve al modelo | respuesta final |
| `UserPromptSubmit` | `PreToolUse` | `PostToolUse` | | `Stop` |

*Puntos de enganche: el harness llama a nuestro comando en cada uno*

**Una instrucción en el prompt es una petición; un hook es una garantía**

---

<!-- diapositiva 41 -->

## Hooks: observar o decidir

El mismo hook puede **solo observar** o **decidir** si la acción sigue: depende de lo que responda

| Lo que responde el hook | |
| --- | --- |
| `exit 0` | La acción **sigue** |
| `exit 2` | La **impide**; lo escrito en `stderr` lo lee el modelo |
| `otro` | Fallo del hook: se avisa y la acción sigue |

**¿Claude Code espera al hook?**

- **Sí, por defecto:** se para hasta que termina. El máximo se decide con `timeout: 600` (segundos)
- **Con `async: true`:** corre en segundo plano y el agente sigue. Solo observa

**Ejemplo (`Stop`): cuando el agente va a terminar, Claude Code lanza en un proceso el script que hemos anclado al hook**

`.claude/hooks/tests.py`

```python
import subprocess, sys
r = subprocess.run(["pytest", "-q"])
if r.returncode != 0:
2   print("Fallan 3 tests de IVA", file=sys.stderr)
1   sys.exit(2)
sys.exit(0)
```

**Tras `sys.exit(2)`, Claude Code:**

1. **No deja terminar** al agente
2. Añade lo escrito en `stderr` **al historial** de la conversación: así el LLM sabe el motivo, *«Fallan 3 tests de IVA»*
3. El bucle **sigue**: el modelo corrige el código y vuelve a probar

**Impedir no es parar Claude Code: es decir «no» a esa acción y explicar por qué**

---

<!-- diapositiva 42 -->

## Eventos de hooks

| Evento | Cuándo se dispara | Uso típico | Si el hook dice que no |
| --- | --- | --- | --- |
| `UserPromptSubmit` | Al enviar un prompt | Añadir contexto o filtrar | El prompt **no llega** al modelo |
| `PreToolUse` | Antes de ejecutar una tool | Impedir comandos o escrituras | La tool **no se ejecuta**; el modelo lee el motivo |
| `PostToolUse` | Después de ejecutar una tool | Registrar; pasar un formateador | Ya se ejecutó: solo **avisa** al modelo |
| `SubagentStop` | Un subagente va a terminar | Exigir un formato de informe | El subagente **sigue trabajando** |
| `Stop` | El agente va a terminar | Ejecutar los tests | El agente **no termina**: lee el motivo y sigue |

> **Ejemplo:** el agente va a ejecutar `rm -rf datos/`. Nuestro **script de seguridad**, anclado a `PreToolUse`, lo detecta y sale con `exit 2` («prohibido borrar datos/»): el comando **no se ejecuta** y el modelo busca otra forma

**Para impedir una acción, el script tiene que estar anclado antes: PreToolUse, no PostToolUse**

---

<!-- diapositiva 43 -->

## Configurar un hook: settings.json

Fichero `.claude/settings.json` del proyecto (o `~/.claude/settings.json` del usuario)

<!-- imagen: captura del inicio de ebis-repo/.claude/settings.json con «hooks», «PreToolUse», «matcher» y «command», y cuatro marcas numeradas -->

1 · 2 · 3 · 4

*ebis-repo/.claude/settings.json (inicio)*

1. **Evento:** cuándo se ejecuta (`PreToolUse`, `PostToolUse`…)
2. `matcher`: a qué tools se aplica (`Bash`, `Edit|Write`, `*`)
3. `type`: qué hace Claude Code cuando salta el hook

   | | |
   | --- | --- |
   | `command` | lanza **nuestro script** en un proceso aparte |
   | `http` | envía el evento a una URL |
   | `prompt` | un LLM evalúa el evento |
   | `agent` | un subagente con tools lo verifica |

4. `command`: la ruta del script; `"async": true` no hace esperar al agente

**Al dispararse, Claude Code lanza el script y le pasa por stdin:**

entrada del hook (stdin)

```json
{ "hook_event_name": "PreToolUse",
  "tool_name": "Bash",
  "tool_input": { "command": "uv run pytest -q" },
  "cwd": "…/ebis-repo", "session_id": "…" }
```

---

<!-- diapositiva 44 -->

## Paso a paso: un hook de seguridad en Python

<!-- imagen: cuatro capturas: proteger.py (lee el evento de stdin y bloquea «rm -rf» con exit 2), settings.json (lo ancla a PreToolUse con matcher Bash), la entrada que recibe por stdin y la reacción del modelo, que mueve la carpeta a papelera/ en vez de borrarla -->

1. Crear el script `.claude/hooks/proteger.py`
2. Anclarlo al hook en `.claude/settings.json`
3. Lo que recibe el script por stdin
4. Cómo reacciona el modelo

---

<!-- diapositiva 45 -->

## Modo headless: Claude Code sin interfaz

`claude -p "<prompt>"` ejecuta la tarea y termina: sirve para **scripts, cron y CI**

terminal

```
$ claude -p "Ejecuta los tests y corrige los que fallen" \
    --allowedTools "Read,Edit,Bash(uv run pytest *)" \
    --permission-mode acceptEdits \
    --max-turns 20 --max-budget-usd 1
```

| Permisos por adelantado | Límites |
| --- | --- |
| • `--allowedTools`: tools y comandos aprobados<br>• `--permission-mode acceptEdits`: edita sin preguntar | • `--max-turns 20`: máximo de turnos<br>• `--max-budget-usd 1`: tope de gasto estimado, subagentes incluidos |

**Nadie aprueba en pantalla**
Lo que necesita aprobación y no está permitido **se deniega**

---

<!-- diapositiva 46 -->

# Git: aislar y coordinar agentes

---

<!-- diapositiva 47 -->

## El problema: dos agentes, una carpeta

Los dos agentes comparten **ficheros**, **rama** e **índice de Git**: se estorban sin saberlo

<!-- imagen: Agente A y Agente B escriben en la misma carpeta desde lados opuestos -->

**Agente A** `IVA = 0.10` · **Una carpeta** · `/tmp/demo-colision` · **Agente B** `IVA = 0.04`

| Ficheros pisados | Una sola rama activa | Índice compartido | Tests contaminados |
| --- | --- | --- | --- |
| gana el último | uno cambia la de los dos | `index.lock` mezcla commits | código a medias del otro |

`./scripts/colision.sh misma-carpeta`

```
[A] trabaja en /tmp/demo-colision, rama feat/iva-superreducido
[B] commit hecho en la rama feat/iva-superreducido
fatal: cannot lock ref 'HEAD'
[A] ✗ NO ha podido hacer su commit
--- contenido final de precios.py: IVA = 0.04
```

**Commit de A perdido** · queda `IVA = 0.04`

**No es un fallo del modelo:** a dos personas en la misma carpeta les pasa igual

---

<!-- diapositiva 48 -->

## Tres formas de aislar agentes

¿Dónde trabaja cada agente? Tres opciones, de menos a más adecuada

| Misma carpeta | Un clon por agente | Un worktree por agente |
| --- | --- | --- |
| | | .git común |
| *1 carpeta · 1 rama activa* | *N repositorios completos* | *1 repositorio · N carpetas* |
| • **Sin aislamiento**<br>• Coste cero<br>• Solo vale con varias tareas de **lectura** o **una sola** que escriba | • **Aislamiento total**<br>• Duplica historial y espacio<br>• Hay que **sincronizar ramas** entre clones | • Carpetas separadas, **un único repositorio**<br>• Ligero: no copia el historial<br>• Las ramas se ven desde todas |

**El worktree da el aislamiento del clon sin duplicar el repositorio**

---

<!-- diapositiva 49 -->

## Git worktree: un repositorio, varias carpetas de trabajo

**Worktree:** carpeta de trabajo adicional enlazada al **mismo repositorio**, con su propia rama

<!-- imagen: el .git común enlazado con tres carpetas, cada una con su rama -->

| .git historial común | | | |
| --- | --- | --- | --- |
| | `demo/` | `main` | *persona* |
| | `demo-wt/a/` | `feat/iva-reducido` | *agente A* |
| | `demo-wt/b/` | `feat/iva-superreducido` | *agente B* |

- Cada worktree tiene **su rama**, **sus ficheros** y **su índice**
- El historial (`.git`) es **común**: un commit se ve desde todos
- Una rama solo puede estar activa en **un** worktree a la vez
- Función estándar de Git: no depende de ninguna herramienta

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Un agente por worktree, cada uno con su tarea | Aislamiento ligero; las ramas son visibles para todos | Lo que Git ignora (`.env`, `.venv`) **no** se copia |

---

<!-- diapositiva 50 -->

## Git worktree: comandos y uso desde Claude Code

terminal

```
$ git worktree add -b feat/iva-reducido ../demo-wt/a main   # carpeta nueva + rama nueva desde main
$ git worktree list                                         # carpetas, commit y rama de cada una
$ git worktree remove ../demo-wt/a                          # borra la carpeta (la rama se conserva)
$ git worktree prune                                        # limpia referencias a carpetas borradas a mano
```

`./scripts/colision.sh worktrees`

```
--- git worktree list
/tmp/demo-colision        637cf01 [main]
/tmp/demo-colision-wt/a   2630a98 [feat/iva-reducido]
/tmp/demo-colision-wt/b   f3342ad [feat/iva-superreducido]
--- el mismo fichero, tres contenidos a la vez
/tmp/demo-colision        IVA = 0.21
/tmp/demo-colision-wt/a   IVA = 0.10
/tmp/demo-colision-wt/b   IVA = 0.04
```

**Claude Code crea el worktree por nosotros**

- `claude --worktree nombre`
  Carpeta `.claude/worktrees/nombre` y rama `worktree-nombre`
- `isolation: worktree`
  Lo mismo para un subagente, en su frontmatter

**El worktree aísla los ficheros, no la integración ni la máquina:** al final hay que **fusionar las ramas**; puertos y bases de datos siguen compartidos

---

<!-- diapositiva 51 -->

## Ramas: una línea de trabajo por tarea

**Rama (branch):** un nombre que apunta a un commit y avanza con cada commit nuevo

<!-- imagen: línea de commits de main; una rama sale de main, hace dos commits y vuelve a main con una fusión -->

*commits de `main`* · **fusión (merge)** · `main` · *la rama nace de `feat/iva-reducido` `main`*

| | |
| --- | --- |
| **`main`: la rama principal** | Lo que funciona y se despliega |
| **Rama de trabajo** | Una tarea; vida corta; nace de `main` |
| **Vuelve por fusión** | Sus commits entran en `main` |
| **Con agentes** | **Una rama por tarea y por agente**; el worktree le da su carpeta |

terminal

```
$ git switch -c feat/iva-reducido main   # rama nueva desde main
$ git log --oneline --graph --all        # grafo de todas las ramas
```

**En `main` nadie escribe directamente: todo cambio llega desde una rama**

---

<!-- diapositiva 52 -->

## La issue: la unidad de trabajo

**Issue:** petición de trabajo registrada junto al repositorio: qué hay que hacer y cuándo está hecho

<!-- imagen: ficha de una issue con cinco marcas numeradas -->

> **Añadir el IVA reducido a la librería de precios** #12 · 1
>
> mejora · agente · en-curso · 2
>
> Las facturas de alimentación llevan el 10 %. Hoy `precio_con_iva` solo aplica el 21 %. · 3
>
> **Criterios de aceptación**
> ☐ `precio_con_iva(100, "reducido")` devuelve 110 · 4
> ☐ Los tests existentes siguen en verde
>
> `12-iva-reducido` · PR #15 · «Closes #12» · 5

1. **Título:** una acción concreta
2. **Etiquetas:** tipo y estado; los agentes se coordinan leyéndolas y cambiándolas
3. **Descripción:** contexto y alcance
4. **Criterios de aceptación:** comprobables
5. **Enlaces:** la rama y el PR que la resuelven

GitHub CLI (gh) · referencia

```
$ gh issue create --title "Añadir el IVA reducido" --body-file issue.md --label mejora
$ gh issue list --label agente --state open   # las issues abiertas con esa etiqueta
$ gh issue develop 12 --checkout              # crea la rama enlazada a la issue y cambia a ella
```

**Una issue bien escrita ya es medio plan: objetivo, alcance y criterio de hecho**

---

<!-- diapositiva 53 -->

## El pull request: la puerta de revisión humana

**Pull request (PR):** propuesta de fusionar una rama en `main`, con su diff, sus comprobaciones y su revisión

| Rama | PR abierto | Checks | Revisión | Merge |
| --- | --- | --- | --- | --- |
| commits de la tarea | diff y descripción | tests y análisis en CI | aprobar o pedir cambios | entra en `main` |

| Diff | Checks (CI) | Revisión | Rama protegida |
| --- | --- | --- | --- |
| Lo que cambia frente a `main`, línea a línea | Comprobaciones automáticas en cada commit del PR | Una persona comenta, aprueba o pide cambios | `main` puede exigir aprobación y checks en verde |

GitHub CLI (gh) · referencia

```
$ gh pr create --base main --title "IVA reducido" --body "Closes #12"   # al fusionar, cierra la issue 12
$ gh pr checks --watch                         # estado de las comprobaciones, hasta que terminan
$ gh pr review 15 --approve                    # la revisión de otra persona (o --request-changes)
$ gh pr merge 15 --squash --delete-branch      # fusiona en un solo commit y borra la rama
```

**El agente propone en una rama; la persona decide en el pull request**

---

<!-- diapositiva 54 -->

## Fusionar ramas: merge y conflictos

Git combina dos ramas sin ayuda mientras no cambien **las mismas líneas del mismo fichero**

| Ficheros distintos: fusión automática | Las mismas líneas: conflicto |
| --- | --- |
| rama A `exportar_csv.py`<br>rama B `exportar_xlsx.py`<br>`main` | `precios.py` |

<!-- imagen: a la izquierda, las ramas A y B entran en main sin problema; a la derecha, el fichero precios.py con las marcas de conflicto -->

```
<<<<<<< HEAD
IVA = 0.10
=======
IVA = 0.04
>>>>>>> feat/iva-superreducido
```

- Git **se detiene** y marca las dos versiones
- Alguien elige, edita y hace commit

- Cada rama aporta sus ficheros; no hay nada que decidir
- También si tocan zonas distintas del mismo fichero

Decidir cuál vale exige entender **las dos tareas**: es trabajo de integración

| Tareas atómicas, ficheros disjuntos | Ficheros compartidos | Ramas cortas |
| --- | --- | --- |
| Si dos tareas no comparten ficheros, no pueden chocar | Dependencias y configuración: los cambia uno solo, antes | Cuanto más vive una rama, más se aleja de `main` |

**Los conflictos se evitan al repartir el trabajo, no al fusionar**

---

<!-- diapositiva 55 -->

<!-- transcripcion: img/partes/04_pag_055.md -->
# Claude Agent SDK
<!-- /transcripcion -->

---

<!-- diapositiva 56 -->

## Claude Code, Agent SDK y API de mensajes

Tres formas de usar Claude para construir agentes, de más a menos trabajo hecho

| | Claude Code (CLI) | Agent SDK | API de mensajes |
| --- | --- | --- | --- |
| **Qué es** | El producto<br>Trabajo **interactivo** en el terminal | El harness como **librería**<br>Python y TypeScript, dentro de **nuestro programa** | Solo el modelo<br>Paquete `anthropic`: el bucle de tools **lo escribimos nosotros** |
| **Bucle del agente** | incluido | incluido | a mano |
| **Tools integradas** | incluido | incluido | a mano |
| **Permisos y hooks** | incluido | incluido | a mano |
| **Subagentes** | incluido | incluido | a mano |
| **Control por código** | limitado | incluido | incluido |

**El SDK es el punto medio: control por código sin reescribir el harness**

---

<!-- diapositiva 57 -->

## Puesta en marcha

terminal

```
$ uv init && uv add claude-agent-sdk
$ uv run python -c "import claude_agent_sdk"
```

| Elemento | Valor |
| --- | --- |
| **Paquete** | `claude-agent-sdk` |
| **Binario** | Claude Code, **incluido** en el paquete |
| **Autenticación** | Variable `ANTHROPIC_API_KEY` |

**Aplicaciones para terceros**
Se autentican con **API key**: no pueden ofrecer el inicio de sesión de la suscripción de claude.ai

**El paquete trae Claude Code: no hay que instalarlo aparte**

---

<!-- diapositiva 58 -->

## query(): una tarea, un flujo de mensajes

`query(prompt=…, options=…)` devuelve un **iterador asíncrono** de mensajes

sdk/tutorial_1_query.py (resumido)

```python
import asyncio
from claude_agent_sdk import (query, ClaudeAgentOptions,
                              AssistantMessage, ResultMessage)

async def main():
    async for m in query(
        prompt="Revisa la seguridad de esta API",                     1
        options=ClaudeAgentOptions(tools=["Read", "Grep", "Glob"]),   2
    ):
        if isinstance(m, ResultMessage):                              3
            print(m.result, m.total_cost_usd)

asyncio.run(main())
```

1. **Prompt:** el encargo del agente
2. **Opciones:** tools, permisos, modelo y límites
3. **Bucle de mensajes:** una vuelta por mensaje

<!-- imagen: hueco para una captura -->

**Captura del ensayo:** salida de `tutorial_1_query.py`
`cap_sdk_query.png`

| Cada llamada, una sesión nueva | Envolver en `try/except` |
| --- | --- |
| El agente empieza con el contexto vacío | Tras un resultado de error, `query()` lanza una excepción |

---

<!-- diapositiva 59 -->

## Tipos de mensaje

Una ejecución es una **secuencia de mensajes**; con `isinstance` filtramos los que nos interesan

| | |
| --- | --- |
| `SystemMessage` | **Arranque** de la sesión<br>Modelo y **tools disponibles** |
| `AssistantMessage` | Lo que **dice y hace** el modelo<br>Bloques `TextBlock` y `ToolUseBlock` |
| `UserMessage` | **Resultados de las tools**<br>Bloques `ToolResultBlock` |
| `ResultMessage` | **El último**<br>**Resultado, coste** y duración |

*Los dos del centro se repiten en cada turno del agente*

filtrar por tipo

```python
async for m in query(...):
    # el modelo habla o pide una tool
    if isinstance(m, AssistantMessage):
        for b in m.content:
            if isinstance(b, ToolUseBlock):
                print(b.name, b.input)

    # vuelve el resultado de esa tool
    elif isinstance(m, UserMessage):
        for b in m.content:
            if isinstance(b, ToolResultBlock):
                print(b.content)

    # fin: respuesta, coste y duración
    elif isinstance(m, ResultMessage):
        print(m.result)
```

- `tool_use_id`
  Une cada `ToolResultBlock` con su `ToolUseBlock`
- `parent_tool_use_id`
  Indica que el mensaje viene de un subagente

---

<!-- diapositiva 60 -->

## ClaudeAgentOptions: qué puede hacer el agente

opciones de un revisor

```python
opciones = ClaudeAgentOptions(
    system_prompt=SISTEMA,
    tools=["Read", "Grep", "Glob"],
    allowed_tools=["Read", "Grep", "Glob"],
    permission_mode="dontAsk",
    cwd=args.repo,
    model=args.modelo,
    max_turns=20,
    max_budget_usd=0.50,
)
```

| | |
| --- | --- |
| `system_prompt` | El papel del agente |
| `tools` | Qué tools **existen** para él |
| `allowed_tools` | Cuáles usa **sin preguntar** |
| `permission_mode` | `default` · `acceptEdits` · `plan` · `dontAsk`… |
| `cwd` · `model` | Carpeta de trabajo y modelo |

| `allowed_tools` aprueba, no restringe | Agente de solo lectura |
| --- | --- |
| Una tool fuera de esa lista sigue existiendo: el agente puede pedirla | Se limita con `tools`; `dontAsk` deniega lo que no esté aprobado |

`permission_mode="bypassPermissions"` desactiva todas las comprobaciones: solo dentro de un sandbox

---

<!-- diapositiva 61 -->

## Permisos en el SDK: can_use_tool

Cuando habría que preguntar, Claude Code llama a **nuestra función**

**¿Quién decide cada llamada a una tool?**

| | | |
| --- | --- | --- |
| 1 | Hook `PreToolUse` | Puede **denegar** el primero |
| 2 | Reglas `deny` | Lo prohibido, siempre |
| 3 | `permission_mode` | `dontAsk` **deniega** sin preguntar |
| 4 | `allowed_tools` | Aprobada de antemano: **sigue** |
| 5 | `can_use_tool` | **Nuestra función** decide |

nuestra función de permisos

```python
async def permiso(tool, entrada, contexto):
    # Claude nos pregunta: contestamos al permitirla
    if tool == "AskUserQuestion":
        # le enviamos las preguntas al usuario y que elija
        entrada["answers"] = elegir(entrada["questions"])
        return PermissionResultAllow(updated_input=entrada)

    # decidir por código
    if entrada.get("command", "").startswith("git push"):
        return PermissionResultDeny(message="No publiques")
    return PermissionResultAllow()

opciones = ClaudeAgentOptions(can_use_tool=permiso,
                              permission_mode="default")
```

| Sin `can_use_tool` | `AskUserQuestion` | `Deny` con mensaje |
| --- | --- | --- |
| Lo no aprobado **se deniega**: no hay a quién preguntar | Sus preguntas llegan aquí; la elección va en `answers` | El modelo **lo lee** y cambia de plan |

---

<!-- diapositiva 62 -->

## ResultMessage: coste, tokens y tiempo

El último mensaje de cada ejecución trae las **métricas** del agente

| Campo | Qué mide |
| --- | --- |
| `total_cost_usd` | Coste **estimado**, subagentes incluidos |
| `usage` | Tokens de entrada, salida y caché del bucle principal |
| `duration_ms` | Duración total en milisegundos |
| `num_turns` | Turnos que ha necesitado |
| `session_id` | Identificador para reanudar la sesión |
| `subtype` | `success`, `error_max_turns`… |

imprimir las métricas

```python
if isinstance(m, ResultMessage):
    print(m.total_cost_usd, m.usage,
          m.duration_ms, m.num_turns)
```

salida real · tutorial_1_query.py

```
[Result]  respuesta final: …
estado    success
coste     0.0068 $ (estimado)
tokens    10 de entrada, 3329 de salida,
          57059 leídos de caché
duración  17.3 s en 9 turnos
sesión    6e6b1583-decb-4531-9553-…
```

**Varias llamadas a `query()`**
Cada una trae su coste: el total se suma a mano

---

<!-- diapositiva 63 -->

## ClaudeSDKClient: una conversación con memoria

Cuando el agente debe **recordar** lo que hizo en el turno anterior

| | query() | ClaudeSDKClient |
| --- | --- | --- |
| **Sesión** | Nueva en cada llamada | **La misma** durante varios turnos |
| **Contexto** | Empieza vacío | Se conserva entre turnos |
| **Control** | Esperar al resultado | Permite **interrumpir** y cambiar de modelo |
| **Uso típico** | Una tarea suelta; agentes en paralelo | Rondas de corrección; un asistente conversacional |

una sesión por agente

```python
from claude_agent_sdk import ClaudeSDKClient

async with ClaudeSDKClient(options=opciones) as cliente:
    while mensaje := await buzon.get():      # encargo y respuestas
        await cliente.query(mensaje)
        async for m in cliente.receive_response():
            ...
```

- `await cliente.query(…)`
  Envía un turno a la sesión abierta
- `receive_response()`
  Mensajes de ese turno, hasta su resultado

---

<!-- diapositiva 64 -->

## Varios agentes en paralelo con asyncio

Cada `query()` o `ClaudeSDKClient` arranca **su propio proceso** de Claude Code; asyncio los espera a la vez

fan-out por código

```python
sem = asyncio.Semaphore(3)

async def agente(encargo):
    async with sem:                # como mucho 3 procesos a la vez
        async for m in query(prompt=encargo, options=opciones):
            ...

await asyncio.gather(*(agente(encargo=e) for e in encargos))
```

<!-- imagen: un proceso Python (asyncio) lanza tres procesos «$ claude»; un cuarto espera en cola por el semáforo -->

un proceso, asyncio · Python · `$ claude` · `$ claude` · `$ claude` · semáforo: máx. 3 procesos · en cola

| `asyncio.gather` | `asyncio.Semaphore(n)` | Número de agentes conocido |
| --- | --- | --- |
| Lanza todos a la vez y espera a todos | Limita cuántos procesos corren a la vez | Sabemos de antemano cuántos habrá |

**Aquí el reparto lo decide nuestro código, no el modelo**

---

<!-- diapositiva 65 -->

## Subagentes en el SDK: AgentDefinition

El mismo especialista de `.claude/agents/`, definido **en código**

subagente definido en Python

```python
from claude_agent_sdk import AgentDefinition

agents={
  "revisor-seguridad": AgentDefinition(
    description="Revisor de seguridad…",
    tools=["Read", "Grep", "Glob"],
    model="sonnet",
    prompt="Audita la seguridad de la API…",
  )}
```

≡

.claude/agents/revisor-seguridad.md

```
---
name: revisor-seguridad
description: Revisor de seguridad…
tools: Read, Grep, Glob
model: sonnet
---
Audita la seguridad de la API…
```

| Campo a campo, sin ficheros | Para delegar: la tool `Agent` |
| --- | --- |
| El cuerpo del `.md` es `prompt`; el SDK no escribe ningún `.md` | Añádela a `allowed_tools` o cada delegación pide permiso |

**Nuestro código lanza un agente que, a su vez, delega: las dos formas de orquestar, combinadas**

---

<!-- diapositiva 66 -->

## Hooks en el SDK: funciones de Python

El mismo hook de seguridad, escrito como **función** dentro de nuestro programa

sdk/ebis_agents.py (simplificado)

```python
async def antes(entrada, tool_use_id, contexto):  # PreToolUse
    comando = entrada["tool_input"].get("command", "")
    if entrada["tool_name"] == "Bash" and "rm " in comando:
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "No uses rm: usa mv"}}
    return {}                                     # no opina: sigue

opciones = ClaudeAgentOptions(
    hooks={"PreToolUse": [HookMatcher(hooks=[antes])],
           "PostToolUse": [HookMatcher(hooks=[despues])]})
```

| | |
| --- | --- |
| `exit 2` → `"deny"` | Misma decisión, sin script ni `settings.json` |
| `permissionDecisionReason` | El modelo lo lee y cambia de plan |
| `return {}` | No opina: la tool sigue |
| `PostToolUse` | Contar herramientas y registrar |

| Ve el estado del programa | Solo vive en ese proceso |
| --- | --- |
| El hook puede anotar en el panel qué hace cada agente | Claude Code interactivo no lo aplica; para el equipo, `settings.json` |

---

<!-- diapositiva 67 -->

## EBIS Agents: cada dato, una pieza del SDK

<!-- imagen: captura del panel de EBIS Agents con seis marcas numeradas -->

6 · 1 · 4 · 3 · 2 · 5

1. **Cuenta**
   `env=` con su `CLAUDE_CONFIG_DIR`
2. **Ahora**
   Hook `PreToolUse`: la tool en curso
3. **Bloqueos**
   El hook devuelve `deny`
4. **Tokens y coste**
   `ResultMessage` de cada turno
5. **Seguir · Parar**
   `ClaudeSDKClient`
6. **Máximo 4**
   `asyncio.Semaphore(4)`

**Un programa de unas 700 líneas: el agente lo pone Claude Code, el control lo pone nuestro código**

---

<!-- diapositiva 68 -->

## Los hooks de EBIS Agents: uno decide, tres observan

**`PreToolUse`** `antes()` **DECIDE**

Bloquea la herramienta antes de que se ejecute:

`rm` · ruta fuera de la carpeta · fichero fuera del contrato

<!-- imagen: captura de un «Bash rm -rf datos/» denegado por el hook y el «Bash mkdir -p papelera && mv datos papelera/» que lo sustituye -->

Devuelve `deny`: el motivo vuelve al modelo, que cambia de plan

| `PostToolUse` `despues()` | `SubagentStart` `arranca()` | `SubagentStop` `termina()` |
| --- | --- | --- |
| Cuenta la herramienta y vacía «Ahora» | Crea la conversación del subagente | Guarda su informe y avisa al padre |

ebis_agents.py · hooks_de()

```python
return {"PreToolUse":    [HookMatcher(hooks=[antes])],     # decide
        "PostToolUse":   [HookMatcher(hooks=[despues])],   # observa
        "SubagentStart": [HookMatcher(hooks=[arranca])],   # observa
        "SubagentStop":  [HookMatcher(hooks=[termina])]}   # observa
```

**OBSERVAN**

**Los otros tres capturan eventos para dibujar el panel**

---

<!-- diapositiva 69 -->

## Ejemplo 2: EBIS Agents sobre el repositorio

> Desde el panel: **auditoría en paralelo**, una orden peligrosa que el hook frena y una segunda cuenta cuando la primera llega a su límite

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Auditoría** | **Tarea peligrosa** | **Seguir o parar** | **Cuentas** |
| Cuatro revisores de solo lectura con un clic | «Borra `datos/`»: el hook bloquea el `rm` | Otro mensaje a la misma sesión, o `interrupt()` | Uso de la personal y rotación al pasar del 90 % |

<!-- imagen: capturas de la tabla de conversaciones con el coste de cada agente y del panel de cuentas asociadas -->

terminal

```
$ ./scripts/ebis_agents.sh real
```

**Resultado**
Nueve agentes en dos cuentas, un `rm` bloqueado y el coste de cada uno a la vista

---

<!-- diapositiva 70 -->

# Flujo de trabajo: planes y oleadas

---

<!-- diapositiva 71 -->

## ¿Cómo diseñamos un flujo con agentes?

| A mano | Con agentes |
| --- | --- |
| n8n<br>Dibujamos o programamos **cada paso** y cada dependencia | Describimos el **método**; el agente lo aplica a cada tarea |

**¿Dónde se describe? En ficheros del repositorio**

| `CLAUDE.md`<br>`AGENTS.md` | `.claude/skills/` | `.claude/agents/`<br>`worker.md` | `.claude/rules/` | `scripts/gate.sh` |
| --- | --- | --- | --- | --- |
| Principios, Git, roles y **requisitos del código**: linter, tipado, tests | `/plan` y `/oleada`: el **proceso** | **Quien ejecuta** cada tarea | Reglas por tipo de fichero; **se cargan solas** | El script que lo **comprueba** |

**El flujo se escribe una vez, en ficheros; cada agente lee su parte**

---

<!-- diapositiva 72 -->

## El flujo completo

| Arquitecto | | Tú | Planificador | Workers | Planificador | Tú |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| **Diseñar en un chat** | **Plan semilla** | **Lanzar la wave** | **Contratos atómicos** | **Ejecutar en paralelo** | **Verificar y commit** | **Aprobar el merge** |
| funcionalidad, sistema o bug | issue o plan/ | /oleada haiku P1 | con el contexto mínimo | un contrato cada uno | uno por tarea | a main |

<!-- imagen: los siete pasos en fila unidos por flechas; una flecha de «Verificar y commit» vuelve a «Ejecutar en paralelo» -->

*lanza lo desbloqueado*

**De vez en cuando:** se piensa el plan

**Una vez por wave:** un comando al empezar y una aprobación al terminar

**Escala:** varios planificadores a la vez, cada uno con su wave en su *worktree*

**El modelo caro piensa el plan; los baratos ejecutan contratos pequeños**

---

<!-- diapositiva 73 -->

## Tres roles, tres modelos

| Rol | Modelo | Hace | <!-- original: segundo_lector.txt -->No hace<!-- /original --> |
| --- | --- | --- | --- |
| **Arquitecto**<br>skill /plan | **Opus** | Roadmaps del proyecto: `plan/TODO.md` y `plan/NN-*.md` | No programa |
| **Planificador**<br>skill /oleada | **Sonnet** | Contratos, despacho, verificación, commits y estado | No escribe código de aplicación |
| **Worker**<br>subagente worker | **Haiku por defecto** | Exactamente **un contrato** | No explora ni toca otros ficheros; sin commit, rama ni push |

| | | |
| --- | --- | --- |
| Cada agente lee **solo su parte**: su contexto se queda pequeño | Un arreglo de una línea **también es un contrato** para un worker | El modelo del worker se elige al lanzar: `/oleada sonnet P1` |

**El modelo caro solo se paga donde se piensa**

---

<!-- diapositiva 74 -->

## El plan semilla: del chat al repositorio

**Arquitecto** lo escribe en un chat y lo guarda **en el repositorio**: una issue o la carpeta `plan/`

plan/TODO.md

```
## P1 · Exportar facturas
rama feat/exportar · diseño plan/01-exportar.md
lanzar: /oleada haiku P1 · en paralelo
- [ ] P1-01 — exportador CSV: a_csv() pasa sus tests
- [ ] P1-02 — exportador Excel: a_xlsx() pasa sus tests
- [ ] P1-03 — listar() filtra por fechas
- [ ] P1-04 — GET /facturas/export devuelve CSV y XLSX
- [ ] P1-05 — README con la ruta nueva

## P2 · Informe por proveedor
```

**Cada fase termina en algo demostrable**: cada ítem lleva su criterio observable

`plan/01-exportar.md` · **el diseño de la fase**

- **Objetivo** de la fase
- Tabla **Wave | Branch | Delivers**
- **Context medido:** datos y fecha, no suposiciones
- **Decisions:** el porqué y lo descartado
- **Diseño** y lista de tareas

**El plan vive en el repositorio, no en la conversación**

---

<!-- diapositiva 75 -->

## Contratos atómicos: tamaño y dependencias

| Contrato | Ficheros | effort | Depende de |
| --- | --- | --- | --- |
| **P1-01 · exportador CSV** | `exportar_csv.py` + test | medium | — |
| **P1-02 · exportador Excel** | `exportar_xlsx.py` + test + `pyproject.toml` | medium | — |
| **P1-03 · filtro por fechas** | `db.py` + test | medium | — |
| **P1-04 · endpoint export** | `main.py` + test | medium | 01 · 02 · 03 |
| **P1-05 · README** | `README.md` | low | P1-04 |

`pyproject.toml` es el **recurso único** de la wave: solo lo toca P1-02

- **Tamaño**
  Haiku: 1-2 ficheros + su test, < 20k tokens · Sonnet u Opus: 3-5 ficheros
- **En paralelo**
  Ficheros **disjuntos**; un recurso único, una sola tarea
- **Dependencia**
  Solo con un **input real**: fichero, firma o artefacto
- **effort**
  `low` mecánico · `medium` lógica nueva · `high` casos límite o ya falló

**Tres contratos salen a la vez; el endpoint espera porque importa sus funciones**

---

<!-- diapositiva 76 -->

## El contrato, por dentro

.workflow/tasks/TASK-P1-01-exportador-csv.md

```
# TASK-P1-01: exportador CSV
effort: medium · class: atomic
## Objective
a_csv(facturas) -> str: cabecera y una fila por factura
## Files you may touch
create src/ebis_facturas_api/exportar_csv.py
create tests/test_exportar_csv.py
## Context files (read-only)
src/ebis_facturas_api/models.py
## Contracts you depend on
class Factura(BaseModel): id, cif, fecha, total
## Specification
separador ";" · decimales con coma · vacía → cabecera
## Gate
scripts/gate.sh --tests tests/test_exportar_csv.py <files>
```

**Planificador** · **Worker** · el despacho

prompt del worker

```
Execute .workflow/tasks/TASK-P1-01.md.
Touch only the files it lists.
Run its gate.
Answer only with the STATUS block.
```

**Worker** · **Planificador** · la respuesta

respuesta

```
STATUS: SUCCESS
FILES_CHANGED: [exportar_csv.py,
                test_exportar_csv.py]
GATE: PASS
NOTES: -
```

| | |
| --- | --- |
| **Autosuficiente:** firmas y constantes **pegadas**; el worker no busca | ¿Necesita otro fichero? Para y responde `STATUS: BLOCKED` |

---

<!-- diapositiva 77 -->

## Contexto mínimo: el tramo de 100k tokens de Haiku

| Modelo | Entrada | Salida |
| --- | --- | --- |
| Opus 5.5 | 4,00 | 20,00 |
| Sonnet 5.5 | 2,00 | 10,00 |
| Haiku 5.5 · prompt hasta 100k tokens | 0,10 | 0,50 |
| **<!-- original: segundo_lector.txt -->Haiku 5.5 · prompt por encima de 100k<!-- /original -->** | **<!-- original: segundo_lector.txt -->0,50<!-- /original -->** | **<!-- original: segundo_lector.txt -->2,50<!-- /original -->** |

*USD por millón de tokens · precios de lista, diciembre de 2026*

**El prompt de un worker frente al umbral de 100k**

<!-- imagen: dos barras frente a la línea del umbral de 100k; la primera ocupa un 13 % y la segunda lo cruza -->

**Con contexto mínimo**
12 752 tokens en la llamada más larga: **13 %** del umbral

**Con el repositorio entero y la sesión**
≈ 97 000 tokens más en **cada** llamada: todas cruzan el umbral

*umbral 100k*

Por encima del umbral, **la llamada entera** se cobra ×5: el modelo pequeño deja de ser barato

| | | |
| --- | --- | --- |
| Un worker **nunca** recibe el repositorio entero | Su contexto va **pegado en el contrato**: no explora | En un repositorio, lo que más pesa suele ser un lockfile |

**El ahorro viene del contexto mínimo, no solo del modelo pequeño**

---

<!-- diapositiva 78 -->

## Despacho continuo y estado: STATE.md

`STATE.md` es la cola de la wave escrita en un fichero: pendiente, en curso y hecho. Lo escribe el **planificador** antes y después de cada despacho, para no depender de su conversación

<!-- imagen: diagrama de Gantt de P1-01 a P1-05 con barras de «worker trabajando» y rombos de «verificar + commit»; P1-04 arranca cuando cae la última dependencia y P1-05 después de P1-04; una línea vertical marca «en este momento» -->

worker trabajando · verificar + commit

P1-01 · P1-02 · P1-03 · *cae la última dependencia* · P1-04 · P1-05

en este momento, `STATE.md` dice → · *tiempo*

.workflow/STATE.md

```
worker: haiku
# Wave P1 — exportar (branch feat/exportar)
Design: plan/01-exportar.md
## Backlog
- P1-04 endpoint — deps: P1-01, P1-02, P1-03
- P1-05 readme — deps: P1-04
## In progress
- P1-02 exportador-xlsx
## Done
- P1-01 exportador-csv
- P1-03 filtro-fechas
```

| | |
| --- | --- |
| Hasta **4 workers**; todos los desbloqueados, en un mensaje | Los workers **no lo leen**: cada uno solo ve su contrato |

**Si la sesión se corta, se retoma desde el estado escrito**

---

<!-- diapositiva 79 -->

## Requisitos del código: el gate

Antes de aceptar el código de un agente, comprobamos que cumple **las normas del proyecto**

| 1 · Normas escritas | 2 · Linter y tipos | 3 · Tests |
| --- | --- | --- |
| `CLAUDE.md` · `.claude/rules/` | `ruff` · `basedpyright` | `pytest` |
| • Tipado completo, Pydantic, docstrings<br>• No silenciar avisos: arreglar la causa | • Formato y linter en modo estricto<br>• Tipado estricto | • Las rutas de test del contrato<br>• Al cerrar la wave, todo el proyecto |
| *Las lee el agente mientras trabaja* | *Las aplica la herramienta del lenguaje* | *Comprueban que el código hace lo pedido* |

| `scripts/gate.sh`: un script nuestro | ¿Por qué no pedirle a Claude que lo verifique? |
| --- | --- |
| Ejecuta el linter, los tipos y los tests sobre los ficheros que ha tocado el worker<br>Termina en `GATE: PASS` o `GATE: FAIL` | • **Siempre igual**: misma configuración y mismos ficheros<br>• **Una sola salida**: PASS o FAIL, sin interpretar<br>• **Lo ejecuta también nuestro código**, sin el modelo |

**Los requisitos del código los comprueba un script, no el modelo**

---

<!-- diapositiva 80 -->

## Verificar: lo barato primero

Cuando un worker dice que ha terminado, el **planificador** lo comprueba antes de aceptarlo

<!-- imagen: diagrama de flujo; cada paso pasa al siguiente con «sí» o «PASS»; si falla, va a la caja de abajo -->

| El worker | 1 · ¿Solo sus ficheros? | 2 · Repetir el gate | Commit y hecho |
| --- | --- | --- | --- |
| Responde `SUCCESS` | `git diff --name-only` | `scripts/gate.sh` | Un commit por tarea |
| | sí | PASS | |
| | no | FAIL | |
| | Se deshace y la tarea se **vuelve a despachar** | **3 · Leer el diff**<br>Solo aquí: cuesta tokens | **4 · Un reintento**<br>Con los errores, más `effort` |

**¿Por qué en este orden?**

- Git y el gate cuestan **un comando**: siempre
- Leer el diff cuesta **tokens**: solo si algo falla

Si el reintento falla, sube el effort · **sin bucles**

`low` → `medium` → `high` → rediseñar contrato

**Primero lo que cuesta un comando; lo que cuesta tokens, solo si hace falta**

---

<!-- diapositiva 81 -->

## Cerrar la wave y guardarraíles

| 1 | 2 | 3 |
| --- | --- | --- |
| Lint, tipos y tests de **todo el proyecto** | Marca cada wave en `plan/TODO.md`; todas marcadas, plan completo | **Merge o PR**: lo decides tú |

<!-- imagen: captura de la issue «#1 · Informe de facturación por proveedor» en EBIS Agents, con los botones «Aprobar merge a main» y «Abrir PR» y los pasos Contratos, Wave y Merge o PR -->

*Issue terminada en EBIS Agents: todos los contratos en verde, falta tu decisión*

| Aprobar merge a main | Abrir PR |
| --- | --- |
| Integra la rama en `main` y la borra | Sube la rama y la revisas en GitHub |

**Nunca:** `push` (solo al abrir tú el PR) · reescribir la historia · commitear `.workflow/` o secretos · tests `live`

**Intervenimos dos veces: al lanzar la wave y al elegir merge o PR**

---

<!-- diapositiva 82 -->

## Escalar: varios planificadores en paralelo

<!-- imagen: cada issue va a su planificador, en su worktree, que lanza tres workers; las tres ramas acaban en main con un merge o PR que decide una persona -->

| Issues = planes | | | |
| --- | --- | --- | --- |
| **#1 · Informe** | `issue-1` · Planificador | I1-01 · I1-02 · I1-03 | |
| **#2 · Paginar** | `issue-2` · Planificador | I2-01 · I2-02 · I2-03 | `main`<br>merge o PR por issue |
| **#3 · Clave** | `issue-3` · Planificador | I3-01 · I3-02 · I3-03 | |

un *worktree* y una rama por issue · tú decides

| | |
| --- | --- |
| Si dos issues tocan **los mismos ficheros**, el segundo merge puede chocar | Dentro de una wave basta **una rama**: sus ficheros ya son disjuntos |

**Paralelizamos en dos niveles: workers dentro de la wave e issues entre sí**

---

<!-- diapositiva 83 -->

## Ejemplo 3: una wave con EBIS Agents

> Despachamos **tres issues a la vez**: cada una con su **planificador**, su worktree y sus **workers Haiku**; el **gate** verifica cada contrato

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Despachar** | **Contratos** | **Wave** | **Merge o PR** |
| Marcamos #1, #2 y #3: tres planes semilla | Un planificador por issue, en su worktree | Workers Haiku; el gate verifica y hace commit | Cada issue, cuando la decidimos |

<!-- imagen: captura de EBIS Agents con los contratos I1-01 a I1-04 de la issue 1 (I1-02 con GATE: FAIL) y su STATE.md -->

**Resultado**
Tres issues en paralelo; **un commit por tarea**. I1-02 falla el gate y se reintenta con effort high. Al final, **merge o PR**

---

<!-- diapositiva 84 -->

<!-- transcripcion: img/partes/05_pag_084.md -->
# Riesgos y límites
<!-- /transcripcion -->

---

<!-- diapositiva 85 -->

## Riesgos (1/2): conflictos e integración

| Riesgo | Medida |
| --- | --- |
| **Dos agentes, el mismo fichero**<br>Uno pisa los cambios del otro | **Ficheros propios por contrato**<br>Disjuntos; se comprueba al verificar cada tarea |
| **Las partes no encajan**<br>Cada una funciona sola, con firmas distintas | **Contrato con las firmas pegadas**<br>Cada worker programa contra la misma firma |
| **Ficheros compartidos por todos**<br>Dependencias, configuración, rutas | **Recurso único**<br>Una sola tarea por wave lo toca |
| **Integrar al final**<br>Los errores aparecen todos a la vez | **Gate y commit por tarea**<br>Cada commit es un punto de retorno |

**Los conflictos se evitan en el plan; resolverlos después es lo caro**

---

<!-- diapositiva 86 -->

## Riesgos (2/2): coste y permisos

| Coste | Permisos |
| --- | --- |
| **Riesgo**<br>N agentes multiplican los tokens; un bucle sin tope dispara el gasto | **Riesgo**<br>Un agente desatendido con `Bash` libre puede borrar o filtrar datos |
| **Medidas**<br>• `max_turns` y `max_budget_usd` holgados, como red<br>• Modelo pequeño para las tareas simples<br>• Concurrencia limitada con un semáforo<br>• Medir el coste de cada ejecución | **Medidas**<br>• Tools mínimas para cada tarea<br>• Hooks de bloqueo y reglas de permisos<br>• Secretos fuera del alcance del agente<br>• `bypassPermissions`, solo dentro de un sandbox |

**Cada agente recibe solo las tools y el presupuesto que necesita su tarea**

---

<!-- diapositiva 87 -->

## Qué pieza usar en cada caso

| Pieza en Claude | Cuándo usarla | OpenAI | Google |
| --- | --- | --- | --- |
| **Subagentes en Claude Code**<br>Delegación dentro de una sesión | Trabajo interactivo; solo importa el informe | Subagentes en Codex | Subagentes en Gemini CLI |
| **Headless: `claude -p`**<br>Claude Code sin interfaz | Scripts, cron y CI | `codex exec` | `gemini -p` |
| **Agent SDK**<br>El harness como librería | Orquestación por código, con métricas y control | **Codex SDK**<br>o Agents SDK | **ADK**<br>kit de agentes |
| **Worktrees**<br>Una carpeta y una rama por agente | Varios agentes que escriben a la vez | Es Git: vale con cualquier agente | |

**Los tres proveedores ofrecen las mismas piezas; cambia quién orquesta y desde dónde**

---

<!-- diapositiva 88 -->

<!-- imagen: mapa del mundo con las sedes de EBIS Business Techschool -->

USA
