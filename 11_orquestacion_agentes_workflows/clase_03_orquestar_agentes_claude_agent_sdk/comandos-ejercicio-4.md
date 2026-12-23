# Ejercicio 4 · Comandos, en orden

Chuleta para hacer el Ejercicio 4: tu repositorio en GitHub con EBIS Agents. Los pasos y los resultados esperados salen de `Practica_4/4_repositorio_ebis_agents.pdf`. Cada bloque lleva su `cd`, así que se puede pegar entero en la terminal (zsh acepta los comentarios `#`).

Este ejercicio **casi no gasta uso de tu suscripción**. Solo llama al modelo la conversación opcional del final (Parte 4.2). El resto es montar a mano lo que en clase preparaban los scripts:

1. un proyecto Python;
2. su repositorio en GitHub;
3. git y gh desde la terminal;
4. el panel EBIS Agents trabajando sobre ese repositorio.

## Dos cambios respecto al enunciado

**1. El nombre del proyecto.** El enunciado lo llama `mi-proyecto`. Aquí la carpeta y el repositorio de GitHub se llaman **`ebis-orquestacion-ejercicio-4-repo-agentes`**, un nombre que dice de dónde viene. El **paquete Python** sigue llamándose `mi-proyecto` (código en `src/mi_proyecto/`). Así funcionan tal cual los comandos de los PDF de los ejercicios 4 y 5:

- `uv run mi-proyecto`;
- `src/mi_proyecto/facturas.py`.

| Dónde | Nombre |
|---|---|
| Carpeta | `~/ebis-orquestacion-ejercicio-4-repo-agentes` |
| GitHub | https://github.com/mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes (privado) |
| Paquete Python | `mi-proyecto` · `src/mi_proyecto/` |

**2. Dónde está cada cosa.** El enunciado descomprime el material en `~/ebis-agents`. Aquí ya está dentro del máster, en `~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents`. Donde el PDF pone `~/ebis-agents`, aquí va esa ruta.

**¿Y el repositorio del máster?** El máster (`~/ebis`) ya está en GitHub, y por eso el proyecto nuevo va **fuera** de esa carpeta:

```
~/ebis/                                        → repositorio del máster (ai-master)
~/ebis-orquestacion-ejercicio-4-repo-agentes/  → repositorio aparte, con su .git y su GitHub
```

- **Son dos repositorios independientes.** Lo de uno no sale en el `git status` del otro, y cada uno tiene su `origin`.
- **El worktree del panel** vive dentro del proyecto nuevo, en `.claude/worktrees/ebis-agents`. El script lo añade a `.git/info/exclude`, así que tampoco ensucia ese repositorio.
- **En el máster solo aparece esta chuleta.** El `.venv` que crea `uv sync` en `Practica_4/ebis-agents` lleva dentro su propio `.gitignore`.

Meterlo dentro de `~/ebis` sería un repositorio dentro de otro. Habría que añadirlo al `.gitignore` del máster o hacerlo submódulo, así que fuera es más limpio.

---

## 0. El entorno

Lo que pide el enunciado:

- git;
- uv;
- Claude Code con la sesión iniciada (`claude`, después `/login`);
- gh;
- **ninguna API key en el entorno**. Si hubiera una, los agentes se cobrarían por API y no a tu suscripción.

```bash
# versiones de lo que hace falta
git --version
uv --version
claude --version
gh --version

# tiene que salir vacío; si no, unset ANTHROPIC_API_KEY (y quitarla de ~/.zshrc)
echo $ANTHROPIC_API_KEY

# ¿tiene gh sesión en GitHub?
gh auth status

# ¿quién ocupa el puerto 8000 que usará el panel?
ss -ltnp | grep ':8000'
docker ps --format '{{.Names}}\t{{.Ports}}' | grep 8000
```

**En mi máquina (23-12-2026):**

- Herramientas: git 2.53.0, uv 0.11.27, Claude Code 2.1.319 (con login) y gh 2.106.1.
- `ANTHROPIC_API_KEY` vacía.
- gh ya tenía sesión: `Logged in to github.com account mario1velasco`, protocolo https. La Parte 3.1 no hizo falta.
- **El puerto 8000 estaba ocupado** por el contenedor `ebis-s2-api-1`, del entorno de la sesión 2 (Prefect + Celery), que seguía en marcha. Lo paré antes de lanzar el panel (Parte 4).

---

## Parte 1 · El repositorio en GitHub

En el enunciado se hace **en la web**:

1. En github.com, pulsa **+** y **New repository**.
2. Rellena el formulario:
   - **Repository name:** `ebis-orquestacion-ejercicio-4-repo-agentes`
   - **Private**
   - **Sin README, sin .gitignore y sin licencia**
3. Pulsa **Create repository**.

**Por qué vacío:** si GitHub crea un README, ese commit solo existe allí. Tu primer `push` chocaría con él (*fetch first*).

Como gh ya tenía sesión, lo hicimos **desde la terminal**. El resultado es el mismo: un repositorio privado y vacío.

```bash
# comprobar que no existe (debe decir «Could not resolve to a Repository»)
gh repo view mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes

# crearlo privado y vacío (no sube nada todavía)
gh repo create ebis-orquestacion-ejercicio-4-repo-agentes --private
```

**En mi máquina (23-12-2026):** gh respondió con la dirección https://github.com/mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes.

---

## Parte 2 · El proyecto en tu ordenador

**1. Crear el proyecto con uv.** `--name mi-proyecto` separa el nombre del paquete del de la carpeta:

```bash
cd ~
uv init --package --name mi-proyecto ebis-orquestacion-ejercicio-4-repo-agentes
cd ebis-orquestacion-ejercicio-4-repo-agentes
ls -a

# pytest como dependencia de desarrollo: los tests los ejecutará el gate en el Ejercicio 5
uv add --dev pytest

# debe decir: Hello from mi-proyecto!
uv run mi-proyecto
```

`uv init` crea:

- `pyproject.toml`
- `README.md`
- `.python-version`
- `.gitignore`
- el código en `src/mi_proyecto/`

También crea un **repositorio git local, todavía sin commits**. Con `--package`, el código es un paquete que los tests pueden importar (`from mi_proyecto import …`).

> **Cómo lo hicimos en realidad.** Primero lo creé como `~/mi-proyecto`, igual que el enunciado, y después renombré la carpeta. El resultado es el mismo que con el `--name` de arriba:
>
> ```bash
> mv ~/mi-proyecto ~/ebis-orquestacion-ejercicio-4-repo-agentes
> cd ~/ebis-orquestacion-ejercicio-4-repo-agentes
> rm -rf .venv && uv sync      # el .venv guarda rutas absolutas: se regenera
> ```

**2. Copiar los ficheros para los agentes.**

```bash
cd ~/ebis-orquestacion-ejercicio-4-repo-agentes

# el «/.» final copia también la carpeta oculta .claude
cp -r ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents/para_tu_repo/. .
```

| Fichero | Qué es |
|---|---|
| `CLAUDE.md` | Las reglas del proyecto: estructura, principios, Git con Conventional Commits, el gate y la tabla de roles. Todo agente que trabaje aquí lo lee al empezar |
| `.claude/skills/plan/SKILL.md` | La skill `/plan`, el **Arquitecto**. Diseña una funcionalidad y la deja escrita en `plan/`. En su paso 5, **solo publica el plan como issue si se lo pides** |
| `plan/TODO.md` | El roadmap, vacío de momento |

**3. El primer commit.**

```bash
cd ~/ebis-orquestacion-ejercicio-4-repo-agentes

# solo la primera vez (en mi máquina ya estaba)
git config --global user.name   # debe salir tu nombre

# todo en rojo: ficheros sin seguimiento
git status

# prepara todos los ficheros para el commit
git add -A
git commit -m "Primer commit: proyecto uv y skill /plan"

# la rama principal se llama main
git branch -M main
git log --oneline

# qué ficheros entran en el commit
git ls-files
```

El commit **todavía está solo en tu ordenador**: GitHub no sabe nada de él.

**En mi máquina (23-12-2026):**

- `uv add --dev pytest` instaló pytest 9.2.0.
- `uv run mi-proyecto` respondió `Hello from mi-proyecto!`, también después de renombrar la carpeta.
- `git log --oneline` muestra un único commit: `14a36e1 Primer commit: proyecto uv y skill /plan`, en `main`.
- Ficheros del commit:
  - `.claude/skills/plan/SKILL.md`
  - `.gitignore`
  - `.python-version`
  - `CLAUDE.md`
  - `README.md`
  - `plan/TODO.md`
  - `pyproject.toml`
  - `src/mi_proyecto/__init__.py`
  - `uv.lock`

> **Aviso que puede salir:** `warning: VIRTUAL_ENV=…/travel-agency/.venv does not match the project environment path .venv`. Sale porque la terminal tenía activado el entorno virtual de otro proyecto. No pasa nada: uv lo ignora y usa el `.venv` del proyecto. Para que no salga, ejecuta `deactivate` antes.

---

## Parte 3 · GitHub desde la terminal con gh

**1. Iniciar sesión con gh.**

```bash
# si ya dice «Logged in to github.com account <tu-usuario>», sáltate el login
gh auth status

# si no hay sesión
gh auth login
```

`gh auth login` hace cuatro preguntas:

| Pregunta | Respuesta |
|---|---|
| Where do you use GitHub? | GitHub.com |
| Preferred protocol for Git operations? | HTTPS |
| Authenticate Git with your GitHub credentials? | Yes (así `git push` usa esta misma sesión) |
| How would you like to authenticate? | Login with a web browser |

Copia el código de 8 caracteres, abre https://github.com/login/device, pégalo y pulsa **Authorize**.

**2. Subir el repositorio.**

```bash
cd ~/ebis-orquestacion-ejercicio-4-repo-agentes
git remote add origin https://github.com/mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes.git
git push -u origin main

# a dónde apunta origin y si main está al día con GitHub («## main...origin/main»)
git remote -v
git status -sb
```

`origin` es el nombre del remoto, la copia en GitHub. `-u` enlaza `main` con `origin/main`; a partir de ahí basta con `git push`. Recarga la página del repositorio: deben aparecer tus ficheros, también `.claude/skills/plan/SKILL.md`.

Para ver desde la terminal qué ficheros hay en GitHub:

```bash
gh api 'repos/mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes/git/trees/main?recursive=1' -q '.tree[] | select(.type=="blob") | .path'
```

> En zsh la dirección va **entre comillas**. Si no, el `?` se toma como comodín y sale `no matches found`.

**3. Cuatro comandos de gh.** gh trabaja sobre el repositorio de la carpeta en la que estás: lo averigua leyendo el remoto `origin`.

```bash
cd ~/ebis-orquestacion-ejercicio-4-repo-agentes

# el repositorio y su README, en la terminal
gh repo view

# lo mismo, en el navegador
gh repo view --web

gh issue create --title "Probar gh" --body "Mi primera issue desde la terminal"

# debe salir: #1 Probar gh
gh issue list

gh issue close 1

# todas, también las cerradas
gh issue list --state all
```

Una **issue** es una tarea o un problema apuntado en el repositorio. En el Ejercicio 5 serán los planes que despacha EBIS Agents. La #1 queda cerrada, y EBIS Agents solo muestra las abiertas.

**En mi máquina (23-12-2026):**

- `git push` subió `main`: `* [new branch] main -> main` y `branch 'main' set up to track 'origin/main'`.
- `gh repo view` muestra `mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes`, privado, sin descripción. El README que crea uv está vacío, así que no enseña nada más.
- En GitHub están los **9 ficheros** del commit, con `.claude/skills/plan/SKILL.md`.
- La issue: `gh issue create` devolvió `…/issues/1`; `gh issue list` mostró `1 OPEN Probar gh`; `gh issue close 1` respondió `✓ Closed issue … #1 (Probar gh)`; con `--state all` sale `1 CLOSED Probar gh`.

---

## Parte 4 · EBIS Agents sobre tu repositorio

**1. Instalar y lanzar.**

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents

# claude-agent-sdk, fastapi y uvicorn
uv sync
```

Antes de lanzar, deja libre el puerto 8000. Si sigue en marcha el entorno de la sesión 2, páralo sin borrar sus datos (se recupera con `docker compose start`):

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines
docker compose stop

# todos en «exited» y el puerto libre (debe salir 0)
docker compose ps -a --format '{{.Service}}\t{{.State}}'
ss -ltn | grep -c ':8000\b'
```

Lanzar el panel en modo real sobre tu repositorio. Se queda en primer plano; se para con **Ctrl+C**:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents
./scripts/ebis_agents.sh real ~/ebis-orquestacion-ejercicio-4-repo-agentes

# si prefieres no parar la sesión 2: otro puerto (y abrir http://localhost:8010)
# ./scripts/ebis_agents.sh real ~/ebis-orquestacion-ejercicio-4-repo-agentes --puerto 8010
```

Salen tres líneas:

- el repositorio (rama `main`);
- el worktree, `.claude/worktrees/ebis-agents`, en la rama `worktree-ebis-agents`;
- `Panel: http://localhost:8000`.

Abre **http://localhost:8000** en el navegador y fíjate en tres cosas:

- **Arriba, `ebis-orquestacion-ejercicio-4-repo-agentes · worktree ebis-agents`.** Los agentes no trabajan en tu carpeta, sino en un worktree con su propia rama. Tu `main` no se toca.
- **Skills del repositorio: `/plan`.** EBIS Agents la lee de `.claude/skills/` **del worktree**, y el worktree nace de tu último commit de `main`. Por eso había que hacer el commit antes de lanzar el panel.
- **Issues, en la barra lateral, sin punto naranja**, porque gh tiene sesión. La lista está vacía: la #1 está cerrada.

Lo mismo, comprobado desde otra terminal:

```bash
# el panel responde (debe salir 200)
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/

# repositorio, carpeta de trabajo, modo, skills y cuentas que ve el panel
curl -s localhost:8000/api/estado | python3 -c '
import json, sys
s = json.load(sys.stdin)
print("repo    =", s["repo"])
print("carpeta =", s["carpeta"])
print("mock    =", s["mock"])
print("skills  =", ["/" + k["nombre"] for k in s["skills"]])
print("cuentas =", [c["nombre"] for c in s["cuentas"]])
print("roles   =", [r["nombre"] for r in s["roles"]])
'

# ¿tiene sesión en GitHub y qué issues abiertas ve? (github.ok = true, issues = [])
curl -s localhost:8000/api/issues

# los dos worktrees: tu carpeta (main) y el del panel (worktree-ebis-agents)
cd ~/ebis-orquestacion-ejercicio-4-repo-agentes
git worktree list
ls .claude/worktrees/ebis-agents/.claude/skills
```

**En mi máquina (23-12-2026):**

- `uv sync` instaló las dependencias en el `.venv` de `ebis-agents`. El script ya tenía permiso de ejecución.
- `docker compose stop` dejó los 9 contenedores de la sesión 2 en `exited` y el 8000 libre.
- El script imprimió:
  - `Repositorio: /home/mario/ebis-orquestacion-ejercicio-4-repo-agentes (rama main)`
  - `Worktree: …/.claude/worktrees/ebis-agents (rama worktree-ebis-agents)`
- El panel respondió **200** en http://localhost:8000.
- `/api/estado` devolvió:
  - `repo = ebis-orquestacion-ejercicio-4-repo-agentes` y `mock = False` (modo real);
  - `carpeta` = el worktree, no tu carpeta;
  - la skill **`/plan`** con su descripción («… Rol Arquitecto.»);
  - modelo por defecto `sonnet` y concurrencia 4;
  - cuentas `Personal`, `Trabajo` y `API EBIS`;
  - roles `Seguridad`, `Tests`, `Rendimiento`, `Documentación` y `General`;
  - 0 ejecuciones.
- `/api/issues` devolvió `"github":{"ok":true,…}` y `"issues":[]`: gh tiene sesión y no hay issues abiertas.
- `git worktree list` muestra dos entradas, las dos en `14a36e1`: `[main]` y `[worktree-ebis-agents]`. Dentro del worktree está `.claude/skills/plan`.
- `git status` del proyecto sigue limpio: el worktree no aparece.

**Piensa:** ¿qué pasaría si copiaras la skill después de lanzar el panel, sin hacer commit? El worktree no la tendría y en el panel no saldría `/plan`. Se arregla así:

1. hacer el commit;
2. parar el panel;
3. `./scripts/ebis_agents.sh limpiar ~/ebis-orquestacion-ejercicio-4-repo-agentes`;
4. lanzarlo otra vez.

**2. Una primera conversación (opcional, esta sí gasta).** En *Nueva conversación*, deja el agente **General**, elige el modelo **Haiku** y escribe:

```
Resume qué hay en este repositorio y para qué sirve cada fichero.
```

Verás sus llamadas a herramientas (`Glob`, `Read`) y, al final, la respuesta. A la derecha salen los tokens y el coste de la conversación. Usa la cuenta **Personal**, que es tu suscripción.

> **Probar sin gastar nada:** `./scripts/ebis_agents.sh mock ~/ebis-orquestacion-ejercicio-4-repo-agentes` arranca el panel en simulación, con las issues de ejemplo de la sesión.

---

## Extra · Usar una API key (la de la universidad) en vez de la suscripción

El enunciado usa la suscripción. Esto es para gastar de una **API key de Anthropic**, como la que da la universidad.

**De dónde coge la clave el panel.** No tiene un sitio propio para ella: cada agente es Claude Code, lanzado por el Claude Agent SDK, y Claude Code mira la variable de entorno `ANTHROPIC_API_KEY` de la terminal desde la que lanzas el panel.

- **Vacía o sin definir:** usa tu `/login` (`~/.claude/.credentials.json`) y gasta de la suscripción. En el panel, la cuenta Personal dice `Suscripción Pro`.
- **Con valor:** usa esa clave y se cobra por API. La cuenta Personal dice `API key (ANTHROPIC_API_KEY)`.

El panel **no lee ningún `.env` por sí mismo** (en `sdk/ebis_agents.py` no hay `dotenv`). Por eso la clave se guarda en un `.env` y se carga al lanzarlo.

**1. El `.env`.** Ya está creado en `Practica_4/ebis-agents/.env`, copiado de `.env.example`, con la variable vacía. Solo lo puede leer tu usuario (`chmod 600`) y Git lo ignora (regla `.env` del `.gitignore` del máster). Ábrelo y pega la clave detrás del `=`, sin comillas ni espacios:

```
ANTHROPIC_API_KEY=sk-ant-...
```

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents

# ¿tiene valor? (dice cuántos caracteres, nunca la clave)
grep -m1 '^ANTHROPIC_API_KEY=' .env | cut -d= -f2- | tr -d '\n' | wc -c

# debe salir «.gitignore:5:.env  …/.env»: Git no lo subirá
git check-ignore -v .env
```

En el `.env` también están `ANTHROPIC_API_KEY_2` y `ANTHROPIC_API_KEY_3`, otras dos claves de reserva. Claude Code **solo mira `ANTHROPIC_API_KEY`**. Para usar otra, cambia cuál va en esa línea.

**2. Comprobar que la clave vale, sin gastar.** Pedir la lista de modelos a la API no consume tokens:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents
K="$(grep -m1 '^ANTHROPIC_API_KEY=' .env | cut -d= -f2- | tr -d "\"' \r")"
curl -s -o /dev/null -w "HTTP %{http_code}\n" https://api.anthropic.com/v1/models -H "x-api-key: $K" -H "anthropic-version: 2023-06-01"
unset K
# HTTP 200 = la clave vale; 401 = clave mal copiada o revocada
```

**3. Lanzar el panel con la clave.** Entre paréntesis va una **subshell**: la variable solo existe para el panel y desaparece al pararlo. Tu terminal y el resto de Claude Code (también el chat del editor) siguen con la suscripción. Del `.env` se carga **solo** `ANTHROPIC_API_KEY`; las de reserva no llegan al panel.

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents
( export ANTHROPIC_API_KEY="$(grep -m1 '^ANTHROPIC_API_KEY=' .env | cut -d= -f2- | tr -d "\"' \r")"
  ./scripts/ebis_agents.sh real ~/ebis-orquestacion-ejercicio-4-repo-agentes )
```

El script avisa «ANTHROPIC_API_KEY está definida; los agentes se cobrarán por API»: es lo que queremos. Si el puerto 8000 está ocupado, para antes el otro panel o la sesión 2.

**4. Comprobar con qué se autentica**, desde otra terminal:

```bash
# «API key (ANTHROPIC_API_KEY)» = usa la clave; «Suscripción Pro» = la suscripción
curl -s localhost:8000/api/estado | python3 -c 'import json,sys; print(json.load(sys.stdin)["cuentas"][0]["detalle"])'
```

> **Ojo: la tarjeta cambia al arrancar el primer agente.** El panel solo pregunta a Claude Code con qué se ha autenticado cuando abre una sesión (`leer_cuenta`, dentro de `ejecutar`). Hasta entonces dice «Tu sesión de Claude Code», haya clave o no. Lánzale una conversación corta con Haiku y vuelve a mirar.

**En mi máquina (23-12-2026):**

- En el `.env` están `ANTHROPIC_API_KEY`, `ANTHROPIC_API_KEY_2` y `ANTHROPIC_API_KEY_3`, las tres con valor. En `.env.example` solo están los nombres, vacíos.
- La API respondió **HTTP 200** con la primera clave y lista sus modelos (Haiku, Sonnet, Opus y Fable).
- Relancé el panel cargando solo esa clave. El script avisó «ANTHROPIC_API_KEY está definida; los agentes se cobrarán por API».
- El proceso del panel tiene `ANTHROPIC_API_KEY` y no tiene las `_2` ni `_3`.
- Antes de lanzar ningún agente, la tarjeta Personal decía «Tu sesión de Claude Code».
- Después de dos conversaciones cortas («hola», con Sonnet), `/api/estado` dice **`API key (ANTHROPIC_API_KEY)`**. En el panel, *Este agente → Cuenta* muestra «Personal · API key (ANTHROPIC…», cortado por el ancho.
- Coste de esas dos conversaciones: 0,024 $ (7.077 tokens) y 0,04 $, cobrados a la clave de la universidad.

> **«Personal» no quiere decir «suscripción».** Es el nombre fijo que el panel da a su única cuenta real: la de Claude Code en esta máquina (`CUENTAS["personal"]` en `ebis_agents.py`). Lo que va detrás del punto dice con qué se ha autenticado esa cuenta: `Suscripción Pro` sin clave y `API key (ANTHROPIC_API_KEY)` con ella. «Trabajo» y «API EBIS» son de demostración y no se usan en modo real.

**Ten en cuenta:**

- **Cada ejecución tiene un tope de 1 $** (`max_budget_usd = 1.00` en `opciones_de`). En el Ejercicio 5 trabajan varios agentes a la vez, cada uno con su tope.
- **Las barras de uso del panel** (ventanas de 5 h y 7 días) son de la suscripción. Con API key el gasto real se ve en la consola de Anthropic de la universidad.
- **No pongas la clave en `~/.zshrc`.** Si lo haces, todo Claude Code pasaría a cobrar a la universidad.
- **Para volver a la suscripción**, lanza el panel sin cargar el `.env`, como en la Parte 4, o deja la variable vacía.

---

## Comprobación guiada

| Prueba | Resultado esperado | En mi máquina (23-12-2026) |
|---|---|---|
| `uv run mi-proyecto` | `Hello from mi-proyecto!` | ✓ |
| `git log --oneline` | Un commit, «Primer commit: proyecto uv y skill /plan», en `main` | ✓ `14a36e1` |
| `gh auth status` | `Logged in to github.com account <tu-usuario>` | ✓ mario1velasco |
| Página del repositorio | Tus ficheros en GitHub, también `.claude/skills/plan/SKILL.md` | ✓ 9 ficheros |
| `gh issue list --state all` | `#1 Probar gh`, cerrada | ✓ |
| http://localhost:8000 | El repositorio · worktree ebis-agents y la skill `/plan` | ✓ |

---

## Para terminar

Para el panel con **Ctrl+C**. **No borres nada:** el Ejercicio 5 empieza con este repositorio y este panel.

Para volver a la sesión 2 más adelante:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines
docker compose start
```

---

## Si algo falla

| Síntoma | Arreglo |
|---|---|
| `git push` pide usuario y contraseña | git no usa la sesión de gh: `gh auth setup-git` y repite el push |
| `remote origin already exists` | Ya habías añadido el remoto: `git remote set-url origin <url>` |
| El push se rechaza (*fetch first*) | Creaste el repositorio con README: `git pull --rebase origin main` y repite el push |
| En el panel no sale `/plan` | La skill no estaba en el commit: haz el commit, para el panel, `./scripts/ebis_agents.sh limpiar ~/ebis-orquestacion-ejercicio-4-repo-agentes` y vuelve a lanzarlo |
| Aviso «ANTHROPIC_API_KEY está definida» | `unset ANTHROPIC_API_KEY` y vuelve a lanzar el panel |
| Issues: «No hay sesión iniciada en GitHub» | `gh auth login` y **Reintentar** en el panel |
| `Permission denied` al lanzar `ebis_agents.sh` | `chmod +x scripts/ebis_agents.sh` |
| El puerto 8000 está ocupado | Para lo que lo ocupa (en mi máquina, la sesión 2: `docker compose stop`) o añade `--puerto 8010` al final |
| `gh api …?recursive=1` da `no matches found` | Es zsh tomando el `?` como comodín: pon la dirección entre comillas |
