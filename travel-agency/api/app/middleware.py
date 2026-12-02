"""El evento `api` de cada petición (`ApiMetrics`), raíz de su traza.

Es lo que hacían `build_observability_event` + `write_jsonl` en triage, con `span()` (desvío 7). Desvío 17: un
middleware HTTP en vez de un evento en cada ruta (en clase solo hay middleware de CORS, `03_mi_api.py` del tema 3),
para que todas las peticiones dejen su evento, también los 422 de Pydantic y los 404.
"""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from contracts.metrics import ApiMetrics, Component, Status
from telemetry import Span, span


async def api_event(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Abre el span raíz, deja correr la ruta (el agente cuelga de él) y lo cierra con lo que pasó."""
    with span("api.request", component=Component.api, metrics_cls=ApiMetrics) as s:
        try:
            response = await call_next(request)
        except Exception:
            # Un error inesperado (no un ComponentError): el cliente recibe un 500 y el evento tiene que decirlo, o la
            # alerta de disponibilidad no lo vería. `span` ya apunta el error y su tipo al salir
            _fill_api_metrics(s, request, Response(status_code=500))
            raise
        _fill_api_metrics(s, request, response)
    return response


def _fill_api_metrics(s: Span, request: Request, response: Response) -> None:
    """Nombre, estado y campos de `ApiMetrics` de la petición ya respondida, con el código y los tamaños reales.

    No guarda el texto del mensaje ni el cliente: solo la ruta, la sesión y lo que la ruta deja en `request.state`.
    """
    route = request.scope.get("route")
    s.name = f"api.{getattr(route, 'name', 'unknown')}"
    # Un 5xx es un fallo de la API o de lo que necesita (Ollama): error, con el código del agente si lo hay. Un 4xx es
    # un fallo del cliente: el evento queda ok, con su `status_code`
    if response.status_code >= 500:
        s.status = Status.error
        s.error_type = getattr(request.state, "error_code", f"http_{response.status_code}")
    s.fields = {
        "endpoint": getattr(route, "path", request.url.path),
        "http_method": request.method,
        "status_code": response.status_code,
        "session_id": request.path_params.get("session_id"),
        "request_bytes": int(request.headers.get("content-length", 0)),
        "response_bytes": int(response.headers.get("content-length", 0)),
        "escalated": getattr(request.state, "escalation_reason", None) is not None,
        "escalation_reason": getattr(request.state, "escalation_reason", None),
    }
