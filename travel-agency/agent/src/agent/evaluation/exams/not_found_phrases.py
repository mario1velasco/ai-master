"""Las formas de decir «no lo encuentro» en `must_contain` de los casos de dato que no existe (TRAVEL-012).

`contains_any()` busca trozos de texto normalizado (sin tildes ni mayúsculas), así que basta con la raíz de la
palabra: «no se» + «encontr» acepta «no se encontró» y «no se encontraron», y «no se ha» + «encontr», «no se ha
encontrado». La
línea base del 28-11 suspendió P29, P30 y E05 con respuestas buenas («No se encontró información…», «No se puede
obtener…») porque la lista a mano no las tenía.

Se ejecuta a mano y reescribe la batería con el mismo formato (un caso por línea). Las formas que ya tenía cada caso se
quedan al final, así que ejecutarlo dos veces da lo mismo:

    uv run python agent/src/agent/evaluation/exams/not_found_phrases.py
"""

import json
from pathlib import Path

BATTERY = Path(__file__).with_name("battery.json")
CASES = ["P29", "P30", "E05"]

NEGATIONS = [
    "no",
    "no se",
    "no se ha",
    "no he",
    "no hemos",
    "no lo",
    "no la",
    "no consigo",
    "no es posible",
    "no fue posible",
]
STEMS = ["encontr", "pued", "exist", "aparec", "figur", "const", "dispon", "localiz", "obten", "registr"]


def phrases() -> list[str]:
    """Cada negación con cada raíz: «no se encontr», «no hemos localiz», «no es posible obten»…"""
    return [f"{negation} {stem}" for negation in NEGATIONS for stem in STEMS]


def main() -> None:
    cases = json.loads(BATTERY.read_text(encoding="utf-8"))
    generated = phrases()
    for case in cases:
        if case["id"] in CASES:
            case["must_contain"] = generated + [p for p in case["must_contain"] if p not in generated]
    lines = ",\n".join(f"  {json.dumps(case, ensure_ascii=False)}" for case in cases)
    BATTERY.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"{len(generated)} formas en {', '.join(CASES)}")


if __name__ == "__main__":
    main()
