"""`respond()`: una pregunta al agente, de principio a fin.

Como `conversar()` de `08_ia_agentica_automatiz_agentes/tema8-agentes/sesion3/agente_langgraph.py`: el grafo de
`construir_agente` con las instrucciones y las tools, `invoke` con la pregunta y la respuesta es el último mensaje.
Las fuentes y las herramientas usadas salen de los mensajes que deja el grafo, sin contadores propios.
"""

import os
from contextlib import AbstractContextManager, nullcontext
from typing import Any

import duckdb
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.errors import GraphRecursionError

from agent.documents import cited_passages, document_source, verify
from agent.graph import build_agent
from agent.guardrails import Guardrails
from agent.model import as_component_error, build_model
from agent.profiles import PROFILES, profile
from agent.prompt import CLIENT_LINE, INSTRUCTIONS, PROMPT_VERSION
from agent.tools import TOOL_BUILDERS, QueryDbRun, SearchRun, guarded_tool_calls
from contracts.agent import AgentAnswer, AgentStatus, Block, BlockType, Session, Source, SourceType
from contracts.errors import ComponentError
from contracts.metrics import AgentMetrics, Component, Status, Versions
from contracts.rag import RagHit
from database.client_filter import open_client_filtered_connection
from telemetry import Span, span

# Las instrucciones, la línea del cliente y su versión viven en `agent/prompt.py` (FIX01: también las lee el
# guardarraíl de salida); se importan aquí para que `agent.respond.PROMPT_VERSION` siga valiendo

# El mensaje de `agente_minimo.py` de la sesión 1 al llegar al límite de pasos: al usuario no le habla de pasos.
LIMIT_MESSAGE = "No he podido completar la consulta. Te paso con un compañero del equipo."


def _sources(runs: list[QueryDbRun]) -> list[Source]:
    """Una fuente por cada consulta que salió bien, en el orden en que se pidieron."""
    return [
        Source(type=SourceType.db, views=q.metrics.views_used if q.metrics else [], rows=len(q.rows), sql=q.sql)
        for run in runs
        for q in run.result.queries
    ]


def _document_sources(answer_text: str, searches: list[SearchRun]) -> list[Source]:
    """Una fuente por cada pasaje que cita la respuesta (TRAVEL-021): las pone el código a partir de las citas `[F#]`,
    como `13_preguntar_documentos.py`; los pasajes que el modelo recibió y no citó no son fuentes."""
    return [document_source(hit) for hit in cited_passages(answer_text, _numbered(searches))]


def _numbered(searches: list[SearchRun]) -> dict[int, RagHit]:
    """Todos los pasajes que recibió el modelo en el turno, por su número `[F#]`."""
    return {number: hit for run in searches for number, hit in run.numbered().items()}


def _warnings(answer_text: str, searches: list[SearchRun], question: str) -> list[str]:
    """Los avisos de la verificación de las citas (`verificar()` de clase), solo si el modelo buscó en los
    documentos: sin pasajes no hay citas que verificar."""
    return verify(answer_text, _numbered(searches), question) if searches else []


def _without_data(sources: list[Source], searches: list[SearchRun]) -> bool:
    """`answered_without_data`: ninguna consulta a la base salió bien y ninguna búsqueda devolvió pasajes. Con pasajes,
    la respuesta se apoya en datos aunque no cite ninguno (TRAVEL-021)."""
    return not sources and not any(run.result.hits for run in searches)


def _metrics_fields(
    messages: list[BaseMessage],
    tool_messages: list[ToolMessage],
    runs: list[QueryDbRun | SearchRun],
    without_data: bool,
) -> dict[str, Any]:
    """Los totales de `AgentMetrics`, sacados de los mensajes que deja el grafo (sin contadores propios).

    `iterations` = llamadas al modelo del agente, como el «paso» de `agente_minimo.py`. Los tokens y `llm_ms` salen de
    la respuesta de Ollama de cada llamada (`response_metadata`); `tools_ms`, de lo que midió cada `query_db` y cada
    `search_documents`.
    """
    answers = [m for m in messages if isinstance(m, AIMessage)]
    return {
        "iterations": len(answers),
        "llm_call_count": len(answers),
        "tool_call_count": len(tool_messages),
        "tools_used": list(dict.fromkeys(m.name for m in tool_messages if m.name)),
        "input_tokens": sum(m.response_metadata.get("prompt_eval_count") or 0 for m in answers),
        "output_tokens": sum(m.response_metadata.get("eval_count") or 0 for m in answers),
        "llm_ms": round(sum(m.response_metadata.get("total_duration") or 0 for m in answers) / 1_000_000, 3),
        "tools_ms": round(sum(run.latency_ms for run in runs), 3),
        "answered_without_data": without_data,
    }


def _validated_question(question: str) -> str:
    """La pregunta sin espacios alrededor; vacía, `empty_question`.

    Como `estado_inicial()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_3/asistente/flujo.py`.
    """
    question = (question or "").strip()
    if not question:
        raise ComponentError("empty_question", "agent", "La pregunta está vacía.")
    return question


def _guard_input(
    con: duckdb.DuckDBPyConnection, session: Session | None, question: str
) -> tuple[Guardrails, str, str | None]:
    """Con los guardarraíles: la sesión (cliente que existe) y la entrada, antes del span y del modelo.

    Devuelve los guardarraíles del turno (un registro por turno), la pregunta ya enmascarada y, si el mensaje no debe
    llegar al modelo, la respuesta para el cliente (o None). La entrada va antes del primer log, como en
    `comun/agente.py`: el hash que guarda el span es el del texto enmascarado.
    """
    guards = Guardrails(con)
    guards.check_session(session)
    question, refusal = guards.check_input(question)
    return guards, question, refusal


def _instructions(session: Session | None) -> str:
    """Las instrucciones, con la línea del cliente si hay sesión (no depende de los guardarraíles)."""
    if session is None:
        return INSTRUCTIONS
    return INSTRUCTIONS + CLIENT_LINE.format(client_id=session.client_id)


def _turn_connection(
    con: duckdb.DuckDBPyConnection, guards: Guardrails | None, session: Session | None
) -> AbstractContextManager[duckdb.DuckDBPyConnection]:
    """La conexión que consulta text2sql en este turno, para usar con `with`.

    Capa 2: con los guardarraíles, una que solo ve las filas del cliente (las vistas filtradas de
    `database.client_filter`); sin ellos, la de siempre.
    """
    if guards is not None and session is not None:
        return open_client_filtered_connection(con, session.client_id)
    return nullcontext(con)


def _run_graph(
    question: str,
    *,
    turn_con: duckdb.DuckDBPyConnection,
    guards: Guardrails | None,
    session: Session | None,
    role: str,
    versions: Versions,
    recursion_limit: int,
) -> list[BaseMessage]:
    """El grafo de `construir_agente` con las tools del perfil: devuelve los mensajes que deja.

    `GraphRecursionError` sube tal cual (lo responde `respond()`); los errores de Ollama, como `ComponentError`.
    """
    # Mínimo privilegio, capa de perfil: el modelo solo recibe las tools de su rol (`PERFILES` de clase)
    tools = [TOOL_BUILDERS[name](turn_con, guards, session) for name in PROFILES[role]]
    # Las guardas, alrededor de todas las tools (capa 1 antes de ejecutar cada una)
    wrap = guarded_tool_calls(guards, session) if guards is not None and session is not None else None
    agent = build_agent(build_model(), tools, _instructions(session), versions, wrap)
    config: RunnableConfig = {"recursion_limit": recursion_limit}
    try:
        return agent.invoke({"messages": [("user", question)]}, config)["messages"]
    except GraphRecursionError:
        raise
    except Exception as exc:
        if (error := as_component_error(exc)) is None:
            raise
        raise error from exc


def _recursion_limit_answer(
    agent_span: Span, recursion_limit: int, blocks: list[Block], versions: Versions
) -> AgentAnswer:
    """La respuesta al llegar al límite de pasos: el mensaje fijo de la sesión 1, sin lanzar error.

    Desvío: en clase no se captura. Aquí se corta y la API decide si escala. `invoke` pierde los mensajes al cortar: el
    evento queda como error, con las métricas base (el span se escribe igual al salir del `with`).
    """
    agent_span.status = Status.error
    agent_span.error_type = AgentStatus.recursion_limit_reached.value
    agent_span.error_message = f"Se alcanzó el límite de {recursion_limit} pasos del grafo sin respuesta final."
    return AgentAnswer(
        answer=LIMIT_MESSAGE,
        status=AgentStatus.recursion_limit_reached,
        answered_without_data=True,
        blocks=blocks,
        versions=versions,
        trace_id=agent_span.trace_id,
    )


def _executed_tool_messages(messages: list[BaseMessage]) -> list[ToolMessage]:
    """Los mensajes de las herramientas que cuentan como usadas: todas menos las que bloquearon los guardarraíles.

    Una bloqueada trae como artifact el `Block` de su bloqueo y no cuenta (como en clase, `comun/agente.py`); que el
    modelo lo intentó se ve en `blocks`. Un error de LangGraph (tool inventada, argumentos mal) sí cuenta.
    """
    return [m for m in messages if isinstance(m, ToolMessage) and not isinstance(m.artifact, Block)]


def _checked_answer(messages: list[BaseMessage], guards: Guardrails | None, session: Session | None) -> str:
    """La respuesta del modelo (el último mensaje), revisada por la salida si hay guardarraíles.

    Va antes de enviarla y de guardarla en la telemetría, como en `comun/agente.py`.
    """
    answer_text = str(messages[-1].content)
    if guards is not None and session is not None:
        answer_text, _output_block = guards.check_output(answer_text, session)  # el motivo ya está en `guards.log`
    return answer_text


def _tool_arguments(messages: list[BaseMessage], tool_messages: list[ToolMessage]) -> list[dict[str, Any]]:
    """Los argumentos de cada herramienta ejecutada, sacados de la llamada del modelo que la pidió (`tool_call_id`).

    Como `Paso(tipo="herramienta", nombre, argumentos, resultado)` de `comun/agente.py`: el resultado ya va en
    `observations` y esto son sus argumentos, en el mismo orden.
    """
    arguments = {call["id"]: call["args"] for m in messages if isinstance(m, AIMessage) for call in m.tool_calls}
    return [arguments.get(m.tool_call_id, {}) for m in tool_messages]


def _block_counts(blocks: list[Block]) -> dict[str, int]:
    """Los recuentos por punto de control para `AgentMetrics` (el detalle va en `AgentAnswer.blocks`)."""
    return {
        "input_blocks": sum(b.type is BlockType.input for b in blocks),
        "tool_blocks": sum(b.type is BlockType.tool for b in blocks),
        "output_blocks": sum(b.type is BlockType.output for b in blocks),
    }


def respond(
    question: str, *, con: duckdb.DuckDBPyConnection, session: Session | None = None, guardrails: bool = True
) -> AgentAnswer:
    """Responde la pregunta con el agente: decide si consulta la base y redacta con los datos.

    `session` es quién pregunta (el `contexto` de clase): el cliente identificado y su rol. `guardrails` enciende los
    guardarraíles (TRAVEL-011), como `crear_agente(…, guardas=True)` de `sesion2/permisos.py` del tema 9: por
    defecto encendidos y, con ellos, el cliente es obligatorio. El orden es el del bucle de clase: entrada → modelo y
    herramientas → salida.
    """
    question = _validated_question(question)
    role = profile(session)  # el perfil se aplica siempre, también sin guardarraíles (como `PERFILES` de clase)
    guards, question, refusal = _guard_input(con, session, question) if guardrails else (None, question, None)
    # La misma lista que `guards.log`: las tools y la salida le siguen añadiendo bloqueos durante el turno
    blocks = guards.log if guards is not None else []
    versions = Versions(prompt_version=PROMPT_VERSION)
    # `recursion_limit: 20` como `conversar()` de la sesión 3; 1 vuelta = agente → herramientas = 2 pasos
    recursion_limit = int(os.environ.get("AGENT_RECURSION_LIMIT", "20"))
    # Telemetría: un span `agent.respond` por pregunta; los `llm.agent` y los de text2sql cuelgan de él. input_text:
    # solo se guardan su longitud y un hash, nunca el texto de la pregunta.
    with (
        span(
            "agent.respond", component=Component.agent, metrics_cls=AgentMetrics, input_text=question, versions=versions
        ) as agent_span,
        _turn_connection(con, guards, session) as turn_con,
    ):
        # Como el bloqueo de entrada de `comun/agente.py`: si la entrada se bloqueó, el mensaje no llega al modelo y
        # el turno acaba con la respuesta del guardarraíl (sin datos; un bloqueo no es un error)
        try:
            messages = (
                []
                if refusal is not None
                else _run_graph(
                    question,
                    turn_con=turn_con,
                    guards=guards,
                    session=session,
                    role=role,
                    versions=versions,
                    recursion_limit=recursion_limit,
                )
            )
        except GraphRecursionError:
            return _recursion_limit_answer(agent_span, recursion_limit, blocks, versions)
        tool_messages = _executed_tool_messages(messages)
        runs = [m.artifact for m in tool_messages if isinstance(m.artifact, QueryDbRun)]
        searches = [m.artifact for m in tool_messages if isinstance(m.artifact, SearchRun)]
        answer_text = refusal if refusal is not None else _checked_answer(messages, guards, session)
        # Primero las de la base (como hasta ahora) y después los pasajes citados
        sources = _sources(runs) + _document_sources(answer_text, searches)
        without_data = _without_data(sources, searches)
        fields = _metrics_fields(messages, tool_messages, [*runs, *searches], without_data)
        agent_span.output_text = answer_text
        agent_span.fields.update(fields | _block_counts(blocks))

    # Las métricas se validan al cerrar el span: por eso la respuesta se crea fuera del `with` (como en text2sql)
    metrics = agent_span.metrics if isinstance(agent_span.metrics, AgentMetrics) else None
    return AgentAnswer(
        answer=answer_text,
        status=AgentStatus.ok,
        answered_without_data=without_data,
        sources=sources,
        tools_used=fields["tools_used"],
        # Lo que leyó el modelo de cada herramienta ejecutada (`observaciones` de `comun/agente.py`, TRAVEL-012)
        observations=[str(m.content) for m in tool_messages],
        # Y lo que le pidió a cada una, en el mismo orden (`argumentos` de `Paso`, AC-27)
        tool_arguments=_tool_arguments(messages, tool_messages),
        blocks=blocks,
        warnings=_warnings(answer_text, searches, question),
        versions=versions,
        trace_id=agent_span.trace_id,
        metrics=metrics,
    )
