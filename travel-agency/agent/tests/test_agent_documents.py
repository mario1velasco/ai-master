"""La tool `search_documents` en el agente (ticket TRAVEL-021, fase 8): buscar en los documentos, citar los pasajes,
el umbral de la nota y las guardas comunes a todas las tools.

La sesión es de C-001 (datos de `database/fixtures/`). El modelo es el Ollama falso (`ollama`), con el guion de cada
test.
"""

import duckdb
from fake_ollama_server import FakeOllamaServer, text_answer

from agent import respond
from contracts.agent import Session

C001 = Session(client_id="C-001")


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
