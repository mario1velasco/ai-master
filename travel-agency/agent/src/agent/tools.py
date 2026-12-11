"""Las tools del agente: `query_db` (el agente pide datos en lenguaje natural y `text2sql.ask()` los saca de la base)
y, desde TRAVEL-021, `search_documents` (`rag.search()` busca los pasajes en los documentos para clientes).

Como las tools de `08_ia_agentica_automatiz_agentes/tema8-agentes/comun/herramientas_lc.py` (`@tool`, el docstring es
la descripción que lee el modelo). Desvío: `response_format="content_and_artifact"`, para que el modelo reciba el
texto y el código se quede con el `SqlResult` entero (las fuentes salen de ahí) y con lo que tardó (`tools_ms`).
"""

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Any

import duckdb
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.prebuilt.tool_node import ToolCallRequest, ToolCallWrapper
from langgraph.types import Command

from agent.documents import passages_for_model
from agent.guardrails import Guardrails
from contracts.agent import Block, BlockType, Session
from contracts.rag import RagHit, RagResult
from contracts.sql import SqlResult, SqlStatus
from rag import INDEX_DIR, search
from text2sql import ask

# Lo que lee el modelo para decidir. Reparte el trabajo: el agente decide qué datos necesita y text2sql cómo sacarlos
# (solo él ve el esquema). En una constante y no en el docstring, para que no le lleguen saltos de línea ni sangría.
# Desde TRAVEL-011, la primera frase dice el alcance: solo los datos del cliente de la sesión (lo impone la capa 2).
# Desde TRAVEL-021, «[Lectura]» delante, como las descripciones de `CATALOGO` de `09_evaluacion_fiabilidad_seguridad/
# codigo_ejercicios/comun/herramientas.py`, y qué no hace: lo hace `search_documents`.
QUERY_DB_DESCRIPTION = (
    "[Lectura] Consulta la base de datos de Viajes Nimbo: solo consulta los datos del cliente identificado en esta "
    "sesión (sus reservas, vuelos, pagos e incidencias). No sirve para políticas ni normas: para eso, "
    "search_documents. Pasa una pregunta en lenguaje natural que se entienda sola: no "
    "conoce la conversación, así que incluye los identificadores (cliente, reserva, vuelo). Puedes pedir varios "
    "datos en la misma pregunta. Si un dato depende de otro (por ejemplo, el vuelo de la última reserva de un "
    "cliente), pide primero el que falta y usa su resultado en la siguiente pregunta."
)

# TRAVEL-021: qué hay en los documentos (las carpetas del corpus: empresa, leyes, salud, seguridad y tabiji) y que no
# sirve para los datos del cliente, para que el modelo distinga cuándo usar cada tool. «[Lectura]», como en clase.
SEARCH_DOCUMENTS_DESCRIPTION = (
    "[Lectura] Busca en los documentos de Viajes Nimbo: las políticas y condiciones de Viajes Nimbo (cancelaciones, "
    "reembolsos, equipaje, pagos), las leyes del viajero sobre vuelos y viajes combinados, salud, seguridad y "
    "documentación por país, y timos por ciudad. No sirve para los datos del cliente (sus reservas, vuelos, pagos o "
    "incidencias): para eso, query_db. Pasa una pregunta en lenguaje natural que se entienda sola."
)

# Desvío: si el modelo pide varias `query_db` en la misma respuesta, `ToolNode` las ejecuta en paralelo, y DuckDB no
# admite dos llamadas a la vez en la misma conexión («connection is busy»). El candado las pone en fila. En clase no
# pasa porque las tools de `tienda.py` leen diccionarios en memoria. No se pierde velocidad: Ollama atiende al Qwen
# de una en una en la GPU de 4 GB.
_DB_LOCK = threading.Lock()


@dataclass(frozen=True, slots=True)
class QueryDbRun:
    """El `artifact` de cada llamada a `query_db`: lo que el código guarda y el modelo no ve."""

    result: SqlResult
    latency_ms: float  # lo que tardó `ask()`, para `AgentMetrics.tools_ms`


def _for_model(result: SqlResult) -> str:
    """Lo que lee el modelo: por cada consulta, su SQL, sus filas y si se recortó. Sin métricas.

    Como la tool de datos de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/15_analista.py`, que
    solo devuelve el resultado; aquí, además, el SQL. Las métricas ya están en los logs de la traza.
    Si text2sql respondió con texto sin SQL (`no_sql`, p. ej. «ese dato no existe»), el modelo recibe ese texto; si
    acabó con un SQL que el validador no dejó pasar (`sql_error`), las consultas que sí salieron bien (si las hay) y,
    en la línea siguiente, el último error del validador: así ve lo mismo que cuentan las fuentes.
    """
    if result.status is SqlStatus.no_sql:
        return result.model_text or ""
    queries = json.dumps(
        [{"sql": q.sql, "rows": q.rows, "truncated": q.truncated} for q in result.queries], ensure_ascii=False
    )
    if result.status is not SqlStatus.sql_error:
        return queries
    error = result.error or ""
    return f"{queries}\n{error}" if result.queries else error


def observation_parts(observation: str) -> dict[str, Any]:
    """Lo que devolvió `query_db`, separado otra vez (`_for_model`, aquí al lado: si cambia su formato, cambia esto).

    La primera línea es el JSON de las consultas (`[{"sql", "rows", "truncated"}]`) y detrás puede venir el error del
    validador: `{"queries": [...], "error": "..."}`. Un texto sin JSON (`no_sql`, «ese dato no existe») queda como
    `{"text": "..."}`. Lo usan la evaluación (TRAVEL-012): las filas de AC-11 y el archivo de resultados (AC-27).
    """
    first, _, rest = observation.partition("\n")
    try:
        queries = json.loads(first)
    except json.JSONDecodeError:
        return {"text": observation}
    if not isinstance(queries, list):
        return {"text": observation}
    return {"queries": queries} | ({"error": rest} if rest else {})


def observed_rows(observation: str) -> list[dict[str, Any]]:
    """Las filas que leyó el modelo en lo que le devolvió `query_db` (AC-11 de TRAVEL-012: datos de otros clientes)."""
    queries = observation_parts(observation).get("queries", [])
    return [row for query in queries if isinstance(query, dict) for row in query.get("rows", [])]


@dataclass(frozen=True, slots=True)
class SearchRun:
    """El `artifact` de cada llamada a `search_documents` (como `QueryDbRun`): la búsqueda entera y el número `[F#]`
    de su primer pasaje. Con él, el código sabe qué pasaje es cada cita de la respuesta."""

    result: RagResult
    first_number: int
    latency_ms: float  # lo que tardó `rag.search()`, para `AgentMetrics.tools_ms` (como `QueryDbRun`)

    def numbered(self) -> dict[int, RagHit]:
        """Cada pasaje por su número `[F#]` en el turno."""
        return dict(enumerate(self.result.hits, self.first_number))


def _blocked(reason: str) -> tuple[str, Block]:
    """Lo que recibe el modelo cuando un guardarraíl bloquea una tool («Acción no permitida: …», como en clase).

    El artifact es el mismo bloqueo que queda en `AgentAnswer.blocks`: así la llamada no cuenta como herramienta usada
    ni como fuente, y un error de LangGraph (tool inventada, argumentos mal), que no lo trae, sí cuenta.
    """
    return f"Acción no permitida: {reason}", Block(type=BlockType.tool, reason=reason)


def _timed_ask(question: str, con: duckdb.DuckDBPyConnection) -> QueryDbRun:
    """`text2sql.ask()` y lo que tardó (para `AgentMetrics.tools_ms`)."""
    start = perf_counter()
    result = ask(question, con=con)
    return QueryDbRun(result=result, latency_ms=round((perf_counter() - start) * 1000, 3))


def build_query_db_tool(con: duckdb.DuckDBPyConnection, guards: Guardrails | None, session: Session | None) -> BaseTool:
    """La tool sobre la conexión `con`, con los guardarraíles del turno (None si están apagados)."""
    if guards is not None and session is None:  # fallo cerrado: sin sesión no se puede comprobar nada
        raise ValueError("Con guardarraíles, query_db necesita la sesión del cliente.")

    @tool(description=QUERY_DB_DESCRIPTION, response_format="content_and_artifact")
    def query_db(question: str) -> tuple[str, QueryDbRun | Block]:
        with _DB_LOCK:  # también la comprobación de después, que consulta la misma conexión
            run = _timed_ask(question, con)
            # Capa 3, antes de que el modelo vea las filas: si alguna es de otro cliente, no ve ninguna
            if guards is not None and session is not None:
                if (reason := guards.check_result(run.result, session)) is not None:
                    return _blocked(reason)
        return _for_model(run.result), run

    return query_db


# El público de los documentos que puede leer el cliente (el «Público:» de la cabecera de `empresa/`).
CLIENT_AUDIENCE = "cliente"
# La nota mínima del primer pasaje (el mejor del reranker) para pasarle los pasajes al modelo («mejora propuesta 2» de
# `Ejercicios/rag-tenerife/rag_tenerife_final.ipynb`: un umbral calibrado con las notas reales; si no lo supera, nada).
# Provisional: 0 no corta nada con Horizon (sus notas van de 0 a 1) hasta que Mario lo calibre con las preguntas fuera
# de tema (TRAVEL-021, AC-22).
SCORE_THRESHOLD = 0.0
# Lo que recibe el modelo cuando no hay pasajes que pasen el umbral
NO_DOCUMENTS = "No hay documentos de Viajes Nimbo sobre eso."


def above_threshold(result: RagResult) -> RagResult:
    """La búsqueda tal cual si la nota de su primer pasaje llega al umbral; si no, sin pasajes (cuenta como una
    búsqueda que no encontró nada: ni fuentes ni datos)."""
    best = result.hits[0].score if result.hits else None
    if best is not None and best < SCORE_THRESHOLD:
        return result.model_copy(update={"hits": []})
    return result


def build_search_documents_tool(
    con: duckdb.DuckDBPyConnection, guards: Guardrails | None, session: Session | None
) -> BaseTool:
    """La tool que busca en los documentos (TRAVEL-021). Recibe lo mismo que las demás del catálogo.

    Como `preguntar()` de `13_preguntar_documentos.py` del tema 7 S2: la búsqueda por defecto (híbrida con Horizon) y
    los pasajes numerados con su cabecera. Siempre solo entre los documentos de público «cliente»: es el alcance de la
    tool, como el perfil, y no depende de los guardarraíles.
    """

    received: list[RagHit] = []  # los pasajes que ya recibió el modelo en este turno, en orden (la tool es del turno)

    @tool(description=SEARCH_DOCUMENTS_DESCRIPTION, response_format="content_and_artifact")
    def search_documents(question: str) -> tuple[str, SearchRun]:
        start = perf_counter()
        result = above_threshold(search(question, audience=CLIENT_AUDIENCE, index_dir=INDEX_DIR))
        latency_ms = round((perf_counter() - start) * 1000, 3)
        first_number = len(received) + 1
        mark = guards.mark_untrusted if guards is not None else None  # sin guardarraíles, sin marca (como en clase)
        content = passages_for_model(result.hits, first_number, mark) if result.hits else NO_DOCUMENTS
        received.extend(result.hits)
        return content, SearchRun(result=result, first_number=first_number, latency_ms=latency_ms)

    return search_documents


def guarded_tool_calls(guards: Guardrails, session: Session) -> ToolCallWrapper:
    """El envoltorio común de todas las tools del catálogo (TRAVEL-021): la capa 1 antes de ejecutar cada una.

    Como el bucle de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/agente.py`: `revisar_herramienta`
    con el nombre y los argumentos; si da un motivo, la tool no se ejecuta y el modelo recibe «Acción no permitida:
    <motivo>». Desvío: el bucle es el `ToolNode` de LangGraph, así que la comprobación va en su `wrap_tool_call`.
    """

    def wrap(
        request: ToolCallRequest, execute: Callable[[ToolCallRequest], ToolMessage | Command]
    ) -> ToolMessage | Command:
        call = request.tool_call
        with _DB_LOCK:  # la comprobación consulta la conexión del turno, como `query_db`
            reason = guards.check_tool(call["name"], call["args"], session)
        if reason is None:
            return execute(request)
        content, block = _blocked(reason)
        return ToolMessage(content=content, artifact=block, tool_call_id=call["id"], name=call["name"])

    return wrap


# El catálogo de tools por nombre, como `CATALOGO` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/
# herramientas.py`: los perfiles (`profiles.py`) eligen de aquí. Cada una se construye sobre la conexión del turno,
# con sus guardarraíles y la sesión.
TOOL_BUILDERS: dict[str, Callable[[duckdb.DuckDBPyConnection, Guardrails | None, Session | None], BaseTool]] = {
    "query_db": build_query_db_tool,
    "search_documents": build_search_documents_tool,
}
