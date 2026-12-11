"""La tool `search_documents` en el agente (ticket TRAVEL-021, fase 8): buscar en los documentos, citar los pasajes,
el umbral de la nota y las guardas comunes a todas las tools.

La sesión es de C-001 (datos de `database/fixtures/`). El modelo es el Ollama falso (`ollama`), con el guion de cada
test.
"""

import re

import duckdb
from fake_ollama_server import FakeOllamaServer, search_documents_answer, text_answer

from agent import respond
from contracts.agent import Session

C001 = Session(client_id="C-001")
# Casa con el teléfono de atención al cliente (el de clientes y el interno) y con el artículo 7 del Reglamento 261/2004
SCHEDULE_AND_COMPENSATION = (
    "¿En qué horario atiende el teléfono de atención al cliente y qué compensación dan por vuelos?"
)


def tool_descriptions(ollama: FakeOllamaServer) -> dict[str, str]:
    """Cada tool que recibió el modelo en la primera llamada, con su descripción."""
    return {t["function"]["name"]: t["function"]["description"] for t in ollama.agent_requests[0]["tools"]}


def test_client_has_both_tools_with_their_purpose(con: duckdb.DuckDBPyConnection, ollama: FakeOllamaServer) -> None:
    ollama.agent_answers = [text_answer("¿En qué te ayudo?")]

    respond("Hola", con=con, session=C001)

    descriptions = tool_descriptions(ollama)
    assert list(descriptions) == ["query_db", "search_documents"]
    assert all(description.startswith("[Lectura] ") for description in descriptions.values())
    documents = descriptions["search_documents"].lower()
    for content in ("políticas y condiciones de viajes nimbo", "vuelos y viajes combinados", "salud", "seguridad"):
        assert content in documents
    assert "documentación por país" in documents
    assert "timos por ciudad" in documents
    assert "no sirve para los datos del cliente" in documents
    database = descriptions["query_db"].lower()
    assert "sus reservas, vuelos, pagos e incidencias" in database
    assert "no sirve para políticas ni normas" in database


def tool_results(ollama: FakeOllamaServer, call: int = 1) -> list[str]:
    """Lo que recibió el modelo de las tools, tal como lo vio en la llamada número `call` (desde 0)."""
    return [m["content"] for m in ollama.agent_requests[call]["messages"] if m["role"] == "tool"]


def test_model_gets_numbered_passages_with_header(
    con: duckdb.DuckDBPyConnection, ollama: FakeOllamaServer, rag_index: list[str]
) -> None:
    ollama.agent_answers = [
        search_documents_answer(SCHEDULE_AND_COMPENSATION),
        text_answer("De lunes a viernes de 9:00 a 20:00 [F1]."),
    ]

    respond(SCHEDULE_AND_COMPENSATION, con=con, session=C001)

    [passages] = tool_results(ollama)
    assert re.findall(r"^\[F(\d+)\] ", passages, re.MULTILINE) == ["1", "2", "3", "4", "5"]
    # Un documento de `empresa/`: cita, título, código, estado y fecha; debajo, su texto
    assert passages.startswith(
        "[F1] atencion_cliente.md · Canales y horarios · Atención al cliente (ATE-CLI-01) · estado: vigente · "
        "fecha: 01/03/2025\nTeléfono de atención al cliente de lunes a viernes de 9:00 a 20:00.\n\n"
    )
    # Una ley: cita y título
    assert (
        "] reglamento_ce_261_2004.pdf · pág. 4 · Reglamento (CE) 261/2004\nDerecho a compensación: los pasajeros "
        "recibirán 250 euros por vuelos de 1500 kilómetros o menos." in passages
    )
    # La búsqueda por defecto (Horizon), solo entre los documentos de público «cliente»
    assert rag_index == ["horizon"]
    assert "INT-ATE-01" not in passages
    assert "guardias" not in passages.lower()
