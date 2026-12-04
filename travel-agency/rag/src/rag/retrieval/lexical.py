"""La rama léxica (TRAVEL-019): BM25 propio, como `normalizar`, `tokens`, `STOP` y `palabras` de `12_buscar.py`.

Clava códigos y nombres («261/2004», «POL-CAN-2025-02»); no entiende sinónimos (eso es la rama densa).
"""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

# Las palabras vacías de `STOP` de clase: no distinguen un fragmento de otro.
STOP = set(
    """a al algo como con de del el en es esa ese esta este fue ha han hay la las le les lo los mas me mi muy
no o para pero por que qué se si sin sobre su sus te tu un una uno unos y ya cual cuál cuando cuándo cuanto cuánto
cuantos cuántos donde dónde quien quién""".split()
)
# Parámetros de `palabras()` de clase.
K1 = 1.5
B = 0.75


def normalize(text: str) -> str:
    """En minúscula y sin tildes (`normalizar` de clase)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


# Una palabra: letras, cifras y «_», unidas por «-» (la regex de `tokens` de clase) o por «/». Desvío: la de clase parte
# «261/2004» en «261» y «2004», y BM25 deja de clavar los códigos legales (fila 8 de `AGENTS.md`, AC-6 de TRAVEL-019).
WORD = re.compile(r"[a-z0-9_]+(?:[-/][a-z0-9_]+)*")


def tokens(text: str) -> list[str]:
    """Las palabras que cuentan para BM25 (`tokens` de clase)."""
    return [w for w in WORD.findall(normalize(text)) if w not in STOP]


@dataclass(frozen=True, slots=True)
class Bm25:
    """Las estadísticas de palabras de todo el corpus (`Buscador.__init__` de clase), por posición del fragmento."""

    docs: list[list[str]]
    tf: list[Counter[str]]
    idf: dict[str, float]
    mean_length: float


def build_bm25(texts: list[str]) -> Bm25:
    docs = [tokens(t) for t in texts]
    df = Counter(w for d in docs for w in set(d))
    n = len(docs)
    idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
    return Bm25(docs, [Counter(d) for d in docs], idf, sum(len(d) for d in docs) / n)


def lexical_search(bm25: Bm25, question: str, k: int, allowed: list[int] | None = None) -> list[tuple[int, float]]:
    """Las `k` posiciones con más puntos BM25 (`palabras` de clase); solo las que tienen alguno. Con `allowed`, solo
    esas posiciones (el mismo prefiltro que la rama densa); las estadísticas siguen siendo las de todo el corpus."""
    q = tokens(question)
    points = {}
    for i in range(len(bm25.tf)) if allowed is None else allowed:
        tf = bm25.tf[i]
        length = len(bm25.docs[i])
        s = sum(
            bm25.idf.get(w, 0) * tf[w] * (K1 + 1) / (tf[w] + K1 * (1 - B + B * length / bm25.mean_length))
            for w in q
            if w in tf
        )
        if s > 0:
            points[i] = s
    return sorted(points.items(), key=lambda x: -x[1])[:k]
