"""Reglas puras de la API (TRAVEL-014): la red de palabras de seguridad (AC-5)."""

import pytest

from app.domain.rules import limit_reached, mentions_danger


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
        # Sin tilde también
        "Denuncio una agresion",
        "Necesito una urgencia medica",
    ],
)
def test_danger_words_are_detected(message: str) -> None:
    assert mentions_danger(message)


@pytest.mark.parametrize(
    "message",
    [
        "¿Qué reservas tengo?",
        "Quiero cambiar el vuelo de mayo a Roma",
        # 112 dentro de otro número no es el teléfono de emergencias, ni «robo» dentro de «robot»
        "¿Cuándo sale el vuelo IB1122?",
        "La reserva R-1120 está pagada",
        "Pagué 1112 euros",
        "El robot de la web no me deja pagar",
    ],
)
def test_ordinary_messages_are_not_danger(message: str) -> None:
    assert not mentions_danger(message)


@pytest.mark.parametrize(("spent", "reached"), [(0, False), (49_999, False), (50_000, True), (50_500, True)])
def test_daily_token_limit(spent: int, reached: bool) -> None:
    assert limit_reached(spent, limit=50_000) is reached
