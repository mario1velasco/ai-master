"""Reglas de negocio de la API, puras (sin HTTP ni estado), como `domain/business_rules.py` de triage.

Cuándo un turno pasa a una persona del equipo, como `requires_human_review` → `send_to_human_review` de triage.
"""

from contracts.agent import AgentStatus
from contracts.metrics import EscalationReason


def escalation_reason(status: AgentStatus) -> EscalationReason | None:
    """Por qué se escala el turno, o None si no se escala.

    Límite de pasos: el agente no ha podido terminar y ya se lo ha dicho al cliente con su mensaje fijo («Te paso con
    un compañero», tema 8 S2); `servidor_webhook.py` del tema 8 S6 también pasa a un humano si el agente falla.
    """
    if status is AgentStatus.recursion_limit_reached:
        return EscalationReason.step_limit
    return None
