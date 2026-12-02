"""Reglas de negocio de la API, puras (sin HTTP ni estado), como `domain/business_rules.py` de triage.

Cuándo un turno pasa a una persona del equipo, como `requires_human_review` → `send_to_human_review` de triage.
"""

import re
from collections.abc import Iterable

from contracts.agent import AgentStatus
from contracts.metrics import BaseMetrics, EscalationReason, LlmCallMetrics

# Red de seguridad que no depende del modelo, como `PELIGRO` de `agente/grafo.py` de Ondo (tema 10): estas palabras
# siempre son un caso de seguridad. Trozos de palabra, sin distinguir mayúsculas (acordadas con Mario el 2026-12-02).
# Desvío: con o sin tilde, y «robo» y «112» como palabra suelta, para que no salten con «robot», el vuelo IB1122 o la
# reserva R-1120.
DANGER = re.compile(
    r"accidente|herid|hospital|emergencia|urgencia m[eé]dica|ambulancia|robos?\b|robad|atraco|agresi[oó]n|"
    r"incendio|fuego|terremoto|evacua|atentado|\b112\b",
    re.IGNORECASE,
)

# Desvío 5: mensaje fijo (Ondo lo redacta con el modelo) y sin crear caso (no hay dónde guardarlo)
SAFETY_MESSAGE = (
    "Si estás en peligro o hay heridos, llama ya al 112 o al número de emergencias del país. Paso tu consulta a una "
    "persona del equipo con prioridad."
)


def mentions_danger(message: str) -> bool:
    """True si el mensaje habla de un peligro: se escala sin llamar al agente (`PELIGRO.search(texto)` de Ondo)."""
    return DANGER.search(message) is not None


def escalation_reason(status: AgentStatus) -> EscalationReason | None:
    """Por qué se escala el turno, o None si no se escala.

    Límite de pasos: el agente no ha podido terminar y ya se lo ha dicho al cliente con su mensaje fijo («Te paso con
    un compañero», tema 8 S2); `servidor_webhook.py` del tema 8 S6 también pasa a un humano si el agente falla.
    """
    if status is AgentStatus.recursion_limit_reached:
        return EscalationReason.step_limit
    return None


def limit_reached(spent: int, limit: int) -> bool:
    """True si el cliente ya gastó hoy su límite: el siguiente turno no llega al agente (429).

    Se mira antes del turno: el turno que lo cruza se contesta entero y cuenta todo lo que gastó.
    """
    return spent >= limit


def llm_tokens(events: Iterable[BaseMetrics]) -> int:
    """Los tokens que cuentan para el límite y la alerta (LLM10): los de las llamadas al modelo, entrada más salida."""
    return sum(m.total_tokens or 0 for m in events if isinstance(m, LlmCallMetrics))
