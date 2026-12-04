"""La rama léxica (TRAVEL-019): BM25 propio, como `normalizar`, `tokens`, `STOP` y `palabras` de `12_buscar.py`.

Busca por palabras exactas: clava códigos y nombres («261/2004», «POL-CAN-2025-02»), pero no entiende sinónimos (eso
lo hace la rama densa). BM25 puntúa más un fragmento cuantas más veces sale una palabra de la pregunta, sobre todo si
es una palabra rara en el corpus, y menos cuanto más largo es el fragmento.
"""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

# Palabras vacías (`STOP` de clase): salen en casi todos los fragmentos, así que no distinguen uno de otro.
STOPWORDS = set(
    """a al algo como con de del el en es esa ese esta este fue ha han hay la las le les lo los mas me mi muy
no o para pero por que qué se si sin sobre su sus te tu un una uno unos y ya cual cuál cuando cuándo cuanto cuánto
cuantos cuántos donde dónde quien quién""".split()
)
# Los dos parámetros de BM25, con los valores de `palabras()` de clase:
# K1: cuánto cuenta repetir una palabra (a partir de unas pocas veces, repetirla más casi no suma).
K1 = 1.5
# B: cuánto se castiga un fragmento por ser más largo que la media (0 = nada, 1 = del todo).
B = 0.75

# Una palabra: letras, cifras y «_», unidas por «-» (la regex de `tokens` de clase) o por «/». Desvío: la de clase parte
# «261/2004» en «261» y «2004», y BM25 deja de clavar los códigos legales (fila 8 de `AGENTS.md`, AC-6 de TRAVEL-019).
WORD_PATTERN = re.compile(r"[a-z0-9_]+(?:[-/][a-z0-9_]+)*")


def normalize(text: str) -> str:
    """El texto en minúscula y sin tildes, para que «Cancelación» y «cancelacion» sean la misma palabra
    (`normalizar` de clase)."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def tokenize(text: str) -> list[str]:
    """Las palabras de un texto que cuentan para BM25: normalizadas y sin palabras vacías (`tokens` de clase)."""
    return [word for word in WORD_PATTERN.findall(normalize(text)) if word not in STOPWORDS]


@dataclass(frozen=True, slots=True)
class Bm25:
    """Lo que BM25 necesita saber del corpus, calculado una vez al cargar el índice (`Buscador.__init__` de clase).
    Las listas van por posición del fragmento: la i es el fragmento i del índice."""

    chunk_words: list[list[str]]  # las palabras de cada fragmento
    word_counts: list[Counter[str]]  # cuántas veces sale cada palabra en cada fragmento
    rarity: dict[str, float]  # IDF: más alto cuanto menos fragmentos tienen la palabra
    average_length: float  # palabras por fragmento, de media


def build_bm25(texts: list[str]) -> Bm25:
    """Las estadísticas de BM25 de una lista de textos (los `indexed_text` de los fragmentos)."""
    chunk_words = [tokenize(text) for text in texts]
    # En cuántos fragmentos sale cada palabra (una vez por fragmento, aunque se repita).
    chunks_with_word = Counter(word for words in chunk_words for word in set(words))
    total_chunks = len(chunk_words)
    rarity = {
        word: math.log(1 + (total_chunks - count + 0.5) / (count + 0.5)) for word, count in chunks_with_word.items()
    }
    average_length = sum(len(words) for words in chunk_words) / total_chunks
    return Bm25(chunk_words, [Counter(words) for words in chunk_words], rarity, average_length)


def lexical_search(
    bm25: Bm25, question: str, k: int, allowed_positions: list[int] | None = None
) -> list[tuple[int, float]]:
    """Los `k` fragmentos con más puntos BM25 para la pregunta, como (posición, puntos), de más a menos (`palabras` de
    clase). Solo salen los que comparten alguna palabra con la pregunta. Con `allowed_positions`, solo se miran esos
    fragmentos (el filtro de público); las estadísticas siguen siendo las de todo el corpus."""
    question_words = tokenize(question)
    positions = range(len(bm25.word_counts)) if allowed_positions is None else allowed_positions
    scores: dict[int, float] = {}
    for position in positions:
        counts = bm25.word_counts[position]
        # 1 si el fragmento mide la media; más si es más largo (y entonces cada aparición cuenta menos).
        length_factor = 1 - B + B * len(bm25.chunk_words[position]) / bm25.average_length
        score = sum(
            bm25.rarity[word] * counts[word] * (K1 + 1) / (counts[word] + K1 * length_factor)
            for word in question_words
            if word in counts
        )
        if score > 0:
            scores[position] = score
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)[:k]
