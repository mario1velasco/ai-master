# Sesión 3: Orquestar agentes con Claude Code y el Agent SDK

Explicación sencilla del día 3 del Tema 11, centrada en las ideas principales. Sale de las diapositivas (`Tema11_S3_Orquestar_Agentes.md`), de los enunciados de los ejercicios 4 y 5 (`Practica_4/4_repositorio_ebis_agents.pdf` y `Practica_5/5_plan_issue_ebis_agents.pdf`) y del código de `Practica_4/ebis-agents/`. No se ha ejecutado nada: los tiempos, costes y resultados que aparecen son los de las diapositivas y los enunciados. Los ejemplos marcados *ilustrativo* son míos, para entender la idea.

---

## 0. Dónde estamos

### Lo que pasó en las sesiones 1 y 2

- **Sesión 1:** un workflow de facturas dibujado en **n8n**. Cada nodo es un paso; el LLM trabaja dentro de un paso (extraer los datos).
- **Sesión 2:** el mismo proceso, pasado a **código**. **Prefect** lo convierte en un grafo (DAG) que se ejecuta en paralelo y se recupera si falla; **Celery** reparte miles de tareas entre workers.

En las dos, **los pasos los decide el programador** y el LLM solo rellena un hueco dentro de cada paso.

### La pregunta de esta sesión

¿Y si cada paso no es una llamada al modelo, sino **un agente entero** (un modelo que lee ficheros, ejecuta comandos y decide qué hacer)? ¿Y si son varios agentes a la vez sobre el mismo repositorio? Aparecen problemas nuevos:

- Cada agente tiene una **memoria limitada** (la ventana de contexto) y se llena.
- Dos agentes en la misma carpeta **se pisan** los ficheros.
- La salida de un agente **no es determinista**: hay que comprobarla siempre.
- Varios agentes **multiplican el gasto** de tokens.

### La idea de toda la sesión

> **Orquestar agentes = repartir, ordenar, verificar y recuperar.** Igual que con servicios, pero cada paso es un agente cuya salida hay que comprobar.

Y la respuesta práctica que construye la clase es un **método escrito en el repositorio**: un modelo caro **piensa el plan**, modelos baratos **ejecutan contratos pequeños** en paralelo, cada uno en su rama, y **un script (no el modelo)** comprueba que el código cumple las normas antes de aceptarlo.

### El hilo de la clase

| Bloque | Qué se ve |
|---|---|
| De un agente a varios | Por qué un solo agente se queda corto y qué es un sistema multiagente |
| Patrones de orquestación | Orquestar por código o por LLM; los cinco patrones; cuándo **no** usar varios agentes |
| Caché de prompt | Por qué repetir el mismo principio de la conversación sale mucho más barato |
| Claude Code como orquestador | Subagentes, hooks, modo headless |
| Git: aislar y coordinar agentes | Worktrees, ramas, issues, pull requests y conflictos |
| Claude Agent SDK | Lo mismo que Claude Code, pero controlado desde nuestro programa en Python |
| Flujo de trabajo: planes y oleadas | El método completo: arquitecto, planificador, workers, contratos y gate |
| Riesgos y límites | Qué puede salir mal y qué pieza usar en cada caso |

---

## 1. De un agente a varios

### 1.1 El encargo que desborda a un agente

El ejemplo de la clase: *«Audita este repositorio heredado: seguridad, tests, rendimiento y documentación»*. Un único agente lo hace **en serie**: primero seguridad, luego tests, luego rendimiento, luego documentación. Tiene que leer todo para opinar de todo, tarda la suma de las cuatro revisiones y mezcla cuatro especialidades en un informe.

### 1.2 Los límites de un agente único

**El primero y más importante: la ventana de contexto.** Todo lo que el agente lee y ejecuta se queda en su memoria de trabajo, que tiene un tamaño máximo. Cada fichero leído para la revisión de seguridad ocupa sitio que necesita la de rendimiento. Cuando se llena:

- **baja la calidad**: olvida instrucciones y mezcla hallazgos de varias revisiones;
- **la compactación pierde detalle**: el agente resume para hacer sitio, y lo resumido ya no se puede consultar.

> **El contexto es el recurso escaso de un agente.**

Y tres límites más:

| Límite | Qué pasa con un agente único | La solución |
|---|---|---|
| **Especialización** | Un único prompt, largo y genérico, para todo | Un especialista por tarea |
| **Tiempo** | Cuatro revisiones independientes que esperan su turno | Revisiones a la vez |
| **Permisos** | Un agente con todas las tools (leer, ejecutar, escribir) aunque solo los tests necesiten una terminal | Tools mínimas por tarea |

### 1.3 Qué es un sistema multiagente

Varios agentes, **cada uno con su objetivo, su contexto y sus tools**, que cooperan en una tarea:

- El **orquestador** reparte el trabajo, espera los resultados y redacta la respuesta final.
- Cada **trabajador (subagente)** recibe un encargo, lo resuelve con sus propias tools y termina.
- Cada trabajador devuelve **un informe, no su historial de trabajo**.

### 1.4 El contexto aislado: qué viaja y qué no

Entre el orquestador y cada trabajador hay una **frontera**. Solo la cruzan **dos textos**:

- **De ida:** el texto del encargo (más las instrucciones del proyecto, como el `CLAUDE.md`).
- **De vuelta:** el mensaje final del trabajador.

No viaja nada más: ni la conversación del orquestador, ni los ficheros que él ya leyó, ni las salidas intermedias del trabajador.

**Consecuencia:** el encargo tiene que ser **autosuficiente**. Si el trabajador no lo lee en el encargo, no lo sabe. Por eso un buen encargo dice el objetivo, qué ficheros puede leer y tocar, el criterio para saber que ha terminado y el formato de la respuesta. Esta idea vuelve con fuerza en el bloque 7 (los «contratos»).

### 1.5 Qué es orquestar

> **Orquestar agentes:** decidir quién hace cada parte, en qué orden, cómo se comprueba y qué ocurre si algo falla.

| Verbo | Pregunta | Ejemplo |
|---|---|---|
| **Repartir** | ¿Qué agente hace cada parte? | Sus tools, su modelo y el texto de su encargo |
| **Ordenar** | ¿Qué va a la vez y qué espera? | Lo independiente, en paralelo |
| **Verificar** | ¿Está bien cada resultado? | Tests, un esquema o una revisión |
| **Recuperar** | ¿Qué pasa si uno falla? | Reintentar y fijar un tope de gasto |

Es lo mismo que hacíamos con Prefect y Celery. **La diferencia:** antes cada paso era una función que siempre hace lo mismo; ahora cada paso es un agente y su salida **no es determinista**, así que hay que comprobarla siempre.

---

## 2. Patrones de orquestación

### 2.1 Dos formas de orquestar: por código o por LLM

La diferencia está en **quién decide los pasos**:

| | Por código (workflow) | Por LLM (agente orquestador) |
|---|---|---|
| **Quién decide los pasos** | El programador, antes de ejecutar | El modelo, durante la ejecución |
| **¿Siempre igual?** | Sí: mismo recorrido siempre | No: el recorrido cambia según el caso |
| **Coste** | Acotado de antemano | Variable de una ejecución a otra |
| **Tareas imprevistas** | No las cubre | Se adapta al caso |
| **Depurar** | Paso a paso, como cualquier programa | Leyendo la traza del agente |
| **Ejemplo** | factura → extraer → validar → registrar | Investigar un fallo: decide qué leer y en quién delegar |

La regla de la clase: **¿los pasos se conocen antes de empezar? Por código. ¿Dependen de lo que aparezca? Por LLM.** Y lo habitual es mezclar: **un esqueleto en código con agentes dentro de cada paso**. El reparto, por código siempre que se conozca de antemano.

(Son las definiciones de Anthropic en «Building effective agents», 2024: *workflows* frente a *agents*.)

### 2.2 Los cinco patrones

| Patrón | Cómo funciona | Para qué | Cuidado con |
|---|---|---|---|
| **Encadenamiento** | Pasos fijos en secuencia: la salida de uno es la entrada del siguiente, con una comprobación por código entre pasos | Esquema → borrador → revisión | Más latencia; un error temprano se arrastra |
| **Enrutamiento** | Un clasificador elige qué agente atiende cada entrada | Atención al cliente por tipo de consulta; lo fácil, a un modelo pequeño | Si el clasificador se equivoca, todo lo demás falla |
| **Paralelización** | Subtareas independientes a la vez y al final se juntan (fan-out + fan-in). Variante **votación**: la misma tarea N veces y gana la mayoría | Revisar un repositorio por especialidades; votar decisiones críticas | Solo si las partes no dependen entre sí; más tokens (votar cuesta × N) |
| **Orquestador-trabajadores** | Un agente central descompone la tarea **durante la ejecución** y decide cuántos trabajadores lanza | Cambios de código en varios ficheros; investigar con varias fuentes | Menos predecible: puede repartir mal o lanzar agentes de más |
| **Evaluador-optimizador** | Uno genera, otro evalúa y devuelve críticas, en rondas hasta cumplir el criterio | Código hasta que pasan los tests; una traducción hasta superar una rúbrica | Necesita un criterio claro y un **máximo de rondas** |

Los tres primeros son «por código» (el camino se conoce); el cuarto es el ejemplo típico de «por LLM».

### 2.3 Qué aporta y qué cuesta

Las cifras de Anthropic («How we built our multi-agent research system», 2025), orientativas:

- **90,2 %** mejor resultado que un agente único en su evaluación de investigación.
- **Hasta un 90 %** menos de tiempo en consultas complejas, con subagentes y tools en paralelo.
- **3-5** subagentes a la vez, cada uno con su ventana de contexto.
- **El precio:** respecto a un chat normal, un agente gasta unas **4 veces** más tokens y un sistema multiagente unas **15 veces** más.

> **Compensa en tareas de valor que se pueden repartir.**

### 2.4 Cuándo NO usar varios agentes

Cuatro señales de que repartir cuesta más de lo que aporta:

- Las partes **necesitan el mismo contexto**: cada agente relee lo mismo y se paga varias veces.
- Hay **muchas dependencias** entre las partes: casi nada puede ir a la vez.
- Varias partes **tocan los mismos ficheros**: un agente pisa los cambios de otro.
- La tarea es **pequeña**: coordinar cuesta más que hacerla con un solo agente.

> **Regla:** empezar por **un agente**; añadir agentes solo si mejora el resultado de forma medible.

Dos datos que lo apoyan: en programación hay menos trabajo realmente paralelizable que en investigación, y delegar «por obligación» sube un **55 %** el coste por tarea (poner un revisor en cada llamada, un **89 %**).

### 2.5 Cómo se comunican los agentes

De menos a más acoplados:

1. **Informe al orquestador:** cada trabajador solo habla con quien lo lanzó. Simple y fácil de seguir.
2. **Mensajes entre agentes:** los trabajadores se escriben entre sí. Comparten hallazgos sin pasar por el orquestador, pero cuesta más depurar.
3. **Estado compartido:** todos leen y escriben en un sitio común (ficheros, una lista de tareas, el repositorio).

> **Cuanto menos se hablen los agentes, más fácil de depurar.**

---

## 3. Caché de prompt

### 3.1 Por qué existe

Un agente trabaja en bucle: el modelo pide una tool, la tool devuelve un resultado, el modelo pide otra… Y en **cada vuelta** el modelo vuelve a procesar **toda la conversación** desde el principio: la definición de las tools, el system prompt, la petición y todo lo leído hasta ahora. Ese principio que se repite se llama **prefijo**.

Procesar cada token del prefijo (cómo se relaciona con los anteriores) es lo caro. La caché **guarda el resultado de ese cálculo** (no el texto), y si la siguiente vuelta empieza exactamente igual, lo reutiliza y solo procesa lo nuevo.

| | Cuánto se paga |
|---|---|
| Sin caché | Todo el prefijo a precio normal (1×) en cada vuelta |
| **Escribir** en caché | 2× (dura 1 hora) |
| **Leer** de caché | 0,1× |

O sea: escribir cuesta el doble, pero cada relectura sale a una décima parte. Compensa si se relee muchas veces. **Mal uso:** un subagente de 2-3 turnos escribe su prefijo al doble y casi no lo relee.

> **Lo estable, al principio; lo que cambia, al final.**

### 3.2 Qué rompe la caché

El orden del prefijo es siempre **tools → system → mensajes**, y cualquier cambio **corta la caché desde ese punto**:

| Qué cambia | Qué se paga |
|---|---|
| Solo se añade algo al final | Nada de lo anterior: todo sale de caché |
| Cambia una tool | Todo (las tools van primero) |
| Cambia el system, o lleva la fecha y hora | Desde el system |
| Otro modelo | Todo: cada modelo tiene su caché |
| Más de 1 h sin usarla | Todo: ha caducado |

*Ilustrativo:* poner «Hoy es 22-12-2026 16:30» al principio del system prompt rompe la caché en cada llamada.

### 3.3 Cómo comprobar que funciona

Cada respuesta dice cuántos tokens se **escriben** en caché (`cache_creation_input_tokens`), cuántos se **leen** (`cache_read_input_tokens`) y cuántos son nuevos (`input_tokens`). En Claude Code, `/cost` lo desglosa por modelo cuando se usa clave de API (con suscripción no desglosa los tokens).

> Si `cache read` sale a cero en peticiones repetidas, algo está rompiendo la caché.

### 3.4 Caché y subagentes

Dos agentes solo comparten caché en el **tramo inicial idéntico**. El orquestador y un subagente tienen otro system y otras tools, así que **no comparten nada**: cada subagente empieza sin caché y escribe su prefijo entero al doble. **Un subagente innecesario es caché pagada para nada.** Y un mismo fichero leído por dos agentes lo paga cada uno, porque va detrás de prefijos distintos.

### 3.5 En los tres proveedores

El principio es el mismo en Anthropic, OpenAI y Google (prefijo idéntico). Cambia cómo se activa y cuánto descuenta: en Anthropic hay que activarla con `cache_control` (Claude Code y el SDK lo hacen solos); en OpenAI y Gemini es automática. **Se diseña igual para los tres: lo estable, al principio.**

---

## 4. Claude Code como orquestador

**Claude Code** es un agente de programación en el terminal: un *harness* (el «arnés» que pone el bucle, las tools y los permisos alrededor del modelo) que **ya sabe delegar**. Trae cuatro funcionalidades para orquestar: **subagentes**, **hooks**, **modo headless** y **worktrees** (este último, en el bloque 5). La sesión principal hace de orquestador y decide por sí misma cuándo delegar.

### 4.1 Subagentes integrados

Claude Code trae tres, sin definir nada:

| Subagente | Tools | Para qué |
|---|---|---|
| `Explore` | Solo lectura | Buscar y leer código; devuelve un resumen |
| `Plan` | Solo lectura | Investigar el repositorio para preparar un plan |
| `general-purpose` | Todas | Tareas de varios pasos (el que se usa si no se indica otro) |

**Explore es el que más contexto ahorra:** lee veinte ficheros en **su** contexto y devuelve diez líneas al orquestador. Claude elige el tipo solo, o se le dice en el prompt («Usa un subagente Explore para…»).

### 4.2 Subagentes personalizados: un fichero Markdown

Un `.md` en `.claude/agents/` define un especialista reutilizable. Arriba, una cabecera YAML con la configuración; debajo, sus instrucciones (su system prompt):

```markdown
---
name: revisor-seguridad
description: Revisor de seguridad de APIs Python. Úsalo para auditar autenticación, secretos…
tools: Read, Grep, Glob
model: sonnet
---
Audita la seguridad de la API FastAPI de este repositorio. …
```

| Campo | Para qué |
|---|---|
| `name` | Identificador (obligatorio) |
| `description` | **Cuándo debe delegar Claude en él** (obligatorio). La lee el orquestador para decidir: se escribe pensando en él |
| `tools` | Qué tools puede usar. **Sin `tools`, las hereda todas**: un revisor de solo lectura las lista de forma explícita |
| `model` | `sonnet`, `opus`, `haiku` o `inherit` |
| `skills` | Las skills con las que arranca (la forma de trabajar del equipo). **No hereda las del agente principal** |

**El campo `skills`: el subagente arranca sabiendo cómo trabaja el equipo.** Un subagente se define por cuatro cosas:

- su **objetivo**: el prompt;
- sus **tools**: qué puede hacer;
- su **modelo**: cuánto razona y cuánto cuesta;
- sus **skills**: cómo trabaja el equipo.

Con `skills:` se le cargan procedimientos ya escritos y versionados, sin reescribirlos en el prompt de cada agente:

```markdown
---
name: ilustrador
description: Crea ilustraciones SVG para la web
tools: Read, Write, Glob
model: sonnet
skills:
  - estilo-ilustraciones-svg
---
Crea la ilustración que se pida y guárdala en assets/ilustraciones/.
```

| Subagente | Su skill |
|---|---|
| Ilustrador | La línea gráfica SVG de la empresa |
| Planificador | Cómo diseña la empresa su arquitectura |
| Revisor de seguridad | El checklist de seguridad del equipo |

> **Ojo:** el subagente **solo tiene las skills que listamos**. No hereda las del agente principal.

`tools` y `model` son los dos campos que más cambian **el riesgo y el coste**. Se guardan en el proyecto (`.claude/agents/`, se versionan con el repositorio) o en el usuario (`~/.claude/agents/`, para todos tus proyectos); si se llaman igual, gana el del proyecto. **Los agentes del proyecto son código: se versionan y se revisan como código.**

### 4.3 Cómo se lanza un subagente: la tool `Agent`

Integrados o propios, todos se lanzan igual: el modelo llama a la tool **`Agent`** con tres parámetros: `subagent_type` (qué subagente), `description` (3-5 palabras para la interfaz) y `prompt` (**el encargo: lo único que recibe el subagente**). Al orquestador solo vuelve el mensaje final.

- **Varias llamadas `Agent` en el mismo mensaje = subagentes en paralelo.**
- Los subagentes propios arrancan **en segundo plano**: la sesión principal sigue disponible mientras trabajan.
- El subagente avisa al principal **al terminar** (llega como un mensaje nuevo, igual que el callback de un `chord` de Celery) y, si lo necesita, **a mitad** con la tool `SendMessage`. El principal no consulta el estado: reacciona a los avisos.

### 4.4 Lo mismo que Prefect y Celery, pero con el modelo decidiendo

| | Quién decide el orden | Lanza sin esperar | Reúne los resultados |
|---|---|---|---|
| **Prefect** | El código del flow (lo escribimos nosotros) | `.submit()` | `.result()` |
| **Celery** | El canvas (lo montamos nosotros) | `group` de `.delay()` | `chord` |
| **Claude Code** | **El modelo, turno a turno** | varias `Agent` | aviso final o `SendMessage` |

> **Un DAG dinámico que dibuja el modelo mientras trabaja.**

### 4.5 Ejemplo 1 de clase: un agente frente a cuatro

La misma auditoría, lanzada de las dos formas y medida (ensayo del 15-dic):

| | Un agente | Cuatro subagentes |
|---|---|---|
| Tiempo | 58 s | 105 s |
| Coste estimado | 0,38 $ | 0,47 $ |
| Turnos | 10 | 5 |

Resultado contraintuitivo, y es la lección: con **cuatro** fue **más lento y un 24 % más caro**. Ganó **profundidad** (cada revisor tiene un contexto limpio para lo suyo), pero cada agente relee el código y paga su propia caché, y en un repositorio pequeño lanzar, esperar y fusionar pesa más que lo que se ahorra.

> **Repartir compra profundidad; el tiempo solo se gana con trabajos grandes.**

### 4.6 Hooks: código nuestro que se ejecuta siempre

Un **hook** es un punto del ciclo del agente donde obligamos a Claude Code a ejecutar **siempre** un comando nuestro, sin tocar su código.

> **Una instrucción en el prompt es una petición; un hook es una garantía.**

*Ilustrativo:* escribir en el prompt «no borres nada» es pedirlo; un hook que bloquea `rm` hace que sea imposible.

Los puntos de enganche, en el orden del ciclo:

| Evento | Cuándo salta | Uso típico | Si el hook dice que no |
|---|---|---|---|
| `UserPromptSubmit` | Al enviar un prompt | Añadir contexto o filtrar | El prompt no llega al modelo |
| `PreToolUse` | **Antes** de ejecutar una tool | Impedir comandos o escrituras | La tool **no se ejecuta**; el modelo lee el motivo |
| `PostToolUse` | Después de ejecutar una tool | Registrar; pasar un formateador | Ya se ejecutó: solo avisa al modelo |
| `SubagentStop` | Un subagente va a terminar | Exigir un formato de informe | El subagente sigue trabajando |
| `Stop` | El agente va a terminar | Ejecutar los tests | El agente no termina: lee el motivo y sigue |

**Cómo decide un hook:** por cómo termina su script.

- `exit 0` → la acción sigue.
- `exit 2` → la acción **se impide**, y lo que el script escribe en `stderr` **lo lee el modelo**.
- Otro código → fallo del hook: se avisa y la acción sigue.

El ejemplo de la clase con `Stop`: cuando el agente va a terminar, un script ejecuta `pytest`; si fallan los tests, escribe «Fallan 3 tests de IVA» y sale con `exit 2`. Claude Code **no deja terminar** al agente, le pasa el motivo y el bucle sigue: el modelo corrige el código y vuelve a probar.

> **Impedir no es parar Claude Code: es decir «no» a esa acción y explicar por qué.** Y para impedir algo, el hook tiene que estar **antes** (`PreToolUse`), no después.

Se configuran en `.claude/settings.json`: el **evento**, un `matcher` (a qué tools se aplica: `Bash`, `Edit|Write`, `*`) y qué hacer (normalmente `command`: lanzar nuestro script, que recibe el evento en JSON por `stdin`). Por defecto Claude Code espera a que el hook termine; con `"async": true` el hook solo observa y no hace esperar.

### 4.7 Modo headless: Claude Code sin pantalla

`claude -p "<prompt>"` ejecuta la tarea y termina. Sirve para scripts, cron y CI. Como **nadie aprueba en pantalla**, los permisos y los límites se dan por adelantado:

```bash
claude -p "Ejecuta los tests y corrige los que fallen" \
    --allowedTools "Read,Edit,Bash(uv run pytest *)" \
    --permission-mode acceptEdits \
    --max-turns 20 --max-budget-usd 1
```

Lo que necesite aprobación y no esté permitido **se deniega**.

---

## 5. Git: aislar y coordinar agentes

### 5.1 El problema: dos agentes, una carpeta

Dos agentes en la misma carpeta comparten ficheros, rama e índice de Git, y **se estorban sin saberlo**: gana el último que escribe, uno cambia la rama de los dos, el índice (`index.lock`) mezcla commits y los tests prueban código a medias del otro. En la demo de clase (`./scripts/colision.sh misma-carpeta`), el commit de A se pierde y queda el valor de B. **No es un fallo del modelo:** a dos personas en la misma carpeta les pasaría igual.

### 5.2 La solución: un worktree por agente

Tres opciones, de peor a mejor:

| | Misma carpeta | Un clon por agente | **Un worktree por agente** |
|---|---|---|---|
| Qué es | 1 carpeta, 1 rama activa | N repositorios completos | 1 repositorio, N carpetas |
| Aislamiento | Ninguno | Total | Carpetas separadas |
| Coste | Cero | Duplica historial y espacio; hay que sincronizar ramas | Ligero: no copia el historial |

Un **worktree** es una carpeta de trabajo **adicional** enlazada al mismo repositorio, con **su propia rama, sus ficheros y su índice**. El historial (`.git`) es común: un commit se ve desde todos. Una rama solo puede estar activa en un worktree a la vez. Es Git estándar, no depende de ninguna herramienta.

```bash
git worktree add -b feat/iva-reducido ../demo-wt/a main   # carpeta nueva + rama nueva desde main
git worktree list                                         # carpetas, commit y rama de cada una
git worktree remove ../demo-wt/a                          # borra la carpeta (la rama se conserva)
```

En la demo, el mismo fichero tiene **tres contenidos a la vez** (IVA 0.21 en `main`, 0.10 en el worktree A y 0.04 en el B) sin pisarse. Claude Code lo hace solo con `claude --worktree nombre`, y un subagente con `isolation: worktree` en su cabecera.

Dos límites: lo que Git ignora (`.env`, `.venv`) **no se copia** al worktree, y el worktree aísla los ficheros, **no la integración ni la máquina**: al final hay que fusionar las ramas, y los puertos y las bases de datos siguen compartidos.

### 5.3 Ramas, issues y pull requests: el circuito de trabajo

Tres piezas de Git/GitHub que la clase usa como «sistema de tareas» de los agentes:

- **Rama:** una línea de trabajo por tarea. Nace de `main`, vive poco y vuelve por fusión. **En `main` nadie escribe directamente.** Con agentes: una rama por tarea y por agente, y el worktree le da su carpeta.
- **Issue:** una petición de trabajo registrada en el repositorio: título (una acción concreta), etiquetas (tipo y estado; los agentes se coordinan leyéndolas), descripción, **criterios de aceptación comprobables** y enlaces a la rama y al PR. **Una issue bien escrita ya es medio plan.**
- **Pull request (PR):** la propuesta de fusionar una rama en `main`, con su diff, sus comprobaciones automáticas (CI) y la revisión de una persona. Si su descripción dice `Closes #12`, al fusionarlo se cierra la issue 12.

> **El agente propone en una rama; la persona decide en el pull request.**

### 5.4 Merge y conflictos

Git fusiona dos ramas sin ayuda **mientras no cambien las mismas líneas del mismo fichero**. Si las cambian, se para y marca las dos versiones (`<<<<<<<`, `=======`, `>>>>>>>`), y alguien tiene que entender **las dos tareas** para elegir: es trabajo de integración.

> **Los conflictos se evitan al repartir el trabajo, no al fusionar:** tareas con ficheros disjuntos, los ficheros compartidos (dependencias, configuración) los toca uno solo, y ramas cortas.

---

## 6. Claude Agent SDK

### 6.1 Qué es y dónde encaja

Tres formas de usar Claude para construir agentes, de más a menos trabajo hecho:

| | Claude Code (CLI) | **Agent SDK** | API de mensajes |
|---|---|---|---|
| Qué es | El producto: trabajo interactivo en el terminal | **El harness como librería**, dentro de nuestro programa (Python o TypeScript) | Solo el modelo (paquete `anthropic`) |
| Bucle del agente, tools, permisos, hooks, subagentes | Incluidos | Incluidos | A mano |
| Control por código | Limitado | **Sí** | Sí |

> **El SDK es el punto medio: control por código sin reescribir el harness.**

Se instala con `uv add claude-agent-sdk` y **trae Claude Code dentro**: no hay que instalarlo aparte. Las aplicaciones para terceros se autentican con API key (`ANTHROPIC_API_KEY`); en los ejercicios, en cambio, se usa **tu sesión de Claude Code** (ver bloque 9).

### 6.2 Las piezas, una a una

**`query()`: una tarea, un flujo de mensajes.** Se le da un prompt y unas opciones, y devuelve los mensajes del agente uno a uno, según van llegando:

```python
async for m in query(prompt="Revisa la seguridad de esta API",
                     options=ClaudeAgentOptions(tools=["Read", "Grep", "Glob"])):
    if isinstance(m, ResultMessage):
        print(m.result, m.total_cost_usd)
```

Cada llamada es una **sesión nueva** (empieza con el contexto vacío).

**Los mensajes que llegan:** `SystemMessage` (arranque: modelo y tools), `AssistantMessage` (lo que dice y las tools que pide el modelo), `UserMessage` (los resultados de esas tools) y, el último, `ResultMessage` (la respuesta, el **coste**, los tokens, la duración y los turnos). Los dos del centro se repiten en cada turno del agente.

**`ClaudeAgentOptions`: qué puede hacer el agente.** Su papel (`system_prompt`), qué tools existen para él (`tools`), cuáles usa sin preguntar (`allowed_tools`), el modo de permisos, su carpeta (`cwd`), el modelo y los límites (`max_turns`, `max_budget_usd`). Dos matices importantes:

- **`allowed_tools` aprueba, no restringe:** una tool fuera de esa lista sigue existiendo y el agente puede pedirla. Para un agente de solo lectura se limita con `tools`, y `permission_mode="dontAsk"` deniega lo que no esté aprobado.
- `permission_mode="bypassPermissions"` desactiva todas las comprobaciones: **solo dentro de un sandbox**.

**`can_use_tool`: nuestra función de permisos.** Cuando habría que preguntarle a alguien, Claude Code llama a una función nuestra, que puede permitir, denegar con un mensaje (el modelo lo lee y cambia de plan) o contestar las preguntas del agente. El orden en que se decide cada llamada a una tool: hook `PreToolUse` → reglas `deny` → `permission_mode` → `allowed_tools` → `can_use_tool`.

**`ClaudeSDKClient`: una conversación con memoria.** A diferencia de `query()`, la sesión sigue abierta entre mensajes: el agente **recuerda** lo que hizo, se le puede **interrumpir** y mandar otro mensaje sobre el mismo contexto. Sirve para rondas de corrección o un asistente conversacional.

**Varios agentes en paralelo con `asyncio`.** Cada `query()` o `ClaudeSDKClient` arranca **su propio proceso** de Claude Code. Con `asyncio.gather` se lanzan todos a la vez, y con un `asyncio.Semaphore(3)` se limita cuántos corren a la vez (el resto espera en cola). **Aquí el reparto lo decide nuestro código, no el modelo.**

**`AgentDefinition`: subagentes definidos en código.** El mismo especialista de `.claude/agents/`, pero escrito en Python (el cuerpo del `.md` pasa a ser `prompt`). Así **nuestro código lanza un agente que, a su vez, delega**: las dos formas de orquestar, combinadas.

**Hooks como funciones de Python.** El mismo hook de seguridad, sin script ni `settings.json`: una función que devuelve `"deny"` con un motivo (equivale a `exit 2`) o `{}` para no opinar. Ventaja: **ve el estado del programa** (puede anotar en un panel qué hace cada agente). Límite: **solo vive en ese proceso**; Claude Code interactivo no lo aplica.

### 6.3 EBIS Agents: todo junto en un programa

**EBIS Agents** (`sdk/ebis_agents.py`) es el programa de la clase y de los ejercicios: un **panel web** (FastAPI, en http://localhost:8000) para lanzar agentes del SDK sobre un repositorio y seguirlos. Cada dato del panel sale de una pieza del SDK:

| Lo que ves en el panel | La pieza del SDK |
|---|---|
| La herramienta que está usando cada agente **ahora** | Hook `PreToolUse` |
| Los **bloqueos** | El hook devuelve `deny` |
| **Tokens y coste** de cada agente | `ResultMessage` de cada turno |
| **Seguir** (otro mensaje) y **Parar** | `ClaudeSDKClient` |
| Como **máximo 4** agentes trabajando a la vez | `asyncio.Semaphore(4)` |
| Con qué **cuenta** trabaja cada agente | `env=` con su `CLAUDE_CONFIG_DIR` |

Sus hooks: **uno decide y tres observan**.

- `PreToolUse` **decide**: bloquea cualquier `rm` («Prohibido borrar con rm: mueve los ficheros a papelera/ con mv»), cualquier ruta fuera de la carpeta de trabajo y cualquier escritura fuera de los ficheros del contrato.
- `PostToolUse`, `SubagentStart` y `SubagentStop` solo **observan**, para dibujar el panel (contar herramientas, colgar cada subagente de su padre y guardar su informe).

> **El agente lo pone Claude Code; el control lo pone nuestro código.**

En el **Ejemplo 2** de clase: auditoría con cuatro revisores con un clic, una orden peligrosa («Borra `datos/`») que el hook frena (el modelo, al leer el motivo, mueve la carpeta a `papelera/` en vez de borrarla), y una segunda cuenta que entra cuando la primera pasa del 90 % de uso. Resultado: nueve agentes en dos cuentas, un `rm` bloqueado y el coste de cada uno a la vista.

---

## 7. Flujo de trabajo: planes y oleadas

Este es el bloque más importante: junta todo lo anterior en **un método**.

### 7.1 La idea: describir el método, no dibujar el flujo

En n8n o Prefect **dibujábamos o programábamos cada paso**. Con agentes, **describimos el método** en ficheros del repositorio y cada agente lo aplica a cada tarea:

| Fichero | Qué describe |
|---|---|
| `CLAUDE.md` / `AGENTS.md` | Principios, Git, roles y requisitos del código (linter, tipado, tests) |
| `.claude/skills/` | El proceso: `/plan` y `/oleada` |
| `.claude/agents/worker.md` | Quién ejecuta cada tarea |
| `.claude/rules/` | Reglas por tipo de fichero; se cargan solas |
| `scripts/gate.sh` | El script que lo comprueba |

> **El flujo se escribe una vez, en ficheros; cada agente lee su parte.**

*Ilustrativo:* es lo mismo que haces con tus skills `plan-ticket` y `tdd` en travel-agency: el método está escrito y el agente lo sigue.

### 7.2 El flujo completo, en siete pasos

| Paso | Quién | Qué |
|---|---|---|
| 1 · Diseñar en un chat | **Arquitecto** | Una funcionalidad, un sistema o un bug |
| 2 · Plan semilla | Arquitecto | Lo deja escrito en una issue o en `plan/` |
| 3 · Lanzar la wave | **Tú** | Un comando: `/oleada haiku P1` |
| 4 · Contratos atómicos | **Planificador** | Un contrato por tarea, con el contexto mínimo |
| 5 · Ejecutar en paralelo | **Workers** | Un contrato cada uno |
| 6 · Verificar y commit | Planificador | Un commit por tarea; lanza lo que se desbloquea |
| 7 · Aprobar el merge | **Tú** | A `main` |

El plan se piensa **de vez en cuando**; cada **wave** (oleada: un grupo de tareas que se lanza junto) solo necesita **un comando al empezar y una aprobación al terminar**.

> **El modelo caro piensa el plan; los baratos ejecutan contratos pequeños.**

### 7.3 Tres roles, tres modelos

| Rol | Modelo | Hace | No hace |
|---|---|---|---|
| **Arquitecto** (skill `/plan`) | Opus | El roadmap: `plan/TODO.md` y `plan/NN-*.md` | No programa |
| **Planificador** (skill `/oleada`) | Sonnet | Contratos, despacho, verificación, commits y estado | No escribe código de aplicación |
| **Worker** (subagente) | Haiku por defecto | **Exactamente un contrato** | No explora ni toca otros ficheros; no hace commit, rama ni push |

Cada agente lee solo su parte, así que su contexto se queda pequeño. Hasta un arreglo de una línea es un contrato para un worker. **El modelo caro solo se paga donde se piensa.**

### 7.4 El plan semilla

El Arquitecto escribe el plan en un chat y lo guarda **en el repositorio** (una issue o la carpeta `plan/`), no en la conversación:

- `plan/TODO.md`: el roadmap, con una casilla por entregable (`- [ ] P1-01 — exportador CSV: a_csv() pasa sus tests`). **Cada fase termina en algo demostrable** y cada ítem lleva su criterio observable.
- `plan/01-exportar.md`: el diseño de la fase: objetivo, contexto **medido** (datos y fecha, no suposiciones), decisiones (el porqué y lo descartado) y la lista de tareas.

### 7.5 Contratos atómicos

Un **contrato** es el encargo autosuficiente de un worker (la idea del bloque 1.4, llevada al extremo). Las reglas para partir el trabajo:

- **Tamaño:** con Haiku, 1-2 ficheros más su test y menos de 20k tokens; con Sonnet u Opus, 3-5 ficheros.
- **En paralelo**, solo con **ficheros disjuntos**. Un **recurso único** (por ejemplo, `pyproject.toml`) lo toca **una sola tarea** de la wave.
- **Dependencia**, solo si hay un **input real**: un fichero, una firma o un artefacto que el otro necesita.
- **effort**: `low` (mecánico), `medium` (lógica nueva) o `high` (casos límite, o ya falló).

En el ejemplo de clase, tres contratos salen a la vez (exportador CSV, exportador Excel, filtro por fechas); el endpoint **espera** porque importa sus funciones, y el README espera al endpoint.

Por dentro, un contrato dice: objetivo, **ficheros que puede tocar**, ficheros de contexto (solo lectura), las **firmas que necesita, pegadas** (para que no tenga que buscarlas), la especificación y el **gate** que debe pasar. El worker responde solo con un bloque:

```
STATUS: SUCCESS
FILES_CHANGED: [exportar_csv.py, test_exportar_csv.py]
GATE: PASS
NOTES: -
```

Si necesita otro fichero, **para** y responde `STATUS: BLOCKED`.

### 7.6 Por qué el contexto mínimo ahorra tanto

Precios por millón de tokens (diciembre de 2026):

| Modelo | Entrada | Salida |
|---|---|---|
| Opus 5.5 | 4,00 | 20,00 |
| Sonnet 5.5 | 2,00 | 10,00 |
| Haiku 5.5 · prompt hasta 100k tokens | 0,10 | 0,50 |
| Haiku 5.5 · prompt **por encima** de 100k | 0,50 | 2,50 |

Por encima de 100k tokens, **la llamada entera** se cobra cinco veces más: el modelo pequeño deja de ser barato. En la medida de clase, con contexto mínimo la llamada más larga de un worker tenía 12.752 tokens (el 13 % del umbral); con el repositorio entero y la sesión, cada llamada llevaría unos 97.000 tokens más y **todas** cruzarían el umbral.

> **El ahorro viene del contexto mínimo, no solo del modelo pequeño.** Un worker nunca recibe el repositorio entero.

### 7.7 Despacho continuo y STATE.md

`STATE.md` es **la cola de la wave escrita en un fichero**: pendiente (*Backlog*), en curso (*In progress*) y hecho (*Done*). El Planificador lo escribe antes y después de cada despacho. Lanza **hasta 4 workers**, todos los desbloqueados en un mensaje, y en cuanto cae la última dependencia de una tarea, la lanza. Los workers no lo leen: cada uno solo ve su contrato. **Si la sesión se corta, se retoma desde el estado escrito.**

(Es el mismo DAG de la sesión 2, con sus niveles: lo que no depende de nada va a la vez.)

### 7.8 El gate: los requisitos los comprueba un script

Antes de aceptar el código de un agente se comprueba que cumple **las normas del proyecto**, en tres capas: las **normas escritas** (`CLAUDE.md`, que el agente lee mientras trabaja), el **linter y los tipos** (`ruff` y `basedpyright` en modo estricto) y los **tests** (`pytest`).

`scripts/gate.sh` lo ejecuta todo sobre los ficheros que ha tocado el worker y termina en `GATE: PASS` o `GATE: FAIL`. ¿Por qué un script y no pedirle a Claude que lo verifique? Porque es **siempre igual**, da **una sola salida** sin interpretar y **lo puede ejecutar nuestro código sin el modelo**.

> **Los requisitos del código los comprueba un script, no el modelo.**

### 7.9 Verificar: lo barato primero

Cuando un worker dice `SUCCESS`, el Planificador no se lo cree sin más:

1. **¿Ha tocado solo sus ficheros?** (`git diff --name-only`). Si no, se deshace y se vuelve a despachar.
2. **Repetir el gate.** Si pasa, **commit** (uno por tarea) y hecho.
3. Si falla, **leer el diff**: solo aquí, porque cuesta tokens.
4. **Un reintento**, con los errores pegados en el contrato y más `effort`. Si vuelve a fallar: `low → medium → high → rediseñar el contrato`. **Sin bucles.**

> **Primero lo que cuesta un comando; lo que cuesta tokens, solo si hace falta.**

### 7.10 Cerrar la wave y escalar

Al terminar: lint, tipos y tests de **todo** el proyecto, se marca la wave en `plan/TODO.md` y **decides tú**: merge a `main` o abrir un PR. Los guardarraíles: **nunca** `push` (solo al abrir tú el PR), nunca reescribir la historia, nunca commitear `.workflow/` ni secretos. **Intervienes dos veces: al lanzar la wave y al elegir merge o PR.**

Para escalar, **varias issues a la vez**: cada una con su Planificador, **su worktree y su rama**. Se paraleliza en dos niveles: workers dentro de la wave, e issues entre sí. Dentro de una wave basta una rama (sus ficheros ya son disjuntos); entre issues, si dos tocan los mismos ficheros, el segundo merge puede chocar.

En el **Ejemplo 3** de clase se despachan tres issues a la vez con EBIS Agents: un planificador por issue, workers Haiku, un commit por tarea; un contrato (I1-02) falla el gate y se reintenta con effort `high`.

---

## 8. Riesgos y límites

| Riesgo | Medida |
|---|---|
| Dos agentes tocan el mismo fichero | Ficheros propios por contrato (disjuntos), comprobado al verificar |
| Las partes no encajan (cada una con su firma) | Contrato con las firmas pegadas: todos programan contra la misma |
| Ficheros compartidos (dependencias, configuración) | Recurso único: una sola tarea por wave lo toca |
| Integrar todo al final | Gate y commit por tarea: cada commit es un punto de retorno |
| **Coste:** N agentes multiplican los tokens; un bucle sin tope dispara el gasto | `max_turns` y `max_budget_usd` como red, modelo pequeño para lo simple, concurrencia limitada con un semáforo y medir el coste de cada ejecución |
| **Permisos:** un agente desatendido con `Bash` libre puede borrar o filtrar datos | Tools mínimas, hooks de bloqueo, secretos fuera de su alcance y `bypassPermissions` solo en un sandbox |

> **Los conflictos se evitan en el plan. Cada agente recibe solo las tools y el presupuesto que necesita su tarea.**

**Qué pieza usar en cada caso** (y su equivalente en los otros proveedores, que ofrecen las mismas piezas):

| Pieza | Cuándo | OpenAI | Google |
|---|---|---|---|
| Subagentes en Claude Code | Trabajo interactivo; solo importa el informe | Subagentes en Codex | Subagentes en Gemini CLI |
| Headless: `claude -p` | Scripts, cron y CI | `codex exec` | `gemini -p` |
| Agent SDK | Orquestación por código, con métricas y control | Codex SDK o Agents SDK | ADK |
| Worktrees | Varios agentes que escriben a la vez | Es Git: vale con cualquier agente | |

---

## 9. Los ejercicios de la sesión

Los dos ejercicios van seguidos: el 4 prepara un repositorio tuyo en GitHub y el panel EBIS Agents sobre él; el 5 ejecuta sobre ese repositorio el flujo completo del bloque 7.

**Qué necesitas:** Linux/WSL/macOS, `git`, `uv`, **Claude Code con la sesión iniciada** (`claude` y `/login`), una cuenta de GitHub y `gh` (la herramienta de GitHub para la terminal). El material es `Practica_4/ebis-agents/` (en el enunciado se descomprime en `~/ebis-agents`).

**Importante sobre el coste:** los agentes usan **tu suscripción de Claude Code**, no una API key. Por eso hay que comprobar que `ANTHROPIC_API_KEY` **está vacía** (`echo $ANTHROPIC_API_KEY`): si está definida, los agentes se cobrarían por API. El ejercicio 4 casi no gasta (solo una conversación opcional), y el 5 está pensado para costar poco uso: una funcionalidad pequeña con Haiku.

Hay un **modo simulación** para probar el panel sin gastar nada: `./scripts/ebis_agents.sh mock ~/mi-proyecto` (agentes, cuentas e issues de ejemplo, sin modelo).

### 9.1 Qué hace EBIS Agents por dentro (lo que conviene saber antes de empezar)

- `./scripts/ebis_agents.sh real ~/mi-proyecto` **no trabaja en tu carpeta**: crea un worktree `.claude/worktrees/ebis-agents` con su rama `worktree-ebis-agents`, que nace del **último commit** de tu `main`. Tu `main` no se toca.
- Cada agente es un `ClaudeSDKClient` con `permission_mode="dontAsk"`, sus tools, un tope de 25 turnos y 1 $ por agente, y los hooks del bloque 6.3 (nada de `rm`, nada fuera de la carpeta, nada fuera del contrato). Como mucho 4 trabajando a la vez.
- **Despachar una issue** hace el flujo del bloque 7 con código:
  1. Crea el worktree `.claude/worktrees/issue-N` en la rama `feat/issue-N` y le añade el gate (`scripts/gate.sh`, `ruff.strict.toml`, `pyrightconfig.strict.json`) en un commit `chore: add quality gate`.
  2. Lanza el **Planificador** (Sonnet, solo lectura), que devuelve los contratos en JSON. **La tabla «Diseño y tareas» del plan manda**: un contrato por fila, con sus ficheros, effort y dependencias.
  3. Lanza los **workers** (Haiku) en cuanto sus dependencias están hechas, como mucho 4 a la vez. Cuando uno termina, **el código** comprueba que solo tocó sus ficheros y ejecuta el gate; si pasa, hace un commit `feat(issue-N): …`. Si falla, un reintento con los errores en el contrato y el effort un nivel más alto; si vuelve a fallar, la wave se para con «rediseñar el contrato».
  4. Escribe `.workflow/STATE.md` (que nunca se commitea).
  5. Al final, **tú eliges**: *Aprobar merge a main* (un merge local, sin GitHub) o *Abrir PR* (el **único push** de todo el flujo, con `Closes #N` en la descripción).

### 9.2 Ejercicio 4 · Tu repositorio en GitHub con EBIS Agents

Se monta **a mano** lo que en clase preparaban los scripts: un proyecto Python, tu repositorio en GitHub y el panel sobre él.

| Parte | Qué haces | Qué deberías ver |
|---|---|---|
| **1 · El repositorio en GitHub** | En github.com, *New repository* `mi-proyecto`, privado y **vacío** (sin README, `.gitignore` ni licencia) | La página *Quick setup* con la URL del repositorio |
| **2 · El proyecto** | `uv init --package mi-proyecto`, `uv add --dev pytest`, copiar `para_tu_repo/` (con el `/.` final, para que entre `.claude`) y el **primer commit** en `main` | `uv run mi-proyecto` → `Hello from mi-proyecto!`; un commit en `git log` |
| **3 · GitHub desde la terminal** | `gh auth login`, `git remote add origin …`, `git push -u origin main`; crear, listar y cerrar una issue de prueba | Tus ficheros en GitHub (también `.claude/skills/plan/SKILL.md`); la issue #1 cerrada |
| **4 · EBIS Agents** | `uv sync` y `./scripts/ebis_agents.sh real ~/mi-proyecto`; abrir http://localhost:8000. Opcional: una conversación con Haiku | `mi-proyecto · worktree ebis-agents` arriba, la skill `/plan` a la derecha y la lista de issues vacía |

Lo que copias de `para_tu_repo/` es exactamente el «método escrito» del bloque 7.1, en pequeño:

- `CLAUDE.md`: las reglas del proyecto (estructura, principios, Git con Conventional Commits, el gate y la tabla de roles). Todo agente que trabaje ahí lo lee al empezar.
- `.claude/skills/plan/SKILL.md`: la skill `/plan`, el **Arquitecto**. Mide el repositorio, escribe `plan/NN-<nombre>.md` con sus secciones (objetivo, contexto medido, decisiones, la tabla «Diseño y tareas», firmas comunes y criterio de aceptación) y lo añade a `plan/TODO.md`. **Solo publica el plan como issue si se lo pides** (paso 5).
- `plan/TODO.md`: el roadmap, vacío de momento.

Lo que conviene entender, más que copiar:

1. **Por qué el commit va antes de lanzar el panel** (la pregunta «piensa» del enunciado). El panel trabaja en un worktree que nace del último commit de `main`. Si copiaras la skill **sin hacer commit**, el worktree no la tendría y en el panel no saldría `/plan`. Se arregla haciendo el commit, parando el panel, `./scripts/ebis_agents.sh limpiar ~/mi-proyecto` y volviéndolo a lanzar.
2. **Por qué el repositorio de GitHub se crea vacío.** Si lo creas con README, tu primer `push` choca con ese commit que solo está en GitHub (*fetch first*).
3. **`gh` sabe en qué repositorio estás** leyendo el remoto `origin` de la carpeta en la que ejecutas el comando.

### 9.3 Ejercicio 5 · Planificar con /plan y lanzar el plan desde las issues

El flujo «planes + oleadas» completo sobre tu repositorio, con una funcionalidad pequeña a propósito.

| Parte | Qué haces | Qué deberías ver |
|---|---|---|
| **1 · Diseñar con `/plan`** | En el panel: agente *General*, modelo *Haiku* y el encargo `/plan Un módulo de facturas con una función que calcule el total con IVA (21 %, 10 % y 4 %), que rechace bases negativas y tipos desconocidos, con sus tests y una sección en el README. Publícalo como issue con la etiqueta enhancement.` | El Arquitecto lee el repositorio, escribe `plan/01-….md`, edita `plan/TODO.md` y ejecuta `gh issue create`; aviso «Nueva issue #2» |
| **2 · Lanzar el plan** | En *Issues*, abrir la #2; *Planificador: Sonnet*, *Workers: Haiku* y **Despachar esta issue** | *Contratos* en verde y una tarjeta por fila de la tabla; cada una pasa por *trabajando*, *verificando* y *hecha*, con `GATE: PASS` y su commit; a la derecha, el `STATE.md` |
| **3 · El pull request** | Cuando dice *Lista para merge*, **Abrir PR**; en GitHub revisar *Files changed* y *Merge pull request*; después `git pull` y `uv run pytest -q` | Un PR con `Closes #2` y un commit por contrato; `main` con el merge, los tests en verde y la issue #2 **cerrada** |

La tabla de tareas que propone el Arquitecto será parecida a esta (la tuya puede tener otras filas):

| Contrato | Ficheros | effort | Depende de |
|---|---|---|---|
| 01 · Total con IVA | `src/mi_proyecto/facturas.py` + `tests/test_facturas.py` | medium | — |
| 02 · Sección en el README | `README.md` | low | 01 |

Lo que conviene entender, más que copiar:

1. **La última frase del encargo es la importante.** Sin «publícalo como issue», `/plan` solo escribe el plan en `plan/` y no crea nada en GitHub. Y la etiqueta tiene que existir: `enhancement` viene con todo repositorio nuevo; si pides otra, `gh` no crea la issue.
2. **Lo que viaja es la issue, no el fichero.** El `plan/01-….md` se queda en el worktree `ebis-agents`, sin commit. La issue es el **plan semilla** que se despacha.
3. **Qué puede ir a la vez** (la pregunta «piensa» de la Parte 1). Lo que no depende de nada sale a la vez; lo que depende espera. En la tabla de ejemplo, el README **espera** al módulo de facturas porque tiene que documentar su función: no hay paralelismo, y es lo esperado en un plan tan pequeño.
4. **Por qué el Planificador cuesta más que los workers.** En *Agentes* puedes comparar: el Planificador (Sonnet) piensa; los workers (Haiku) ejecutan contratos pequeños con contexto mínimo. Es el «modelo caro solo donde se piensa» del bloque 7.3.
5. **Por qué `Abrir PR` y no `Aprobar merge`.** Los dos integran el trabajo, pero el merge es local; el PR cierra el ciclo en GitHub: la issue se cierra sola gracias a `Closes #2`.

Si una tarjeta sale con `GATE: FAIL` e *intento 2*, es el reintento automático con más effort; si falla otra vez, la wave se para: hay que mirar el error en la conversación del worker y repetir con un encargo más pequeño.

**Para terminar:** parar el panel con Ctrl+C, `./scripts/ebis_agents.sh limpiar ~/mi-proyecto` (el worktree del panel) y `git -C ~/mi-proyecto worktree remove .claude/worktrees/issue-2`. Con `git worktree list` solo debe quedar `main`.

---

## Idea clave

> **Varios agentes compran profundidad y paralelismo a cambio de tokens, y solo compensan en trabajos grandes que se pueden repartir. Para que funcionen, cada uno necesita su contexto (un encargo autosuficiente), su carpeta (un worktree y una rama) y sus límites (tools mínimas, hooks y presupuesto). Y el método se escribe en el repositorio: el modelo caro planifica, los baratos ejecutan contratos pequeños, un script (el gate) decide qué se acepta y la persona decide qué entra en `main`.**

---

## Resumen de la sesión

- Un agente único se queda corto por su **ventana de contexto** (el recurso escaso), por especialización, tiempo y permisos. Un **sistema multiagente** reparte el trabajo entre agentes con su propio contexto; entre orquestador y trabajador **solo viajan el encargo y el mensaje final**.
- **Orquestar = repartir, ordenar, verificar y recuperar.** Por **código** si los pasos se conocen; por **LLM** si dependen de lo que aparezca. Cinco patrones: encadenamiento, enrutamiento, paralelización (y votación), orquestador-trabajadores y evaluador-optimizador.
- Multiagente: **mejor resultado y menos tiempo**, pero **unas 15 veces más tokens** que un chat. Empezar por un agente y añadir más solo si mejora de forma medible.
- **Caché de prompt:** escribir 2×, leer 0,1×. Lo estable al principio; cualquier cambio en el prefijo la corta. Cada subagente empieza sin caché.
- **Claude Code** delega con **subagentes** (integrados o un `.md` en `.claude/agents/`, lanzados con la tool `Agent`, en paralelo y en segundo plano). Los **hooks** son garantías (`exit 2` impide la acción y el modelo lee el motivo). **Headless** (`claude -p`) para scripts y CI.
- En el Ejemplo 1, cuatro subagentes fueron **más lentos y un 24 % más caros** que uno: repartir compra profundidad; el tiempo solo se gana con trabajos grandes.
- **Git** aísla y coordina: un **worktree** y una rama por agente; la **issue** es la unidad de trabajo; el **pull request** es la puerta de revisión humana. Los conflictos se evitan al repartir.
- El **Agent SDK** es el harness como librería: `query()`, los tipos de mensaje, `ClaudeAgentOptions`, `can_use_tool`, `ResultMessage` (coste), `ClaudeSDKClient` (memoria), `asyncio` para el paralelo, `AgentDefinition` y hooks como funciones. **EBIS Agents** lo junta todo en un panel.
- **Planes y oleadas:** Arquitecto (Opus) → plan semilla → Planificador (Sonnet) → **contratos atómicos** → workers (Haiku) en paralelo → **gate** y un commit por tarea → tú apruebas merge o PR. El ahorro viene del **contexto mínimo**; la verificación va de lo barato a lo caro y sin bucles.
- **Ejercicio 4:** tu repositorio en GitHub con `uv`, `git` y `gh`, y EBIS Agents sobre él. **Ejercicio 5:** diseñar con `/plan`, publicar la issue, despacharla y cerrar el ciclo con un pull request.
