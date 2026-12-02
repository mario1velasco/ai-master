"""Rutas de la API del chat (FastAPI), como `app/main.py` de triage: validación y orquestación.

El LLM no vive aquí: cada turno lo contesta el paquete `agent/` (`PROYECTO.md` §7).
"""

from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Request

from app import config
from app.dto import HealthResponse, MessageRequest, MessageResponse
from app.middleware import api_event
from app.services import agent_service, chat_service
from contracts.errors import ComponentError

# Código HTTP de cada `ComponentError`, del agente o de la API (`ESTADO_HTTP` de `asistente/api.py` del tema 7 S3, con
# su 503 por defecto)
HTTP_STATUS = {
    "empty_question": 422,
    "unknown_client": 401,
    "session_belongs_to_another_client": 403,
    "ollama_unavailable": 503,
    "ollama_timeout": 504,
    "model_not_installed": 502,
    "ollama_error": 502,
}

app = FastAPI(title=config.APP_CONFIG["app"]["name"], version=config.APP_CONFIG["app"]["version"])
app.middleware("http")(api_event)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=config.APP_CONFIG["app"]["name"],
        app_version=config.APP_CONFIG["app"]["version"],
        use_mock=config.USE_MOCK_AGENT,
        rules_version=config.APP_CONFIG["versions"]["rules_version"],
        **agent_service.health(),
    )


@app.post("/sessions/{session_id}/messages", response_model=MessageResponse)
def post_message(
    session_id: str,
    request: MessageRequest,
    http_request: Request,
    x_client_id: Annotated[str | None, Header()] = None,
) -> MessageResponse:
    if x_client_id is None:
        detail = {"code": "missing_client", "component": "api", "message": "Falta la cabecera X-Client-Id."}
        raise HTTPException(status_code=401, detail=detail)
    try:
        response = chat_service.process_message(session_id=session_id, client_id=x_client_id, request=request)
    except ComponentError as exc:
        http_request.state.error_code = exc.code  # para el evento `api` del middleware
        raise HTTPException(status_code=HTTP_STATUS.get(exc.code, 503), detail=exc.as_dict()) from exc
    # Para el evento `api` del middleware: solo el turno sabe si se escaló
    http_request.state.escalated = response.escalate_to_human
    http_request.state.escalation_reason = response.escalation_reason
    return response
