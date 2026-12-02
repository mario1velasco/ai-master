"""Rutas de la API del chat (FastAPI), como `app/main.py` de triage: validación y orquestación.

El LLM no vive aquí: cada turno lo contesta el paquete `agent/` (`PROYECTO.md` §7).
"""

from typing import Annotated

from fastapi import FastAPI, Header

from app import config
from app.dto import MessageRequest, MessageResponse
from app.services import chat_service

app = FastAPI(title=config.APP_CONFIG["app"]["name"], version=config.APP_CONFIG["app"]["version"])


@app.post("/sessions/{session_id}/messages", response_model=MessageResponse)
def post_message(session_id: str, request: MessageRequest, x_client_id: Annotated[str, Header()]) -> MessageResponse:
    return chat_service.process_message(session_id=session_id, client_id=x_client_id, request=request)
