"""Reglas puras de la API (TRAVEL-014): la red de palabras de seguridad (AC-5)."""

import pytest

from app.domain.rules import mentions_danger


@pytest.mark.parametrize(
    "message",
    [
        "Hemos tenido un ACCIDENTE en el traslado",
        "Mi marido está herido",
        "Estamos en el hospital de Lisboa",
        "Es una emergencia",
        "Necesito una urgencia médica",
        "Ha venido la ambulancia",
        "Me han robado la cartera",
        "Ha habido un robo en el hotel",
        "Sufrimos un atraco",
        "Denuncio una agresión",
        "Hay un incendio en el edificio",
        "Sale fuego de la cocina",
        "Ha habido un terremoto",
        "Nos están evacuando del hotel",
        "Ha habido un atentado",
        "He llamado al 112",
    ],
)
def test_danger_words_are_detected(message: str) -> None:
    assert mentions_danger(message)


@pytest.mark.parametrize("message", ["¿Qué reservas tengo?", "Quiero cambiar el vuelo de mayo a Roma"])
def test_ordinary_messages_are_not_danger(message: str) -> None:
    assert not mentions_danger(message)
