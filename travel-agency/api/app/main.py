"""Rutas de la API del chat (FastAPI), como `app/main.py` de triage: validación y orquestación.

El LLM no vive aquí: cada turno lo contesta el paquete `agent/` (`PROYECTO.md` §7).
"""

from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse

from app import config
from app.domain.alerts import MESSAGES_ENDPOINT
from app.dto import AlertsResponse, HealthResponse, MessageRequest, MessageResponse, TraceResponse
from app.middleware import api_event
from app.services import agent_service, alert_service, chat_service, trace_service
from contracts.errors import ComponentError

# Código HTTP de cada `ComponentError`, del agente o de la API (`ESTADO_HTTP` de `asistente/api.py` del tema 7 S3, con
# su 503 por defecto)
HTTP_STATUS = {
    "missing_client": 401,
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

app = FastAPI(title=config.APP_NAME, version=config.APP_VERSION)
app.middleware("http")(api_event)


@app.exception_handler(ComponentError)
async def component_error(request: Request, exc: ComponentError) -> JSONResponse:
    """Un `ComponentError`, del agente o de la API, como respuesta HTTP con su código (`error_componente` de
    `asistente/api.py` del tema 7 S3) y el cuerpo de triage (`{"detail": …}`, desvío 12)."""
    request.state.error_code = exc.code  # para el evento `api` del middleware
    return JSONResponse(status_code=HTTP_STATUS.get(exc.code, 503), content={"detail": exc.as_dict()})


def require_client(x_client_id: Annotated[str | None, Header()] = None) -> str:
    """El cliente de la cabecera `X-Client-Id`, o 401: como `verify_api_key` (`Depends`) de `03_mi_api.py`, tema 3."""
    if x_client_id is None:
        raise ComponentError("missing_client", "api", "Falta la cabecera X-Client-Id.")
    return x_client_id


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=config.APP_NAME,
        app_version=config.APP_VERSION,
        use_mock=config.USE_MOCK_AGENT,
        rules_version=config.RULES_VERSION,
        **agent_service.health(),
    )


@app.post(MESSAGES_ENDPOINT, response_model=MessageResponse)
def post_message(
    session_id: str,
    request: MessageRequest,
    http_request: Request,
    client_id: Annotated[str, Depends(require_client)],
) -> MessageResponse:
    response = chat_service.process_message(session_id=session_id, client_id=client_id, request=request)
    # Para el evento `api` del middleware: solo el turno sabe si se escaló
    http_request.state.escalation_reason = response.escalation_reason
    return response


@app.get("/sessions/{session_id}/trace", response_model=TraceResponse)
def read_session_trace(session_id: str, client_id: Annotated[str, Depends(require_client)]) -> TraceResponse:
    return trace_service.read_trace(session_id=session_id, client_id=client_id)


@app.get("/alerts", response_model=AlertsResponse)
def read_alerts() -> AlertsResponse:
    """Sin cliente: son métricas de todo el servicio, sin datos de nadie."""
    return AlertsResponse(alerts=alert_service.current_alerts())
