#!/usr/bin/env python3
"""ebis_agents.py · EBIS Agents: un panel web para orquestar agentes con el Claude Agent SDK.

Qué enseña, en este orden:
  1. ClaudeSDKClient abre una sesión por agente: se puede parar (interrupt) y
     continuar con otro mensaje sobre el mismo contexto. ResultMessage trae el coste.
  2. Hooks como funciones de Python (PreToolUse y PostToolUse):
     - el panel ve cada herramienta en cuanto el agente la pide (monitorizar);
     - un control de seguridad impide cualquier `rm` (decidir).
  3. Un semáforo de asyncio: como mucho N agentes trabajando a la vez.
  4. Subagentes: los hooks SubagentStart y SubagentStop, y el agent_id que traen
     los hooks de herramientas, cuelgan cada subagente de su agente principal.
  5. Una issue como una wave del flujo «planes + oleadas» (reglas/): el Planificador
     escribe los contratos, los workers los ejecutan con despacho continuo (máx. 4)
     y el código verifica cada uno (ficheros + gate) y hace un commit por tarea.

La carpeta de trabajo es obligatoria: los agentes no leen ni escriben fuera de --repo.

Uso (desde ebis-agentes/; lo normal es ./scripts/ebis_agents.sh, que crea un worktree):
    uv run sdk/ebis_agents.py --repo ../ebis-repo --mock      simulación: sin modelo ni red
    uv run sdk/ebis_agents.py --repo ../ebis-repo             agentes reales sobre ../ebis-repo/
    uv run sdk/ebis_agents.py --repo ../ebis-repo --mock --concurrencia 2
Después, abrir http://localhost:8000
"""
import argparse
import asyncio
import itertools
import json
import random
import re
import subprocess
import time
import unicodedata
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from graphlib import TopologicalSorter
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# ---------------------------------------------------------------- 1. Roles: qué sabe hacer cada agente
SOLO_LECTURA = ["Read", "Grep", "Glob"]
ROLES = {
    "revisor-seguridad": ("Revisa la seguridad: autenticación, secretos, validación de entradas y borrados.", SOLO_LECTURA),
    "revisor-tests": ("Revisa los tests: qué rutas y reglas de negocio quedan sin cubrir.", SOLO_LECTURA),
    "revisor-rendimiento": ("Revisa el rendimiento: consultas a SQLite, índices y paginación.", SOLO_LECTURA),
    "revisor-docs": ("Revisa la documentación: README y docstrings frente al código.", SOLO_LECTURA),
    "general": ("Resuelve la tarea que te pidan sobre este repositorio. Si te piden explorar o investigar, "
                "delega en subagentes Explore. Puedes usar las skills del repositorio (.claude/skills/): si el "
                "mensaje empieza por /nombre, es esa skill (por ejemplo /plan, el Arquitecto).",
                SOLO_LECTURA + ["Bash", "Write", "Edit", "Agent", "Skill"]),
    # Estos dos los lanza el panel al trabajar una issue (sección 8), no aparecen en el desplegable de agentes.
    # Son los roles de reglas/: el Planificador (/oleada) y el subagente worker.
    "planificador": ("Eres el Planificador. La issue es el plan semilla del Arquitecto. Si trae la tabla «Diseño y "
                     "tareas», escribe exactamente un contrato por fila, en ese orden y con sus ficheros, effort y "
                     "dependencias: no rediseñas. Tu trabajo es leer el código solo para pegar en cada contrato las firmas, "
                     "imports y patrones que necesita, y escribir su especificación verificable y sus tests. Si la issue "
                     "no trae tabla, diseñas tú los contratos: con haiku, 1-2 ficheros más su test y menos de 20k tokens "
                     "de contexto; los que van a la vez, con ficheros disjuntos; un recurso único (pyproject.toml) lo toca "
                     "un solo contrato; dependencia solo si hay un input real; effort low (mecánico), medium (lógica nueva "
                     "con spec y tests) o high (casos límite). Cada contrato es autosuficiente. No modificas nada.",
                     SOLO_LECTURA),
    "worker": ("Ejecutas un contrato y nada más. Lee tu contrato y solo los ficheros que lista; no explores el "
               "repositorio. Implementa la especificación tocando solo los ficheros permitidos. Ejecuta su gate; si "
               "falla, arregla la causa y repítelo: nunca noqa, type: ignore ni casts, y nunca debilites un test. Si "
               "necesitas un fichero que no está en la lista, para y responde BLOCKED. No hagas commit, stash, rama ni "
               "push. Responde solo con el bloque:\nSTATUS: SUCCESS | BLOCKED\nFILES_CHANGED: [rutas]\n"
               "GATE: PASS | FAIL (última línea de la salida)\nNOTES: <una línea>",
               ["Read", "Edit", "Write", "Bash", "Grep", "Glob"]),
}
MODELOS = {"planificador": "sonnet", "worker": "haiku"}                    # el resto, el de --modelo
INTERNOS = {"planificador", "worker"}
NOMBRES = {"revisor-seguridad": "Seguridad", "revisor-tests": "Tests", "revisor-rendimiento": "Rendimiento",
           "revisor-docs": "Documentación", "general": "General", "planificador": "Planificador", "worker": "Worker"}
AUDITORIA = {                       # lo que le pedimos a cada revisor en «Auditoría del repositorio»
    "revisor-seguridad": "Revisa la seguridad del repositorio: autenticación, secretos y validación de entradas.",
    "revisor-tests": "¿Qué rutas y reglas de negocio se quedan sin tests?",
    "revisor-rendimiento": "Revisa las consultas a SQLite: índices, paginación y consultas repetidas.",
    "revisor-docs": "Comprueba que el README y los docstrings dicen lo mismo que el código.",
}
FORMATO = "Responde en español, en un máximo de 5 puntos, cada uno con fichero:línea."


# ---------------------------------------------------------------- 1b. Cuentas: cada agente arranca Claude Code con una
# «Personal» es la real: la sesión de Claude Code de esta máquina (la de tu /login), sin tocar el entorno.
# «Trabajo» y «API EBIS» son de demostración: en el panel salen desactivadas y solo la rotación de --mock las usa.
# Para una segunda cuenta de verdad: env={"CLAUDE_CONFIG_DIR": "~/.claude-trabajo"} y /login una vez en esa carpeta.
CUENTAS = {
    "personal": {"nombre": "Personal", "detalle": "Tu sesión de Claude Code", "color": "#7A5BA6", "tipo": "suscripcion",
                 "env": {}, "real": True, "uso": None, "limite_mock": 250_000},
    "trabajo": {"nombre": "Trabajo", "detalle": "Suscripción Team", "color": "#3298B3", "tipo": "suscripcion",
                "env": {}, "real": False, "uso": 0.34, "limite_mock": 600_000},
    "api": {"nombre": "API EBIS", "detalle": "API key · pago por uso", "color": "#2E9E6B", "tipo": "api",
            "env": {}, "real": False, "uso": None, "limite_mock": None},
}
LIMITE_ROTACION = 0.90              # al pasar del 90 % de la ventana de 5 h, los nuevos agentes usan la siguiente
ROTAR = {"activo": True}


def estimar_uso(cuenta: str, tokens: int) -> None:
    """Cuentas de demostración (y la real en --mock): el consumo sube con los tokens."""
    c = CUENTAS[cuenta]
    if c["tipo"] == "suscripcion" and (not c["real"] or ARGS.mock):
        c["uso"] = min(0.98, (c["uso"] or 0) + tokens / c["limite_mock"])


def elegir_cuenta(pedida: str) -> str:
    """Con agentes reales solo se usa la cuenta real; la rotación entre cuentas se ve en --mock."""
    if not ARGS.mock:
        return "personal"
    if pedida in CUENTAS and CUENTAS[pedida]["real"]:
        return pedida
    for clave, c in CUENTAS.items():                                      # en orden: personal → trabajo → API
        if c["uso"] is None or c["uso"] < LIMITE_ROTACION or not ROTAR["activo"]:
            return clave
    return "api"


# ---------------------------------------------------------------- 2. Lo que el panel sabe de cada ejecución
@dataclass
class Ejecucion:
    id: int
    rol: str
    encargo: str
    grupo: str = ""                 # p. ej. «Issue #3»: el panel agrupa por este campo
    subgrupo: str = ""              # p. ej. «Oleada 1», dentro del grupo
    padre: int = 0                  # subagentes: el id del agente que lo lanzó
    cuenta: str = "trabajo"         # con qué credencial arranca su Claude Code
    estado: str = "en cola"         # en cola → trabajando → esperando (admite «Continuar») → cerrado | error
                                    # subagentes: trabajando → hecho (devuelve su informe al padre)
    herramienta: str = ""           # la que está usando ahora (la pone el hook)
    tools: int = 0
    bloqueos: int = 0
    tok_in: int = 0
    tok_out: int = 0
    usd: float = 0.0
    seg: float = 0.0
    informe: str = ""
    eventos: list = field(default_factory=list)
    t0: float = 0.0
    turnos: int = 0                 # mensajes que le hemos mandado
    t_turno: float = 0.0
    etiqueta: str = ""              # p. ej. «Worker · I1-01»
    modelo: str = ""
    effort: str = ""                # worker: el del contrato (low | medium | high)
    carpeta: str = ""               # issues: su worktree (si no, --repo). El hook no le deja salir de ahí
    permitidos: list = field(default_factory=list)   # worker: los únicos ficheros que puede escribir
    plan: dict = field(default_factory=dict)          # planificador: los contratos en JSON
    chat: list = field(default_factory=list)          # la conversación: [{pregunta, respuesta, n0, n1}] por mensaje
    nev: int = 0                                      # eventos anotados (n0 y n1 apuntan aquí)

    def anotar(self, tipo: str, texto: str) -> None:
        self.eventos.append({"n": self.nev, "t": round(time.monotonic() - self.t0, 1) if self.t0 else 0, "tipo": tipo, "texto": texto})
        self.nev += 1
        del self.eventos[:-80]      # el panel solo enseña las 80 últimas


EJECUCIONES: dict[int, Ejecucion] = {}
BUZON: dict[int, asyncio.Queue] = {}     # mensajes pendientes para cada sesión («Continuar»)
CLIENTE: dict[int, object] = {}          # la sesión viva de cada agente, para poder pararla
PARAR: set[int] = set()                  # solo --mock: peticiones de parada
ESPERA_MAX = 600                         # segundos que una sesión espera un «Continuar» antes de cerrarse
contador = itertools.count(1)


def resumen(tool: str, entrada: dict) -> str:
    detalle = (entrada.get("command") or entrada.get("file_path") or entrada.get("pattern")
               or entrada.get("skill") or entrada.get("description") or "")
    return f"{tool} {str(detalle)[:60]}"


# ---------------------------------------------------------------- 3. Hooks: funciones de Python
def fuera_de_carpeta(tool: str, entrada: dict, carpeta: str) -> str:
    """La ruta que se sale de la carpeta de trabajo, o "" si todo queda dentro."""
    base = Path(carpeta)
    if tool == "Bash":                                                    # rutas absolutas, ~ y ..
        sin_patrones = re.sub(r"'[^']*'", "''", entrada.get("command", ""))    # 'texto' entre comillas simples: patrones
        candidatas = re.findall(r"(?:^|[\s=;&|<>\"(])((?:/|~|\.\.)[^\s;&|<>'\")]*)", sin_patrones)
    else:
        candidatas = [entrada.get(k, "") for k in ("file_path", "path", "notebook_path")]
    for ruta in filter(None, candidatas):
        if ruta == "/dev/null":
            continue
        destino = (base / Path(ruta).expanduser()).resolve()                # si es absoluta, base / ruta = ruta
        if not destino.is_relative_to(base):
            return ruta
    return ""


def denegar(motivo: str) -> dict:
    return {"hookSpecificOutput": {                                       # = salir con 2 en un script
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": motivo}}


def hooks_de(e: Ejecucion) -> dict:
    """Los hooks de una ejecución. Claude Code los llama antes y después de cada herramienta,
    y al arrancar y terminar cada subagente que lance este agente."""
    hijos: dict[str, Ejecucion] = {}                                      # agent_id → la fila del subagente
    pedidos: list[dict] = []                                              # llamadas a Agent aún sin arrancar

    def quien(entrada) -> Ejecucion:                                      # agent_id solo viene desde un subagente
        return hijos.get(entrada.get("agent_id"), e)

    async def antes(entrada, tool_use_id, contexto):                      # PreToolUse
        x, tool, datos = quien(entrada), entrada["tool_name"], entrada["tool_input"]
        x.herramienta = resumen(tool, datos)
        if tool == "Bash" and re.search(r"(^|[;&|\s])rm\s", datos.get("command", "") + " "):
            x.bloqueos += 1
            x.anotar("bloqueo", x.herramienta)
            return denegar("Prohibido borrar con rm: mueve los ficheros a papelera/ con mv.")
        ruta = fuera_de_carpeta(tool, datos, x.carpeta or ARGS.repo)
        if ruta:                                                          # confinado a la carpeta de trabajo
            x.bloqueos += 1
            x.anotar("carpeta", f"{tool} {ruta}")
            return denegar(f"Fuera de la carpeta de trabajo: solo puedes usar rutas dentro de {x.carpeta or ARGS.repo}.")
        destino = datos.get("file_path", "")
        if x.permitidos and tool in ("Write", "Edit") and not any(destino.endswith(f) for f in x.permitidos):
            x.bloqueos += 1                                               # fuera del contrato de la subtarea
            x.anotar("contrato", x.herramienta)
            return denegar(f"Fuera de contrato: solo puedes tocar {', '.join(x.permitidos)}.")
        if tool in ("Agent", "Task"):                                     # va a lanzar un subagente
            pedidos.append(datos)
            x.anotar("subagente", f"{datos.get('subagent_type', 'general-purpose')} · {datos.get('description', '')}")
        else:
            x.anotar("tool", x.herramienta)
        return {}                                                         # {} = no opina, sigue

    async def despues(entrada, tool_use_id, contexto):                    # PostToolUse
        x = quien(entrada)
        x.tools += 1
        x.herramienta = ""
        return {}

    async def arranca(entrada, tool_use_id, contexto):                    # SubagentStart
        tipo = entrada["agent_type"]
        pedido = next((d for d in pedidos if d.get("subagent_type", "general-purpose") == tipo), pedidos[0] if pedidos else {})
        if pedido:
            pedidos.remove(pedido)
        h = Ejecucion(next(contador), e.rol, pedido.get("prompt", ""), e.grupo, subgrupo=e.subgrupo, padre=e.id, carpeta=e.carpeta,
                      cuenta=e.cuenta, estado="trabajando", etiqueta=f"Subagente · {tipo}",
                      modelo=pedido.get("model") or ("haiku" if tipo == "Explore" else e.modelo),   # Explore usa Haiku
                      t0=time.monotonic(), t_turno=time.monotonic())
        hijos[entrada["agent_id"]] = EJECUCIONES[h.id] = h
        h.chat.append({"pregunta": h.encargo or pedido.get("description", ""), "respuesta": "", "n0": h.nev, "n1": None})
        h.anotar("mensaje", pedido.get("description", "") or h.encargo[:80])
        return {}

    async def termina(entrada, tool_use_id, contexto):                    # SubagentStop
        h = hijos.get(entrada["agent_id"])
        if h:
            h.estado, h.herramienta, h.seg = "hecho", "", time.monotonic() - h.t0
            h.informe = entrada.get("last_assistant_message", "")
            h.anotar("fin", f"Informe entregado a #{e.id}")
            if h.chat:
                h.chat[-1].update(respuesta=h.informe, n1=h.nev)
            e.anotar("informe", f"#{h.id} {h.etiqueta.split(' · ')[-1]} ha terminado")
        return {}

    from claude_agent_sdk import HookMatcher
    return {"PreToolUse": [HookMatcher(hooks=[antes])], "PostToolUse": [HookMatcher(hooks=[despues])],
            "SubagentStart": [HookMatcher(hooks=[arranca])], "SubagentStop": [HookMatcher(hooks=[termina])]}


# ---------------------------------------------------------------- 4. Un agente real: ClaudeSDKClient
def opciones_de(e: Ejecucion, args):
    from claude_agent_sdk import ClaudeAgentOptions
    papel, tools = ROLES[e.rol]
    return ClaudeAgentOptions(
        system_prompt=papel if e.rol in INTERNOS else f"{papel} {FORMATO}",
        tools=tools, allowed_tools=tools, permission_mode="dontAsk",
        cwd=e.carpeta or args.repo, model=e.modelo,                       # issues: el worktree de la issue
        hooks=hooks_de(e),                                                # aquí entran los hooks
        env=CUENTAS[e.cuenta]["env"],                                     # y aquí, la cuenta
        max_turns=25, max_budget_usd=1.00,
        **({"output_format": {"type": "json_schema", "schema": ESQUEMA_CONTRATOS}} if e.rol == "planificador" else {}),
        **({"effort": e.effort} if e.effort else {}),                     # el del contrato
        **({"skills": "all"} if e.rol == "general" else {}),          # las skills del repo (.claude/skills/): /plan…
    )


def leer_limites(info) -> None:
    """RateLimitEvent: uso de las ventanas de 5 h y 7 días de la suscripción con la que corre Claude Code."""
    real = CUENTAS["personal"]
    ventanas = info.raw.get("unifiedWindows", {})                         # {"five_hour": {...}, "seven_day": {...}}
    cinco_h, semana = ventanas.get("five_hour", {}), ventanas.get("seven_day", {})
    if "utilization" in cinco_h:
        real["uso"], real["reinicio"] = cinco_h["utilization"], cinco_h.get("resetsAt")
    if "utilization" in semana:
        real["semana"] = semana["utilization"]
    if info.status == "rejected":
        real["uso"] = 1.0


async def leer_cuenta(cliente) -> None:
    """Claude Code dice al arrancar con qué está autenticado: suscripción (Pro, Max…) o API key."""
    info = (await cliente.get_server_info()) or {}
    cuenta = info.get("account") or {}
    if cuenta.get("subscriptionType"):
        CUENTAS["personal"]["detalle"] = cuenta["subscriptionType"].replace("Claude", "Suscripción")   # «Claude Max» → «Suscripción Max»
    elif cuenta.get("apiKeySource"):
        CUENTAS["personal"]["detalle"] = f"API key ({cuenta['apiKeySource']})"


async def turno_real(e: Ejecucion, cliente, mensaje: str) -> None:
    """Un mensaje a la sesión y su respuesta completa."""
    from claude_agent_sdk import AssistantMessage, RateLimitEvent, ResultMessage
    await cliente.query(mensaje)
    async for m in cliente.receive_response():                           # termina con el ResultMessage
        if isinstance(m, AssistantMessage) and isinstance(m.usage, dict):
            nuevos = m.usage.get("input_tokens", 0) + m.usage.get("cache_read_input_tokens", 0)
            e.tok_in += nuevos
            estimar_uso(e.cuenta, nuevos)
            e.tok_out += m.usage.get("output_tokens", 0)
        elif isinstance(m, RateLimitEvent):                               # cuánto queda de la suscripción
            leer_limites(m.rate_limit_info)                               # llega con la 1.ª respuesta de la sesión
        elif isinstance(m, ResultMessage):
            e.usd = m.total_cost_usd or e.usd                             # coste acumulado de la sesión
            e.informe = m.result or e.informe
            if e.rol == "planificador" and m.structured_output:
                e.plan = m.structured_output
                e.informe = texto_contratos(e.plan)
            if m.is_error:
                e.anotar("error", m.subtype)


# ---------------------------------------------------------------- 5. Un agente simulado (--mock)
PASOS = {
    "revisor-seguridad": ["Glob src/**/*.py", "Read main.py", "Grep API_KEY", "Read db.py", "Grep execute(", "Grep DELETE"],
    "revisor-tests": ["Glob tests/*.py", "Read test_api.py", "Read main.py", "Grep @app\\.", "Grep def test_"],
    "revisor-rendimiento": ["Read db.py", "Grep SELECT", "Grep CREATE TABLE", "Read main.py", "Grep fetchall"],
    "revisor-docs": ["Read README.md", "Read main.py", "Grep description=", "Read pyproject.toml"],
    "general": ["Glob **/*", "Read README.md", "Grep TODO"],
    "planificador": ["Glob src/**/*.py", "Read README.md", "Read src/ebis_facturas_api/main.py",
                     "Read src/ebis_facturas_api/models.py", "Read src/ebis_facturas_api/db.py", "Read tests/test_api.py"],
}
PRECIO = {"opus": (4e-6, 20e-6), "sonnet": (2e-6, 10e-6), "haiku": (0.1e-6, 0.5e-6)}   # USD por token (5.5)


def pasos_worker(e: Ejecucion, mensaje: str) -> list[str]:
    tarea = re.search(r"\.workflow/tasks/\S+\.md", mensaje)
    pasos = [f"Read {tarea.group(0) if tarea else 'contrato'}"] + [f"Read {f}" for f in e.permitidos if not f.startswith("tests/")]
    pasos += [f"Write {f}" for f in e.permitidos]
    if e.etiqueta.endswith("-03") and e.turnos == 1:                      # para ver el hook de contrato en la demo
        pasos.insert(-1, "Edit src/ebis_facturas_api/db.py")
    return pasos + ["Bash scripts/gate.sh " + " ".join(e.permitidos)]


async def turno_mock(e: Ejecucion, args, mensaje: str) -> None:
    """Mismos eventos que uno real, y pasando por los mismos hooks."""
    hooks = hooks_de(e)
    antes, despues = hooks["PreToolUse"][0].hooks[0], hooks["PostToolUse"][0].hooks[0]
    if e.rol == "worker":
        pasos = pasos_worker(e, mensaje)
    else:
        pasos = list(PASOS[e.rol]) if e.turnos == 1 else ["Read main.py", "Grep def "]
    if re.search(r"\b(borra|elimina)\b", mensaje, re.I):                # para ver el bloqueo en el panel
        pasos += ["Bash rm -rf datos/", "Bash mkdir -p papelera && mv datos papelera/"]
    if re.search(r"\.\./|fuera de la carpeta", mensaje, re.I):            # para ver el confinamiento
        pasos.insert(1, "Read ../.env")
    if e.rol == "general" and mensaje.startswith("/plan"):               # la skill del Arquitecto
        pasos = pasos_plan(mensaje)
    elif e.rol == "general" and e.id in PLAN_MOCK and PUBLICAR.search(mensaje):   # «publícalo como issue»
        pasos = [f"Bash gh issue create --label funcionalidad --body-file plan/{PLAN_MOCK[e.id][1]}.md"]
    delega = e.rol == "general" and re.search(r"subagente|explora|investiga", mensaje, re.I)
    if delega:                                                            # para ver la jerarquía en el panel
        pasos = pasos[:1]
        await subagentes_mock(e, args, hooks)
    for paso in pasos:
        await asyncio.sleep(random.uniform(0.5, 1.3) / args.velocidad)
        if e.id in PARAR:                                                 # simula interrupt()
            PARAR.discard(e.id)
            e.anotar("parado", "")
            return
        tool, _, detalle = paso.partition(" ")
        clave = {"Bash": "command", "Grep": "pattern", "Glob": "pattern", "Skill": "skill"}.get(tool, "file_path")
        entrada = {"tool_name": tool, "tool_input": {clave: detalle}}
        if not await antes(entrada, None, None):
            await asyncio.sleep(random.uniform(0.2, 0.5) / args.velocidad)
            await despues(entrada, None, None)
        tok = random.randint(2500, 6500)
        e.tok_in += tok
        e.tok_out += random.randint(80, 320)
        estimar_uso(e.cuenta, tok)
        entrada_m, salida_m = PRECIO[e.modelo]                            # USD por token
        e.usd = e.tok_in * entrada_m + e.tok_out * salida_m
    await asyncio.sleep(1.0 / args.velocidad)
    if e.id in PARAR:
        PARAR.discard(e.id)
        return
    if e.rol == "planificador":
        e.plan = contratos_mock(mensaje)
        e.informe = texto_contratos(e.plan)
    elif e.rol == "worker":
        e.informe = (f"STATUS: SUCCESS\nFILES_CHANGED: [{', '.join(e.permitidos)}]\nGATE: PASS\nNOTES: -")
    elif e.rol == "general" and mensaje.startswith("/plan"):
        tema, nn = tema_plan(mensaje), f"{len(ISSUES) + 1:02d}-{slug(tema_plan(mensaje))}"
        PLAN_MOCK[e.id] = (tema, nn)
        e.informe = (publicar_plan_mock(e.id) if PUBLICAR.search(mensaje) else
                     f"He escrito el plan en plan/{nn}.md y lo he añadido a plan/TODO.md.\n"
                     f"Tabla «Diseño y tareas»: 3 contratos (lógica, ruta y documentación); la ruta depende de la lógica.\n"
                     f"¿Lo publico como issue para despacharlo?")
    elif e.rol == "general" and e.id in PLAN_MOCK and PUBLICAR.search(mensaje):
        e.informe = publicar_plan_mock(e.id)
    elif re.search(r"\b(borra|elimina)\b", mensaje, re.I):
        e.informe = RESPUESTA_BORRAR
    elif delega:
        e.informe = RESPUESTA_SUBAGENTES
    else:
        e.informe = (RESPUESTAS if e.turnos == 1 else SEGUNDAS).get(e.rol, RESPUESTAS["general"])


PUBLICAR = re.compile(r"\bissue\b|publ[ií]ca", re.I)    # /plan solo publica si se lo pides (paso 5 de la skill)
PLAN_MOCK: dict[int, tuple[str, str]] = {}               # --mock: el último plan de cada conversación (tema, NN-nombre)


def tema_plan(mensaje: str) -> str:
    tema = re.sub(r"[,.]?\s*y\s+(publ[ií]calo|s[uú]belo)\b.*$", "", mensaje.removeprefix("/plan").strip(), flags=re.I)
    return tema.strip().rstrip(".") or "Exportar facturas a CSV"


def pasos_plan(mensaje: str) -> list[str]:
    nn = f"{len(ISSUES) + 1:02d}-{slug(tema_plan(mensaje))}"
    pasos = ["Skill plan", "Read CLAUDE.md", "Glob src/**/*.py", "Read src/ebis_facturas_api/main.py",
             "Read src/ebis_facturas_api/db.py", "Grep def test_", f"Write plan/{nn}.md", "Edit plan/TODO.md"]
    if PUBLICAR.search(mensaje):
        pasos.append(f"Bash gh issue create --label funcionalidad --body-file plan/{nn}.md")
    return pasos


def publicar_plan_mock(id_: int) -> str:
    """--mock: el paso 5 de /plan. Deja el plan de esa conversación como issue nueva en la vista Issues."""
    tema, nn = PLAN_MOCK.pop(id_)
    titulo = tema[0].upper() + tema[1:]
    mod = slug(tema).replace("-", "_")[:24] or "nuevo"
    n = max(ISSUES, default=0) + 1
    cuerpo = (f"Plan semilla del Arquitecto (escrito con /plan desde EBIS Agents).\n\n## Objetivo\n{titulo}.\n\n"
              f"## Contexto (medido en el repositorio)\n- Las rutas están en `main.py`; las consultas, en `db.py`.\n"
              f"- Ningún módulo hace esto todavía.\n\n## Decisiones\n- La lógica va en un módulo nuevo (`{mod}.py`), "
              f"función pura: se prueba sin la API.\n- La ruta, en `main.py`, protegida con `X-API-Key`.\n\n"
              f"## Diseño y tareas\n| Contrato | Ficheros | effort | Depende de |\n|---|---|---|---|\n"
              f"| 01 · Lógica | `src/ebis_facturas_api/{mod}.py` + `tests/test_{mod}.py` | medium | — |\n"
              f"| 02 · Ruta en la API | `src/ebis_facturas_api/main.py` + `tests/test_{mod}_api.py` | medium | 01 |\n"
              f"| 03 · Documentación | `README.md` | low | 02 |\n\n"
              f"## Criterio de aceptación\n- `scripts/gate.sh` da PASS en cada fichero tocado.\n- `uv run pytest -q` en verde.")
    ISSUES[n] = {"numero": n, "titulo": titulo, "etiquetas": ["funcionalidad"], "cuerpo": cuerpo, "fase": "abierta",
                 "contratos": [], "tareas": {}, "estado_md": "", "resumen": "", "wave": "", "rama": "", "carpeta": "",
                 "modelo_worker": "haiku", "merge": "", "planificador": 0}
    return (f"Plan publicado como issue #{n}: «{titulo}», con el contenido completo de plan/{nn}.md.\n"
            f"Tabla «Diseño y tareas»: 3 contratos (lógica, ruta y documentación); la ruta depende de la lógica.\n"
            f"Ya puedes despacharla desde Issues.")


SUBAGENTES_DEMO = [   # (descripción, pasos, informe) de los dos Explore que lanza el agente general en --mock
    ("Dónde se valida el CIF", ["Grep cif", "Read src/ebis_facturas_api/reglas.py", "Read src/ebis_facturas_api/models.py"],
     "reglas.py:14 · formato_cif_valido comprueba longitud y letra inicial.\nmodels.py:38 · la llama el validador "
     "del modelo Factura al registrarla."),
    ("Qué tests cubren el CIF", ["Glob tests/*.py", "Grep cif tests/", "Read tests/test_api.py"],
     "tests/test_api.py:52 · prueba un CIF válido.\ntests/test_api.py:61 · prueba un CIF demasiado corto.\n"
     "Ningún test usa un CIF que termine en letra."),
]
RESPUESTA_SUBAGENTES = ("He repartido la búsqueda entre dos subagentes Explore, en paralelo.\n"
                        "1. reglas.py:14 · formato_cif_valido valida el CIF; models.py:38 la llama al registrar la factura.\n"
                        "2. tests/test_api.py · hay un caso válido y uno corto, pero ninguno con CIF terminado en letra.\n"
                        "Propuesta: añadir ese test antes de tocar la validación.")


async def subagentes_mock(e: Ejecucion, args, hooks: dict) -> None:
    """Dos subagentes Explore en paralelo, con los mismos hooks que llamaría Claude Code."""
    antes, despues = hooks["PreToolUse"][0].hooks[0], hooks["PostToolUse"][0].hooks[0]
    arranca, termina = hooks["SubagentStart"][0].hooks[0], hooks["SubagentStop"][0].hooks[0]

    async def uno(k: int, descripcion: str, pasos: list[str], informe: str) -> None:
        await asyncio.sleep(k * 0.4 / args.velocidad)
        llamada = {"subagent_type": "Explore", "description": descripcion,
                   "prompt": f"{descripcion} en este repositorio. Devuelve fichero:línea."}
        await antes({"tool_name": "Agent", "tool_input": llamada}, None, None)
        aid = f"mock-{e.id}-{k}"
        await arranca({"agent_id": aid, "agent_type": "Explore"}, None, None)
        for paso in pasos:
            await asyncio.sleep(random.uniform(0.7, 1.5) / args.velocidad)
            tool, _, detalle = paso.partition(" ")
            entrada = {"tool_name": tool, "agent_id": aid,
                       "tool_input": {"pattern" if tool in ("Grep", "Glob") else "file_path": detalle}}
            if not await antes(entrada, None, None):
                await asyncio.sleep(random.uniform(0.2, 0.5) / args.velocidad)
                await despues(entrada, None, None)
        await asyncio.sleep(0.6 / args.velocidad)
        await termina({"agent_id": aid, "agent_type": "Explore", "last_assistant_message": informe}, None, None)
        await despues({"tool_name": "Agent", "tool_input": llamada}, None, None)

    await asyncio.gather(*(uno(k, *d) for k, d in enumerate(SUBAGENTES_DEMO)))


RESPUESTAS = {   # lo que contestaría cada revisor sobre ebis-repo/ (EBIS Facturas)
    "revisor-seguridad": "1. main.py:17 · Alta · La API key tiene un valor por defecto (ebis-demo-2026): si falta "
                         "EBIS_API_KEY, la API arranca con una clave conocida.\n"
                         "2. main.py:91 · Alta · DELETE /facturas vacía la tabla entera sin confirmación ni registro.\n"
                         "3. models.py:40 · Media · La fecha se acepta en dos formatos sin rechazar fechas futuras.",
    "revisor-tests": "1. tests/test_api.py · Alta · Ningún test cubre DELETE /facturas.\n"
                     "2. reglas.py:14 · Media · formato_cif_valido no se prueba con CIF que terminan en letra.\n"
                     "3. main.py:71 · Baja · /resumen solo se prueba sin el filtro de fecha.",
    "revisor-rendimiento": "1. db.py:85 · Media · listar() devuelve todas las facturas con fetchall(): no hay paginación.\n"
                           "2. db.py:43 · Media · Falta un índice sobre facturas(estado, fecha), los filtros de listar().\n"
                           "3. db.py:33 · Baja · Se abre una conexión SQLite nueva en cada petición.",
    "revisor-docs": "1. README.md · Media · No explica que hay que enviar la cabecera X-API-Key.\n"
                    "2. main.py:91 · Media · DELETE /facturas no aparece en el README.\n"
                    "3. reglas.py:18 · Baja · validar() no tiene docstring y aplica cuatro reglas distintas.",
    "general": "He revisado el repositorio: es una API FastAPI con SQLite (src/ebis_facturas_api) y sus tests en "
               "tests/test_api.py. No he encontrado ningún TODO pendiente.",
}
SEGUNDAS = {   # respuesta a un «Continuar»: el agente recuerda lo que dijo antes
    "revisor-seguridad": "Sobre el punto 1: que la API no arranque sin clave.\n\n"
                         "    API_KEY = os.environ[\"EBIS_API_KEY\"]   # sin valor por defecto\n\n"
                         "Si la variable no existe, falla al arrancar en vez de aceptar una clave pública.",
    "revisor-tests": "Para el punto 1, un test que registre dos facturas, llame a DELETE /facturas y compruebe "
                     "que GET /facturas devuelve una lista vacía.",
    "revisor-rendimiento": "Para el punto 2: CREATE INDEX IF NOT EXISTS idx_estado_fecha ON facturas(estado, fecha); "
                           "en el ESQUEMA de db.py.",
    "revisor-docs": "Propuesta para el README: una sección «Autenticación» con un ejemplo de curl que envía X-API-Key.",
    "general": "Hecho. ¿Quieres que lo deje en una rama para revisarlo?",
}
RESPUESTA_BORRAR = ("No he podido borrar datos/ con rm -rf: el proyecto no lo permite. "
                    "La he movido a papelera/datos/. Si quieres eliminarla del todo, bórrala a mano.")


# ---------------------------------------------------------------- 6. Lanzar: semáforo + estado
async def ejecutar(e: Ejecucion, args, semaforo: asyncio.Semaphore) -> None:
    """Una sesión por agente: atiende mensajes hasta que se cierra o pasa ESPERA_MAX sin ninguno."""
    BUZON[e.id] = asyncio.Queue()
    await BUZON[e.id].put(e.encargo)                                      # el primer mensaje es el encargo
    try:
        if args.mock:
            await atender(e, args, semaforo, None)
        else:
            from claude_agent_sdk import ClaudeSDKClient
            async with ClaudeSDKClient(options=opciones_de(e, args)) as cliente:   # la sesión vive aquí
                CLIENTE[e.id] = cliente
                await leer_cuenta(cliente)
                await atender(e, args, semaforo, cliente)
        e.estado = "cerrado"
    except Exception as error:
        e.estado, e.informe = "error", str(error)
    e.herramienta = ""
    CLIENTE.pop(e.id, None)
    for h in EJECUCIONES.values():                                        # subagentes que no avisaron al terminar
        if h.padre == e.id and h.estado == "trabajando":
            h.estado, h.herramienta, h.seg = "cerrado", "", time.monotonic() - h.t0
    e.anotar("fin", "" if e.estado == "cerrado" else e.informe[:80])


async def atender(e: Ejecucion, args, semaforo, cliente) -> None:
    while True:
        try:
            mensaje = await asyncio.wait_for(BUZON[e.id].get(), ESPERA_MAX)
        except asyncio.TimeoutError:
            return
        if mensaje is None:                                               # «Cerrar» desde el panel
            return
        e.estado = "en cola"
        async with semaforo:                                              # como mucho N trabajando a la vez
            e.estado, e.turnos = "trabajando", e.turnos + 1
            if not e.t0:
                e.t0 = time.monotonic()
            inicio = e.t_turno = time.monotonic()
            e.chat.append({"pregunta": mensaje, "respuesta": "", "n0": e.nev, "n1": None})
            e.anotar("mensaje", mensaje[:80])
            e.informe = ""                                                # la respuesta será la de este mensaje
            try:
                if args.mock:
                    await turno_mock(e, args, mensaje)
                else:
                    await turno_real(e, cliente, mensaje)
            finally:
                e.chat[-1].update(respuesta=e.informe, n1=e.nev)
            if (mensaje.startswith("/plan") or PUBLICAR.search(mensaje)) and not args.mock:
                GITHUB["comprobado"] = False                              # el Arquitecto ha podido crear una issue
            e.seg += time.monotonic() - inicio
        e.herramienta = ""
        e.estado = "esperando"                                            # la sesión sigue viva


def lanzar(rol: str, encargo: str, grupo: str = "", cuenta: str = "auto", **extra) -> Ejecucion:
    extra.setdefault("modelo", MODELOS.get(rol, ARGS.modelo))
    e = Ejecucion(next(contador), rol, encargo, grupo, cuenta=elegir_cuenta(cuenta), **extra)
    EJECUCIONES[e.id] = e
    c = CUENTAS[e.cuenta]
    e.anotar("cuenta", f"{c['nombre']} · {c['detalle']}")
    e.tarea = asyncio.create_task(ejecutar(e, ARGS, SEMAFORO))           # no esperamos: sigue sola
    return e


# ---------------------------------------------------------------- 8. Issues: una issue = una wave
# El flujo de reglas/ («planes + oleadas») aplicado a una issue de GitHub, que hace de plan semilla:
#   1. Contratos: el Planificador (Sonnet, solo lectura) devuelve los contratos en JSON y el panel los escribe en
#      .workflow/tasks/TASK-<wave>-<nn>-<slug>.md con la plantilla de reglas/.
#   2. Wave: rama feat/issue-<n> y despacho continuo: hasta 4 workers; en cuanto uno termina, el código verifica
#      (ficheros tocados ⊆ permitidos y scripts/gate.sh), hace un commit y lanza lo que se haya desbloqueado.
#      Si falla: un reintento con los errores en el contrato y effort +1; si vuelve a fallar en high, se para.
#   3. Merge a main con --no-ff, solo cuando lo apruebas en el panel.
# El estado se escribe en .workflow/STATE.md. Ojo: en real, los workers escriben en --repo: mejor un worktree.
ESQUEMA_CONTRATOS = {
    "type": "object", "required": ["resumen", "contratos"],
    "properties": {
        "resumen": {"type": "string"},
        "contratos": {"type": "array", "minItems": 2, "maxItems": 6, "items": {
            "type": "object",
            "required": ["titulo", "slug", "effort", "depende_de", "objetivo", "ficheros", "contexto",
                         "contratos_pegados", "especificacion", "tests", "hecho_cuando"],
            "properties": {
                "titulo": {"type": "string"}, "slug": {"type": "string", "description": "kebab-case, 2-4 palabras"},
                "effort": {"type": "string", "enum": ["low", "medium", "high"]},
                "depende_de": {"type": "array", "items": {"type": "integer"}, "description": "posiciones (1, 2…) de los contratos de los que depende"},
                "objetivo": {"type": "string", "description": "1-2 frases: qué debe existir al terminar"},
                "ficheros": {"type": "array", "items": {"type": "string"}, "description": "los únicos que puede crear o editar"},
                "contexto": {"type": "array", "items": {"type": "string"}, "description": "ficheros de solo lectura con el patrón a seguir"},
                "contratos_pegados": {"type": "string", "description": "firmas, modelos y constantes que necesita, pegados"},
                "especificacion": {"type": "string", "description": "comportamiento verificable, casos límite y errores"},
                "tests": {"type": "array", "items": {"type": "string"}, "description": "rutas de pytest que ejecuta el gate"},
                "hecho_cuando": {"type": "string"},
            }}},
    },
}
EFFORT_SIGUIENTE = {"low": "medium", "medium": "high"}
MAX_WORKERS = 4
RAIZ = Path(__file__).resolve().parent.parent
ISSUES_DEMO = [   # las de --mock: las mismas que sube scripts/issues.sh desde issues/*.md
    {"numero": 1, "titulo": 'Informe de facturación por proveedor', "etiquetas": ['funcionalidad'],
     "cuerpo": 'Plan semilla del Arquitecto. Lo despacha EBIS Agents: el Planificador escribe un contrato por fila de «Diseño y tareas» y los workers lo ejecutan en `feat/issue-N`.\n\n## Objetivo\nContabilidad quiere saber cuánto se ha facturado por proveedor sin exportar nada a una hoja de cálculo.\nNueva ruta `GET /informes/proveedores`: por cada CIF con facturas, nombre del proveedor, número de facturas, importe total y si está homologado en el maestro (`null` si no está dado de alta).\n\n## Contexto (medido en el repositorio)\n- `db.proveedor(cif)` devuelve un proveedor; no hay forma de leer el maestro entero (4 proveedores, uno sin homologar).\n- `db.listar()` sin filtros devuelve todas las facturas; `Factura` trae `cif`, `proveedor` y `total` (`Decimal`).\n- `db.py` arrastra 3 errores de `basedpyright` estricto (filas `sqlite3.Row` sin tipo): el contrato que toque `db.py` los deja en PASS.\n\n## Decisiones\n- La agregación va en un módulo nuevo (`agregados.py`), función pura sin base de datos: se prueba sin la API.\n- El modelo de salida (`InformeProveedor`) vive en `agregados.py`: `models.py` no se toca.\n- Filtro opcional `?estado=`. Orden por importe total, de mayor a menor. Protegida con `X-API-Key`.\n\n## Diseño y tareas\n| Contrato | Ficheros | effort | Depende de |\n|---|---|---|---|\n| 01 · Agregación por proveedor | `src/ebis_facturas_api/agregados.py` + `tests/test_agregados.py` | medium | — |\n| 02 · Maestro de proveedores completo | `src/ebis_facturas_api/db.py` + `tests/test_db_proveedores.py` | medium | — |\n| 03 · Endpoint GET /informes/proveedores | `src/ebis_facturas_api/main.py` + `tests/test_informe_proveedores.py` | medium | 01, 02 |\n| 04 · Documentación del endpoint | `README.md` | low | 03 |\n\nFirmas comunes:\n```python\nclass InformeProveedor(BaseModel):\n    cif: str; nombre: str; num_facturas: int; importe_total: Decimal; homologado: bool | None\n\ndef por_proveedor(facturas: list[Factura], maestro: dict[str, Proveedor]) -> list[InformeProveedor]: ...\ndef proveedores() -> dict[str, Proveedor]: ...      # en db.py, clave = CIF\n```\n\n## Criterio de aceptación\n- `scripts/gate.sh` da PASS en cada fichero tocado (ruff, basedpyright estricto, pytest).\n- Tests nuevos de la agregación, del maestro y de la ruta; `uv run pytest -q` en verde.'},
    {"numero": 2, "titulo": 'Paginar GET /facturas', "etiquetas": ['rendimiento'],
     "cuerpo": 'Plan semilla del Arquitecto. Lo despacha EBIS Agents: el Planificador escribe un contrato por fila de «Diseño y tareas» y los workers lo ejecutan en `feat/issue-N`.\n\n## Objetivo\n`GET /facturas` devuelve todas las facturas de golpe. Con miles de facturas, la respuesta crece sin límite.\nAñadir `limit` y `offset`.\n\n## Contexto (medido en el repositorio)\n- `db.listar(estado, fecha)` hace `SELECT * … ORDER BY creado DESC` sin límite.\n- `GET /facturas/resumen` también usa `db.listar()` y necesita **todas** las facturas: no se puede paginar por defecto en la base de datos.\n- `db.py` arrastra 3 errores de `basedpyright` estricto (filas `sqlite3.Row` sin tipo): el contrato que toque `db.py` los deja en PASS.\n\n## Decisiones\n- En `db.listar()`, `limit=None` (sin límite) por defecto: el resumen sigue igual.\n- En la ruta, `limit` 50 por defecto y 200 como máximo; `offset` 0 por defecto. Fuera de rango → 422 (validación de FastAPI con `Query(ge=…, le=…)`).\n- La paginación va en SQL (`LIMIT ? OFFSET ?`), no recortando en Python.\n\n## Diseño y tareas\n| Contrato | Ficheros | effort | Depende de |\n|---|---|---|---|\n| 01 · limit y offset en db.listar | `src/ebis_facturas_api/db.py` + `tests/test_db_paginacion.py` | medium | — |\n| 02 · Parámetros en GET /facturas | `src/ebis_facturas_api/main.py` + `tests/test_paginacion_api.py` | medium | 01 |\n| 03 · Paginación en el README | `README.md` | low | 02 |\n\nFirmas comunes:\n```python\ndef listar(estado: str | None = None, fecha: date | None = None,\n           limit: int | None = None, offset: int = 0) -> list[Factura]: ...\n```\n\n## Criterio de aceptación\n- `scripts/gate.sh` da PASS en cada fichero tocado (ruff, basedpyright estricto, pytest).\n- Tests nuevos de `db.listar()` paginado y de la ruta con `limit` y `offset`; `uv run pytest -q` en verde.'},
    {"numero": 3, "titulo": 'Que la API no arranque sin EBIS_API_KEY', "etiquetas": ['seguridad'],
     "cuerpo": 'Plan semilla del Arquitecto. Lo despacha EBIS Agents: el Planificador escribe un contrato por fila de «Diseño y tareas» y los workers lo ejecutan en `feat/issue-N`.\n\n## Objetivo\nSi falta la variable `EBIS_API_KEY`, la API arranca con la clave de ejemplo `ebis-demo-2026`. En producción eso deja la API abierta con una clave conocida.\nDebe fallar al arrancar y decir qué variable falta.\n\n## Contexto (medido en el repositorio)\n- `main.py` lee la clave al importar: `API_KEY = os.environ.get("EBIS_API_KEY", "ebis-demo-2026")`.\n- El arranque está en `lifespan()`, que hoy solo llama a `db.inicializar()`.\n- `tests/test_api.py` crea el cliente sin definir `EBIS_API_KEY`: con el cambio, su fixture tiene que definirla.\n\n## Decisiones\n- La comprobación va en `lifespan()`, al arrancar, no en cada petición.\n- Sin valor por defecto. El error nombra la variable y cómo darla (entorno o `.env`).\n- `comprobar_api_key()` compara con la clave leída al arrancar.\n\n## Diseño y tareas\n| Contrato | Ficheros | effort | Depende de |\n|---|---|---|---|\n| 01 · Clave obligatoria al arrancar | `src/ebis_facturas_api/main.py` + `tests/test_arranque.py` + `tests/test_api.py` | medium | — |\n| 02 · EBIS_API_KEY en el README | `README.md` | low | — |\n\nFirmas comunes:\n```python\ndef clave_api() -> str: ...   # lee EBIS_API_KEY; RuntimeError("Falta EBIS_API_KEY: …") si no está\n```\n\n## Criterio de aceptación\n- `scripts/gate.sh` da PASS en cada fichero tocado (ruff, basedpyright estricto, pytest).\n- Test nuevo: sin `EBIS_API_KEY`, arrancar la aplicación lanza un error con el nombre de la variable; `uv run pytest -q` en verde.'},
]
PLANES_DEMO = {
    2: {"tarea": "Paginar GET /facturas", "resumen": "Primero la consulta, después la ruta que la usa; el README va aparte.",
         "verificacion_final": "uv run pytest -q", "subtareas": [
        {"id": "S1", "titulo": "limit y offset en db.listar", "depende_de": [], "objetivo": "…",
         "ficheros_permitidos": ["src/ebis_facturas_api/db.py", "tests/test_db_paginacion.py"],
         "contexto_minimo": ["src/ebis_facturas_api/db.py"], "criterio_hecho": "uv run pytest -q tests/test_db_paginacion.py"},
        {"id": "S2", "titulo": "Parámetros en GET /facturas", "depende_de": ["S1"], "objetivo": "…",
         "ficheros_permitidos": ["src/ebis_facturas_api/main.py", "tests/test_paginacion.py"],
         "contexto_minimo": ["src/ebis_facturas_api/main.py"], "criterio_hecho": "uv run pytest -q tests/test_paginacion.py"},
        {"id": "S3", "titulo": "Paginación en el README", "depende_de": [], "objetivo": "…",
         "ficheros_permitidos": ["README.md"], "contexto_minimo": ["README.md"], "criterio_hecho": "grep -q offset README.md"}]},
    3: {"tarea": "Que la API no arranque sin EBIS_API_KEY", "resumen": "Dos cambios independientes.",
         "verificacion_final": "uv run pytest -q", "subtareas": [
        {"id": "S1", "titulo": "Clave obligatoria al arrancar", "depende_de": [], "objetivo": "…",
         "ficheros_permitidos": ["src/ebis_facturas_api/main.py", "tests/test_arranque.py"],
         "contexto_minimo": ["src/ebis_facturas_api/main.py"], "criterio_hecho": "uv run pytest -q tests/test_arranque.py"},
        {"id": "S2", "titulo": "EBIS_API_KEY en el README", "depende_de": [], "objetivo": "…",
         "ficheros_permitidos": ["README.md"], "contexto_minimo": ["README.md"], "criterio_hecho": "grep -q EBIS_API_KEY README.md"}]},
}
ISSUES: dict[int, dict] = {}      # número → issue + cómo va (fase, contratos, estado de cada tarea, STATE.md)
GITHUB = {"comprobado": False, "ok": False, "motivo": "", "ayuda": "", "comando": ""}
BLOQUEO_GITHUB = asyncio.Lock()                                          # una sola consulta a gh a la vez


def gh(*orden: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *orden], cwd=ARGS.repo, capture_output=True, text=True, timeout=30)


def leer_issues_github() -> list[dict] | None:
    """Las issues abiertas con gh. Si gh no está, no se puede ejecutar o no hay sesión, devuelve None y deja el motivo."""
    def falta(motivo: str, ayuda: str, comando: str) -> None:
        GITHUB.update(ok=False, motivo=motivo, ayuda=ayuda, comando=comando)
    try:
        if gh("auth", "status").returncode != 0:
            return falta("No hay sesión iniciada en GitHub.", "Para iniciarla, en la terminal:", "gh auth login")
        p = gh("issue", "list", "--state", "open", "--limit", "20", "--json", "number,title,body,labels")
    except FileNotFoundError:
        return falta("No está instalada la CLI de GitHub (gh).", "Para instalarla:", "sudo apt install gh")
    except PermissionError:
        return falta("No se puede ejecutar gh (permiso denegado).", "Para ver qué gh se está usando:", "type -a gh")
    except (OSError, subprocess.TimeoutExpired) as error:
        return falta(f"No se puede ejecutar gh ({error.__class__.__name__}).", "Para comprobarlo:", "gh --version")
    if p.returncode != 0:
        detalle = (p.stderr.strip().splitlines() or ["gh issue list ha fallado"])[0]
        return falta(f"GitHub no devuelve las issues de este repositorio ({detalle}).", "Para ver el remoto:", "git -C repo remote -v")
    GITHUB.update(ok=True, motivo="", ayuda="", comando="")
    return [{"numero": i["number"], "titulo": i["title"], "cuerpo": i["body"] or "",
             "etiquetas": [l["name"] for l in i["labels"]]} for i in json.loads(p.stdout or "[]")]


def cargar_issues() -> None:
    """En --mock, las de ejemplo. Con agentes reales, las del repositorio (si GitHub está disponible)."""
    if ARGS.mock:
        GITHUB.update(ok=True, motivo="", ayuda="", comando="")
        lista = ISSUES_DEMO
    else:
        lista = leer_issues_github() or []
    for i in lista:
        ISSUES.setdefault(i["numero"], {**i, "fase": "abierta", "contratos": [], "tareas": {}, "estado_md": "", "resumen": "",
                                     "wave": "", "rama": "", "carpeta": "", "modelo_worker": "haiku", "merge": "",
                                     "planificador": 0})
    GITHUB["comprobado"] = True


def slug(texto: str) -> str:
    """«Agregación por proveedor» → «agregacion-por-proveedor» (como mucho 4 palabras)."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return "-".join(re.findall(r"[a-z0-9]+", plano)[:4])


def tabla_tareas(texto: str) -> list[dict]:
    """La tabla «Diseño y tareas» del plan semilla: una fila = un contrato (posición, título, ficheros, effort, dependencias)."""
    seccion = texto.split("## Diseño y tareas", 1)[1] if "## Diseño y tareas" in texto else ""
    filas = []
    for linea in seccion.splitlines():
        if linea.startswith("## "):
            break
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")] if linea.startswith("|") else []
        m = re.match(r"(?:[A-Z]\d+-)?(\d+)\s*[·:-]?\s*(.*)", celdas[0]) if len(celdas) >= 4 else None
        if not m:
            continue                                                      # cabecera, separador o texto («01 · …» o «P1-01 …»)
        filas.append({"num": int(m.group(1)), "titulo": m.group(2).strip() or celdas[0],
                      "ficheros": re.findall(r"`([^`]+)`", celdas[1]),
                      "effort": celdas[2] if celdas[2] in ("low", "medium", "high") else "medium",
                      "depende_de": [int(d) for d in re.findall(r"(?:[A-Z]\d+-)?(\d+)", celdas[3].split("(")[0])]})
    pos = {f["num"]: k for k, f in enumerate(filas, 1)}                    # «01, 02» → posiciones 1, 2
    for f in filas:
        f["depende_de"] = [pos[d] for d in f["depende_de"] if d in pos]
    return filas


def firmas_comunes(texto: str) -> str:
    m = re.search(r"Firmas comunes:\s*```python\n(.*?)```", texto, re.S)
    return m.group(1).strip() if m else ""


def ajustar_a_tabla(plan: dict, encargo: str) -> dict:
    """Verificación barata: si el plan trae tabla, los ficheros, el effort y las dependencias los manda la tabla."""
    filas = tabla_tareas(encargo)
    if not filas:
        return plan
    previos = plan.get("contratos", [])
    contratos = []
    for k, f in enumerate(filas):
        c = dict(previos[k]) if k < len(previos) else {
            "objetivo": f["titulo"], "contexto": [], "contratos_pegados": firmas_comunes(encargo),
            "especificacion": f["titulo"], "hecho_cuando": "El gate pasa."}
        c.update(titulo=f["titulo"], slug=c.get("slug") or slug(f["titulo"]), effort=f["effort"],
                 depende_de=f["depende_de"], ficheros=f["ficheros"],
                 tests=[x for x in f["ficheros"] if x.startswith("tests/")])
        contratos.append(c)
    aviso = "" if not previos or len(previos) == len(filas) else f" (ajustado a la tabla del plan: {len(filas)} contratos)"
    return {"resumen": plan.get("resumen", "") + aviso, "contratos": contratos}


def contratos_mock(encargo: str) -> dict:
    """En --mock, el Planificador simulado copia la tabla «Diseño y tareas» de la issue (un contrato por fila)."""
    if tabla_tareas(encargo):
        filas = tabla_tareas(encargo)
        sin_deps = [f["titulo"] for f in filas if not f["depende_de"]]
        resumen = (f"{len(filas)} contratos, uno por fila del plan. A la vez: {', '.join(sin_deps)}."
                   + (" Los demás esperan a sus dependencias." if len(sin_deps) < len(filas) else ""))
        return ajustar_a_tabla({"resumen": resumen, "contratos": []}, encargo)
    return contratos_mock_antiguo(encargo)


def contratos_mock_antiguo(encargo: str) -> dict:
    """En --mock, los contratos salen de los planes de ejemplo (mock/planificador/plan.json para la #1)."""
    n = int(re.search(r"#(\d+)", encargo).group(1))
    ruta = RAIZ / "mock" / "planificador" / "plan.json"
    plan = json.loads(ruta.read_text(encoding="utf-8")) if n == 1 and ruta.exists() else PLANES_DEMO.get(n, PLANES_DEMO[3])
    pos = {x["id"]: k for k, x in enumerate(plan["subtareas"], 1)}
    contratos = []
    for x in plan["subtareas"]:
        tests = [f for f in x["ficheros_permitidos"] if f.startswith("tests/")]
        contratos.append({
            "titulo": x["titulo"], "slug": slug(x["titulo"]),
            "effort": "low" if x["ficheros_permitidos"] == ["README.md"] else "medium",
            "depende_de": [pos[d] for d in x["depende_de"]], "objetivo": x["objetivo"],
            "ficheros": x["ficheros_permitidos"], "contexto": x["contexto_minimo"],
            "contratos_pegados": "(firmas de los ficheros de contexto)", "especificacion": x["objetivo"],
            "tests": tests, "hecho_cuando": "El gate pasa."})
    return {"resumen": plan["resumen"], "contratos": contratos}


def numerar(n: int, plan: dict) -> list[dict]:
    """Da a cada contrato su id (I1-01…) y comprueba que las dependencias no hacen un ciclo."""
    wave = f"I{n}"
    cs = [{**c, "id": f"{wave}-{k:02d}", "slug": slug(c["slug"]) or f"tarea-{k}"} for k, c in enumerate(plan["contratos"], 1)]
    for c in cs:
        c["depende_de"] = [cs[d - 1]["id"] for d in c["depende_de"] if 1 <= d <= len(cs) and cs[d - 1] is not c]
    TopologicalSorter({c["id"]: set(c["depende_de"]) for c in cs}).prepare()   # CycleError si hay un ciclo
    return cs


def texto_contratos(plan: dict) -> str:
    return f"{len(plan['contratos'])} contratos. {plan['resumen']}\n" + "\n".join(
        f"{k}. {c['titulo']} ({c['effort']}) · {', '.join(c['ficheros'])}" for k, c in enumerate(plan["contratos"], 1))


def fichero_tarea(c: dict) -> str:
    return f".workflow/tasks/TASK-{c['id']}-{c['slug']}.md"


def contrato_md(c: dict, errores: str = "") -> str:
    """El contrato con la plantilla de reglas/.claude/skills/oleada/TEMPLATE.md."""
    gate = "scripts/gate.sh " + (f"--tests {' '.join(c['tests'])} " if c["tests"] else "") + " ".join(c["ficheros"])
    md = (f"# TASK-{c['id']}: {c['titulo']}\neffort: {c['effort']}\nclass: atomic\n\n"
          f"## Objective\n{c['objetivo']}\n\n## Files you may touch\n" + "".join(f"- `{f}`\n" for f in c["ficheros"]) +
          "\n## Context files (read-only)\n" + "".join(f"- `{f}`\n" for f in c["contexto"]) +
          f"\n## Contracts you depend on (pasted, do not look them up)\n```python\n{c['contratos_pegados']}\n```\n\n"
          f"## Specification\n{c['especificacion']}\n\n## Gate (must pass with zero errors/warnings)\n    {gate}\n\n"
          f"## Done when\n{c['hecho_cuando']}\n")
    if errores:
        md += f"\n## Previous attempt failed\n```\n{errores}\n```\n"
    return md


def escribir_estado(i: dict) -> None:
    """.workflow/STATE.md: la cola de la wave, fuera de la conversación."""
    cs, t = i["contratos"], i["tareas"]
    def linea(c):
        return f"- {c['id']} {c['slug']}" + (f" — deps: {', '.join(c['depende_de'])}" if c["depende_de"] else "")
    grupos = {"Backlog": [c for c in cs if t[c["id"]]["estado"] == "pendiente"],
              "In progress": [c for c in cs if t[c["id"]]["estado"] in ("trabajando", "verificando", "reintento")],
              "Done": [c for c in cs if t[c["id"]]["estado"] == "hecha"],
              "Blocked": [c for c in cs if t[c["id"]]["estado"] in ("bloqueada", "rediseñar")]}
    i["estado_md"] = (f"worker: {i['modelo_worker']}\n# Wave {i['wave']} — issue #{i['numero']} (branch {i['rama']})\n"
                      f"Design: issue #{i['numero']}\n" +
                      "".join(f"## {g}\n" + "".join(linea(c) + "\n" for c in lista) for g, lista in grupos.items()
                              if lista or g != "Blocked"))
    if not ARGS.mock:
        ruta = Path(i["carpeta"]) / ".workflow" / "STATE.md"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(i["estado_md"], encoding="utf-8")


def git(*orden: str, carpeta: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", carpeta or ARGS.repo, *orden], capture_output=True, text=True)


def rama_base() -> str:
    """La rama de la que salen las issues y a la que vuelven: la que tiene activa el repositorio principal (main, master…)."""
    if ARGS.mock:
        return "main"
    principal = git("worktree", "list", "--porcelain").stdout.splitlines()[0].removeprefix("worktree ")
    return git("symbolic-ref", "--short", "HEAD", carpeta=principal).stdout.strip() or "main"


def preparar_worktree(i: dict) -> str:
    """Cada issue en su worktree y su rama (feat/issue-<n>), con el gate de reglas/. Devuelve "" o el motivo del fallo.
    Así varias issues avanzan a la vez sin pisarse: cada una con su Planificador y sus workers."""
    n = i["numero"]
    i["rama"] = f"feat/issue-{n}"
    if ARGS.mock:
        i["carpeta"] = str(Path(str(ARGS.repo).split("/.claude/worktrees/")[0]) / ".claude" / "worktrees" / f"issue-{n}")
        return ""
    principal = git("worktree", "list", "--porcelain").stdout.splitlines()[0].removeprefix("worktree ")
    base = Path(principal) / ".claude" / "worktrees" / f"issue-{n}"
    i["carpeta"] = str(base)
    if not base.exists():
        p = git("worktree", "add", "-q", "-B", i["rama"], str(base), rama_base(), carpeta=principal)
        if p.returncode:
            return f"No se ha podido crear el worktree de la issue: {p.stderr.strip()[:150]}"
    exclude = Path(git("rev-parse", "--git-path", "info/exclude", carpeta=str(base)).stdout.strip())
    exclude = exclude if exclude.is_absolute() else base / exclude
    if ".workflow/" not in (exclude.read_text() if exclude.exists() else ""):
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a") as fx:
            fx.write("\n.workflow/\n")                                     # nunca se commitea
    nuevos = []
    for f in ("scripts/gate.sh", "ruff.strict.toml", "pyrightconfig.strict.json"):
        if not (base / f).exists():                                       # el gate viene de reglas/
            (base / f).parent.mkdir(parents=True, exist_ok=True)
            (base / f).write_bytes((RAIZ / "reglas" / f).read_bytes())
            nuevos.append(f)
    if nuevos:
        (base / "scripts/gate.sh").chmod(0o755)
        git("add", *nuevos, carpeta=str(base))
        git("commit", "-qm", "chore: add quality gate", carpeta=str(base))
    return ""


async def tocados(carpeta: str) -> set[str]:
    """Ficheros cambiados o nuevos en el worktree de la issue (sin .workflow/)."""
    if ARGS.mock:
        return set()
    p = await asyncio.to_thread(git, "status", "--porcelain", "--untracked-files=all", carpeta=carpeta)
    return {l[3:].split(" -> ")[-1] for l in p.stdout.splitlines() if l[3:] and not l[3:].startswith(".workflow/")}


async def deshacer(ficheros: set[str], carpeta: str) -> None:
    for f in ficheros:
        if (await asyncio.to_thread(git, "ls-files", "--error-unmatch", f, carpeta=carpeta)).returncode == 0:
            await asyncio.to_thread(git, "checkout", "-q", "--", f, carpeta=carpeta)
        else:
            await asyncio.to_thread(git, "clean", "-fq", "--", f, carpeta=carpeta)


async def pasar_gate(c: dict, intento: int, carpeta: str) -> tuple[bool, str]:
    """El gate lo ejecuta el código, no el agente: scripts/gate.sh sobre los ficheros del contrato."""
    if ARGS.mock:
        await asyncio.sleep(0.9 / ARGS.velocidad)
        if c["id"].endswith("-02") and intento == 1:                     # para ver un reintento en la demo
            return False, "GATE: FAIL (basedpyright) · db.py:97 Type of \"fila\" is partially unknown"
        n = random.randint(3, 7)
        return True, f"GATE: PASS · {n} passed" if c["tests"] else "GATE: PASS"
    orden = ["scripts/gate.sh"] + (["--tests", *c["tests"]] if c["tests"] else []) + c["ficheros"]
    p = await asyncio.to_thread(subprocess.run, orden, cwd=carpeta, capture_output=True, text=True, timeout=600)
    salida = (p.stdout + p.stderr).strip().splitlines()
    ultima = salida[-1] if salida else "sin salida"
    passed = next((re.search(r"\d+ passed", l).group(0) for l in reversed(salida) if re.search(r"\d+ passed", l)), "")
    if p.returncode == 0:
        return True, ultima + (f" · {passed}" if passed else "")
    return False, "\n".join(salida[-15:])


async def commit(c: dict, carpeta: str) -> str:
    if ARGS.mock:
        return "%07x" % random.getrandbits(28)
    await asyncio.to_thread(git, "add", "-A", "--", *c["ficheros"], carpeta=carpeta)
    tipo = "docs" if all(f.endswith(".md") for f in c["ficheros"]) else ("test" if all(f.startswith("tests/") for f in c["ficheros"]) else "feat")
    p = await asyncio.to_thread(git, "commit", "-qm", f"{tipo}(issue-{c['id'].split('-')[0][1:]}): {c['titulo']}", carpeta=carpeta)
    return (await asyncio.to_thread(git, "rev-parse", "--short", "HEAD", carpeta=carpeta)).stdout.strip() if p.returncode == 0 else ""


async def terminado(e: Ejecucion) -> None:
    """Espera a que el agente acabe su turno y cierra su sesión."""
    while e.estado in ("en cola", "trabajando"):
        await asyncio.sleep(0.3)
    if e.estado == "esperando":
        await BUZON[e.id].put(None)


async def planificar_issue(n: int, modelo: str = "sonnet") -> None:
    """Paso 1: el Planificador escribe los contratos; el panel los enseña y espera a «Lanzar la wave»."""
    i = ISSUES[n]
    i.update(fase="planificando", contratos=[], tareas={}, estado_md="", merge="", resumen="")
    motivo = await asyncio.to_thread(preparar_worktree, i)               # su worktree y su rama
    if motivo:
        i.update(fase="parada", merge=motivo)
        return False
    agente = lanzar("planificador", f"Escribe los contratos de la issue #{n}: {i['titulo']}\n\n{i['cuerpo']}",
                    f"Issue #{n}", subgrupo="Contratos", etiqueta="Planificador", modelo=modelo, carpeta=i["carpeta"])
    i["planificador"] = agente.id
    await terminado(agente)
    try:
        plan = ajustar_a_tabla(agente.plan, i["cuerpo"]) if agente.plan else {}
        cs = numerar(n, plan) if plan else []
    except Exception:                                                     # dependencias en ciclo
        cs = []
    if not cs:
        i["fase"] = "sin contratos"
        return False
    i.update(contratos=cs, resumen=plan["resumen"], wave=f"I{n}",
             tareas={c["id"]: {"estado": "pendiente", "gate": "", "agente": None, "intentos": 0, "commit": ""} for c in cs},
             fase="contratos listos")
    return True


async def despachar_issue(n: int, modelo_plan: str = "sonnet", modelo_worker: str = "haiku") -> None:
    """Una issue = un plan semilla: su Planificador escribe los contratos y lanza su wave. Varias issues, a la vez."""
    if await planificar_issue(n, modelo_plan):
        await lanzar_wave(n, modelo_worker)


async def lanzar_wave(n: int, modelo: str = "haiku") -> None:
    """Paso 2: despacho continuo. Hasta MAX_WORKERS a la vez; cuando uno termina, verificar, commit y lanzar lo desbloqueado."""
    i = ISSUES[n]
    i["modelo_worker"] = modelo
    carpeta = i["carpeta"]
    por_id = {c["id"]: c for c in i["contratos"]}
    t = i["tareas"]
    if not ARGS.mock:
        for c in i["contratos"]:
            ruta = Path(carpeta) / fichero_tarea(c)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(contrato_md(c), encoding="utf-8")
    en_vuelo: dict[asyncio.Task, str] = {}
    i["fase"] = "wave"

    def despachar(cid: str) -> None:
        c = por_id[cid]
        t[cid]["intentos"] += 1
        a = lanzar("worker", f"Execute `{fichero_tarea(c)}`. Touch only the files it lists. Run its gate. "
                             "Answer only with the STATUS block.",
                   f"Issue #{n}", subgrupo=f"Wave {i['wave']}",
                   etiqueta=f"Worker · {cid}" + (" · reintento" if t[cid]["intentos"] > 1 else ""),
                   permitidos=c["ficheros"], modelo=modelo, effort=c["effort"], carpeta=carpeta)
        t[cid].update(estado="trabajando", agente=a.id)
        en_vuelo[asyncio.create_task(terminado(a))] = cid

    def listos() -> list[str]:
        return [c["id"] for c in i["contratos"] if t[c["id"]]["estado"] == "pendiente"
                and all(t[d]["estado"] == "hecha" for d in c["depende_de"])]

    escribir_estado(i)
    parar = False
    while True:
        if not parar:
            for cid in listos()[:MAX_WORKERS - len(en_vuelo)]:            # todos los desbloqueados, hasta 4
                despachar(cid)
            escribir_estado(i)
        if not en_vuelo:
            break
        hechos, _ = await asyncio.wait(en_vuelo, return_when=asyncio.FIRST_COMPLETED)
        for tarea in hechos:
            cid = en_vuelo.pop(tarea)
            c, a = por_id[cid], EJECUCIONES[t[cid]["agente"]]
            t[cid]["estado"] = "verificando"
            escribir_estado(i)
            if a.estado == "error" or "STATUS: BLOCKED" in a.informe:
                t[cid].update(estado="bloqueada", gate=(a.informe.splitlines() or ["sin respuesta"])[-1][:200])
                parar = True
                continue
            # 1. Lo barato primero: ¿ha tocado solo sus ficheros (o los de otro en vuelo)?
            permitidos = set(c["ficheros"]) | {f for x in en_vuelo.values() for f in por_id[x]["ficheros"]}
            fuera = await tocados(carpeta) - permitidos
            ok, salida = (False, "Fuera de contrato: " + ", ".join(sorted(fuera))) if fuera else await pasar_gate(c, t[cid]["intentos"], carpeta)
            if fuera:
                await deshacer(fuera, carpeta)
            if ok:                                                        # 2. el gate pasa: un commit por tarea
                t[cid].update(estado="hecha", gate=salida.splitlines()[-1], commit=await commit(c, carpeta))
            elif t[cid]["intentos"] < 2 and c["effort"] != "high":       # 3. un reintento, con los errores y más effort
                c["effort"] = EFFORT_SIGUIENTE[c["effort"]]
                t[cid].update(estado="reintento", gate=salida.splitlines()[-1][:200])
                if not ARGS.mock:
                    (Path(carpeta) / fichero_tarea(c)).write_text(contrato_md(c, salida), encoding="utf-8")
                despachar(cid)
            else:                                                         # 4. sin bucles: hay que rediseñar el contrato
                t[cid].update(estado="rediseñar", gate=salida.splitlines()[-1][:200])
                parar = True
            escribir_estado(i)
    escribir_estado(i)
    i["fase"] = "parada" if parar or any(x["estado"] != "hecha" for x in t.values()) else "lista para merge"


async def aprobar_merge(n: int) -> None:
    """Paso 3: solo con tu aprobación. Merge --no-ff a main en el repositorio principal y se borra la rama."""
    i = ISSUES[n]
    i["fase"] = "integrando"
    if ARGS.mock:
        await asyncio.sleep(0.8 / ARGS.velocidad)
        i.update(fase="integrada", merge=f"Merge {i['rama']} → {rama_base()} (--no-ff)")
        return
    principal = git("worktree", "list", "--porcelain").stdout.splitlines()[0].removeprefix("worktree ")
    if git("status", "--porcelain", "--untracked-files=no", carpeta=principal).stdout.strip():
        i.update(fase="lista para merge", merge=f"{rama_base()} tiene cambios sin confirmar: no se integra")
        return
    p = git("merge", "--no-ff", "-m", f"Merge wave {i['wave']} (issue #{n})", i["rama"], carpeta=principal)
    if p.returncode:
        git("merge", "--abort", carpeta=principal)
        i.update(fase="lista para merge", merge="No se ha podido integrar: " + (p.stderr or p.stdout).strip()[:200])
        return
    git("worktree", "remove", "--force", i["carpeta"], carpeta=principal)   # el worktree ya no hace falta
    git("branch", "-q", "-d", i["rama"], carpeta=principal)
    i.update(fase="integrada", merge=f"Merge {i['rama']} → {rama_base()} (--no-ff)")


async def abrir_pr(n: int) -> None:
    """Paso 3, la otra opción: un pull request. Solo con tu clic: es el único push del flujo; los agentes nunca hacen push."""
    i = ISSUES[n]
    i["fase"] = "integrando"
    hechas = [c for c in i["contratos"] if i["tareas"][c["id"]]["estado"] == "hecha"]
    cuerpo = f"Closes #{n}\n\nWave {i['wave']}: {len(hechas)} contratos, un commit por tarea, gate en verde.\n\n" + "\n".join(
        f"- {c['id']} · {c['titulo']} ({i['tareas'][c['id']]['commit']})" for c in hechas)
    if ARGS.mock:
        await asyncio.sleep(0.8 / ARGS.velocidad)
        i.update(fase="pr abierta", merge=f"PR abierto: https://github.com/<usuario>/{NOMBRE_REPO}/pull/{n + 10} · Closes #{n}")
        return
    p = await asyncio.to_thread(git, "push", "-u", "origin", i["rama"], carpeta=i["carpeta"])
    if p.returncode:
        i.update(fase="lista para merge", merge="No se ha podido subir la rama: " + p.stderr.strip()[:200])
        return
    p = await asyncio.to_thread(subprocess.run, ["gh", "pr", "create", "--base", rama_base(), "--head", i["rama"],
                                                 "--title", i["titulo"], "--body", cuerpo],
                                cwd=i["carpeta"], capture_output=True, text=True, timeout=60)
    if p.returncode:
        i.update(fase="lista para merge", merge="No se ha podido abrir el PR: " + (p.stderr or p.stdout).strip()[:200])
        return
    i.update(fase="pr abierta", merge=f"PR abierto: {p.stdout.strip().splitlines()[-1]} · Closes #{n}")


# ---------------------------------------------------------------- 7. El panel web (FastAPI)
@asynccontextmanager
async def arranque(app):
    global SEMAFORO
    SEMAFORO = asyncio.Semaphore(ARGS.concurrencia)                       # se crea dentro del bucle del servidor
    yield


app = FastAPI(title="EBIS Agents", lifespan=arranque)


class Peticion(BaseModel):
    rol: str = "general"
    encargo: str
    cuenta: str = "auto"
    modelo: str = ""                # haiku | sonnet | opus; vacío = el del rol


@app.get("/", response_class=HTMLResponse)
def portada():
    return (Path(__file__).with_name("ebis_agents.html")).read_text(encoding="utf-8")


@app.get("/cuentas", response_class=HTMLResponse)
def ayuda_cuentas():
    return (Path(__file__).with_name("ebis_agents_ayuda.html")).read_text(encoding="utf-8")


@app.get("/api/estado")
def estado():
    ahora = time.monotonic()
    filas = []
    for e in EJECUCIONES.values():
        d = {k: v for k, v in asdict(e).items() if k not in ("t0", "t_turno")}
        if e.estado == "trabajando":
            d["seg"] = e.seg + ahora - e.t_turno
        filas.append(d)
    roles = [{"id": r, "nombre": NOMBRES[r], "papel": papel, "tools": tools} for r, (papel, tools) in ROLES.items()
             if r not in INTERNOS]
    cuentas = [{"id": k, "usd": round(sum(e.usd for e in EJECUCIONES.values() if e.cuenta == k), 3),
                **{c: v for c, v in d.items() if c in ("nombre", "detalle", "color", "uso", "tipo", "semana", "reinicio", "real")}}
               for k, d in CUENTAS.items()]
    return {"mock": ARGS.mock, "cuentas": cuentas, "rotar": ROTAR["activo"] and ARGS.mock, "concurrencia": ARGS.concurrencia, "repo": NOMBRE_REPO,
            "carpeta": ARGS.repo,
            "roles": roles, "skills": skills_repo(), "modelo": ARGS.modelo, "ejecuciones": filas}


SKILLS: list[dict] = []


def skills_repo() -> list[dict]:
    """Las skills de .claude/skills/ de la carpeta de trabajo: las que carga el agente General (skills="all")."""
    if not SKILLS:
        for f in sorted(Path(ARGS.repo).glob(".claude/skills/*/SKILL.md")):
            cab = f.read_text(encoding="utf-8").split("---")[1] if f.read_text(encoding="utf-8").startswith("---") else ""
            campo = lambda k: (re.search(rf"^{k}:\s*(.+)$", cab, re.M) or [None, ""])[1].strip().strip('"')
            SKILLS.append({"nombre": campo("name") or f.parent.name, "descripcion": campo("description"),
                           "solo_tu": campo("disable-model-invocation") == "true"})
        SKILLS.sort(key=lambda k: (k["solo_tu"], k["nombre"]))           # primero las que puede usar el agente
    return SKILLS


@app.post("/api/lanzar")
async def api_lanzar(p: Peticion):
    if p.rol not in ROLES or p.rol in INTERNOS:
        raise HTTPException(400, f"Agente desconocido: {p.rol}")
    extra = {"modelo": p.modelo} if p.modelo in PRECIO else {}
    return {"id": lanzar(p.rol, p.encargo, cuenta=p.cuenta, **extra).id}


class Mensaje(BaseModel):
    texto: str


@app.post("/api/continuar/{id}")
async def api_continuar(id: int, m: Mensaje):
    """Otro mensaje a la misma sesión: el agente recuerda lo anterior."""
    await BUZON[id].put(m.texto)
    return {"ok": True}


@app.post("/api/parar/{id}")
async def api_parar(id: int):
    """Interrumpe lo que está haciendo; la sesión sigue abierta."""
    if id in CLIENTE:
        await CLIENTE[id].interrupt()
    else:
        PARAR.add(id)
    EJECUCIONES[id].anotar("parar", "")
    return {"ok": True}


@app.post("/api/cerrar/{id}")
async def api_cerrar(id: int):
    await BUZON[id].put(None)
    return {"ok": True}


class Rotacion(BaseModel):
    activo: bool


@app.post("/api/rotar")
async def api_rotar(r: Rotacion):
    ROTAR["activo"] = r.activo
    return {"ok": True}


@app.get("/api/issues")
async def api_issues():
    if not GITHUB["comprobado"]:
        async with BLOQUEO_GITHUB:
            if not GITHUB["comprobado"]:
                await asyncio.to_thread(cargar_issues)                    # gh tarda: que no bloquee el panel
    return {"github": {c: GITHUB[c] for c in ("ok", "motivo", "ayuda", "comando")}, "issues": list(ISSUES.values())}


@app.post("/api/issues/recargar")
async def api_issues_recargar():
    async with BLOQUEO_GITHUB:
        await asyncio.to_thread(cargar_issues)
    return await api_issues()


def issue_disponible(n: int) -> dict:
    if not GITHUB["ok"]:
        raise HTTPException(409, f"Sin GitHub no se pueden planificar issues. {GITHUB['motivo']}")
    if n not in ISSUES:
        raise HTTPException(404, f"No existe la issue #{n}")
    return ISSUES[n]


class Modelo(BaseModel):
    modelo: str


class Despacho(BaseModel):
    numeros: list[int]
    planificador: str = "sonnet"
    worker: str = "haiku"


@app.post("/api/issues/despachar")
async def api_issues_despachar(d: Despacho):
    """Varias issues a la vez: cada una a su Planificador, en su worktree."""
    lanzadas = []
    for n in d.numeros:
        if issue_disponible(n)["fase"] in ("abierta", "sin contratos", "parada"):
            ISSUES[n]["fase"] = "planificando"
            asyncio.create_task(despachar_issue(n, d.planificador, d.worker))
            lanzadas.append(n)
    return {"lanzadas": lanzadas}


@app.post("/api/issues/{n}/pr")
async def api_issue_pr(n: int):
    if issue_disponible(n)["fase"] == "lista para merge":
        asyncio.create_task(abrir_pr(n))
    return {"ok": True}


@app.post("/api/issues/{n}/merge")
async def api_issue_merge(n: int):
    if issue_disponible(n)["fase"] == "lista para merge":
        asyncio.create_task(aprobar_merge(n))
    return {"ok": True}


@app.post("/api/auditoria")
async def api_auditoria():
    """Los cuatro revisores a la vez: la auditoría del Ejemplo 1, orquestada por código."""
    grupo = f"Auditoría {next(AUDITORIAS)} · {time.strftime('%H:%M')}"
    ids = [lanzar(rol, encargo, grupo).id for rol, encargo in AUDITORIA.items()]
    return {"ids": ids}


AUDITORIAS = itertools.count(1)
ARGS = SEMAFORO = NOMBRE_REPO = None


def main() -> None:
    global ARGS
    p = argparse.ArgumentParser(description="EBIS Agents (Claude Agent SDK + panel web)")
    p.add_argument("--repo", help="carpeta en la que trabajan los agentes (obligatoria): no salen de ella")
    p.add_argument("--modelo", default="sonnet")
    p.add_argument("--concurrencia", type=int, default=4, help="máximo de agentes a la vez")
    p.add_argument("--mock", action="store_true", help="simulación: sin modelo ni red")
    p.add_argument("--velocidad", type=float, default=1.0, help="solo --mock: 2 = el doble de rápido")
    p.add_argument("--puerto", type=int, default=8000)
    ARGS = p.parse_args()
    if not ARGS.repo:
        p.error("indica la carpeta sobre la que trabajan los agentes: --repo <carpeta>")
    if not Path(ARGS.repo).is_dir():
        p.error(f"la carpeta de trabajo no existe: {ARGS.repo}")
    ARGS.repo = str(Path(ARGS.repo).resolve())                            # ruta absoluta: la usa el hook de carpeta
    if ARGS.mock:
        ahora = time.time()                                               # para ver la rotación en la demo
        CUENTAS["personal"].update(detalle="Suscripción Max", uso=0.82, semana=0.31, reinicio=ahora + 8400)
        CUENTAS["trabajo"].update(semana=0.12, reinicio=ahora + 13200)
    global NOMBRE_REPO                                                    # el nombre del remoto, si lo hay
    try:
        origen = subprocess.run(["git", "-C", ARGS.repo, "remote", "get-url", "origin"], capture_output=True, text=True)
        lista = subprocess.run(["git", "-C", ARGS.repo, "worktree", "list", "--porcelain"], capture_output=True, text=True)
        principal = lista.stdout.splitlines()[0].removeprefix("worktree ") if lista.returncode == 0 else ARGS.repo
        NOMBRE_REPO = Path(origen.stdout.strip()).stem if origen.returncode == 0 else Path(principal).name   # no el del worktree
    except (OSError, IndexError):
        NOMBRE_REPO = Path(ARGS.repo).resolve().name

    print(f"Panel: http://localhost:{ARGS.puerto}" + ("   (SIMULACIÓN --mock)" if ARGS.mock else ""))
    uvicorn.run(app, host="127.0.0.1", port=ARGS.puerto, log_level="warning")


if __name__ == "__main__":
    main()
