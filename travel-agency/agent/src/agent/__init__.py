"""Agente: decide dónde buscar, combina y redacta."""

from agent.model import base_url
from agent.prompt import PROMPT_VERSION
from agent.respond import respond

# `PROMPT_VERSION` y `base_url` los usa la API en su `/health` (TRAVEL-014)
__all__ = ["PROMPT_VERSION", "base_url", "respond"]
__version__ = "0.1.0"
