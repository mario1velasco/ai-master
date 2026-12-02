"""Rutas de la API del chat (FastAPI), como `app/main.py` de triage: validación y orquestación.

El LLM no vive aquí: cada turno lo contesta el paquete `agent/` (`PROYECTO.md` §7).
"""

from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request

from app import config
from app.dto import AlertsResponse, HealthResponse, MessageRequest, MessageResponse, TraceResponse
from app.middleware import api_event
from app.services import agent_service, alert_service, chat_service, trace_service
from contracts.errors import ComponentError

# Código HTTP de cada `ComponentError`, del agente o de la API (`ESTADO_HTTP` de `asistente/api.py` del tema 7 S3, con
# su 503 por defecto)
HTTP_STATUS = {
    "empty_question": 422,
    "unknown_client": 401,
    "session_belongs_to_another_client": 403,
    "session_not_found": 404,
    "daily_token_limit": 429,
    "turn_in_progress": 429,
    "ollama_unavailable": 503,
    "ollama_timeout": 504,
    "model_not_installed": 502,
    "ollama_error": 502,
}

app = FastAPI(title=config.APP_CONFIG["app"]["name"], version=config.APP_CONFIG["app"]["version"])
app.middleware("http")(api_event)


def require_client(x_client_id: Annotated[str | None, Header()] = None) -> str:
    """El cliente de la cabecera `X-Client-Id`, o 401: como `verify_api_key` (`Depends`) de `03_mi_api.py`, tema 3."""
    if x_client_id is None:
        detail = {"code": "missing_client", "component": "api", "message": "Falta la cabecera X-Client-Id."}
        raise HTTPException(status_code=401, detail=detail)
    return x_client_id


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
    client_id: Annotated[str, Depends(require_client)],
) -> MessageResponse:
    try:
        response = chat_service.process_message(session_id=session_id, client_id=client_id, request=request)
    except ComponentError as exc:
        http_request.state.error_code = exc.code  # para el evento `api` del middleware
        raise HTTPException(status_code=HTTP_STATUS.get(exc.code, 503), detail=exc.as_dict()) from exc
    # Para el evento `api` del middleware: solo el turno sabe si se escaló
    http_request.state.escalated = response.escalate_to_human
    http_request.state.escalation_reason = response.escalation_reason
    return response


@app.get("/sessions/{session_id}/trace", response_model=TraceResponse)
def read_session_trace(
    session_id: str, http_request: Request, client_id: Annotated[str, Depends(require_client)]
) -> TraceResponse:
    try:
        return trace_service.read_trace(session_id=session_id, client_id=client_id)
    except ComponentError as exc:
        http_request.state.error_code = exc.code  # para el evento `api` del middleware
        raise HTTPException(status_code=HTTP_STATUS.get(exc.code, 503), detail=exc.as_dict()) from exc


@app.get("/alerts", response_model=AlertsResponse)
def read_alerts() -> AlertsResponse:
    """Sin cliente: son métricas de todo el servicio, sin datos de nadie."""
    return AlertsResponse(alerts=alert_service.current_alerts())
