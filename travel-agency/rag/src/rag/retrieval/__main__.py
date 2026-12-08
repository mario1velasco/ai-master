"""Comando para probar una búsqueda: `python -m rag.retrieval "pregunta"` (desde `travel-agency/`).

Como `main()` de `12_buscar.py` del tema 7 S2 con `--corto`: el ranking, con la cita, la puntuación, si la fuente es
fiable y el puesto de cada pasaje en cada rama (por significado y por palabras), para ver por qué sale cada uno.
Desvíos: `print` en vez de `rich` (como `python -m rag.chunking` y `rag.indexing`), y el puesto en cada rama viene en
el propio pasaje (`dense_rank`, `lexical_rank`) en vez de volver a buscar en cada lista.

Ejemplos:
    uv run python -m rag.retrieval "¿Qué compensación tengo si el vuelo llega 4 horas tarde?"
    uv run python -m rag.retrieval "artículo 7 del 261/2004" --mode lexical --reranker none
    uv run python -m rag.retrieval "¿Cuánto me devuelven si cancelo?" --audience cliente -k 8
"""

import argparse
import sys
from pathlib import Path
from typing import get_args

from contracts.errors import ComponentError
from contracts.rag import Mode, RagHit, RagResult, Reranker
from rag.constants import INDEX_DIR
from rag.retrieval.lexical import tokenize
from rag.retrieval.search import DEFAULT_RERANKER, TOP_K, search


def rank_cell(rank: int | None, missing: str) -> str:
    """Un puesto como en la tabla de clase: «3º», o `missing` si no salió en esa lista."""
    return f"{rank}º" if rank else missing


def hit_row(position: int, hit: RagHit) -> str:
    """Una fila del ranking: puesto, puntuación, fiable, puesto en cada rama, puesto antes del reranker y cita."""
    score = "+ añadido" if hit.score is None else f"{hit.score:.4f}"
    trusted = "sí" if hit.trusted else "no fiable"
    return (
        f"{position:>2}  {score:>10}  {trusted:<9}  {rank_cell(hit.dense_rank, '—'):>11}  "
        f"{rank_cell(hit.lexical_rank, 'no sale'):>8}  {rank_cell(hit.initial_rank, '—'):>5}  {hit.citation}"
    )


def print_result(result: RagResult, audience: str | None) -> None:
    """El ranking de una búsqueda, con sus avisos y sus tiempos."""
    words = " ".join(sorted(set(tokenize(result.question)))) or "—"
    print(f"«{result.question}» · búsqueda {result.mode} · reranker {result.reranker} · público {audience or 'todo'}")
    print(f"palabras que busca BM25: {words}   (sin «de», «el», «qué»…: no distinguen)\n")
    print(" #  puntuación  fiable     significado  palabras  antes  cita")
    for position, hit in enumerate(result.hits, start=1):
        print(hit_row(position, hit))
    if not result.hits:
        print("   (ningún pasaje)")
    for warning in result.warnings:
        print(f"\n⚠ {warning}")
    if result.metrics:
        m = result.metrics
        rerank = f" · reranker {m.rerank_ms} ms" if m.rerank_ms is not None else ""
        print(f"\n{m.latency_ms} ms en total (búsqueda {m.search_ms} ms{rerank}) · {m.candidate_count} candidatos")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Prueba una búsqueda en el índice del RAG (TRAVEL-019).")
    parser.add_argument("question", help="La pregunta, entre comillas.")
    parser.add_argument("--mode", choices=get_args(Mode), default="hybrid")
    parser.add_argument("--reranker", choices=get_args(Reranker), default=DEFAULT_RERANKER)
    parser.add_argument("-k", type=int, default=TOP_K, help="Cuántos pasajes enseñar.")
    parser.add_argument("--audience", choices=["cliente", "interno"], help="Buscar solo en ese público.")
    parser.add_argument(
        "--no-current", action="store_true", help="No añadir el vigente de un documento sustituido (--sin-vigentes)."
    )
    parser.add_argument("--index", type=Path, default=INDEX_DIR, help="Carpeta del índice.")
    args = parser.parse_args(argv)
    try:
        result = search(
            args.question,
            mode=args.mode,
            reranker=args.reranker,
            k=args.k,
            add_current=not args.no_current,
            audience=args.audience,
            index_dir=args.index,
        )
    except ComponentError as exc:  # Como `python -m text2sql`: el código y el mensaje, sin traza de Python
        print(f"[ERROR] {exc.code}: {exc.message}", file=sys.stderr)
        raise SystemExit(1) from None
    print_result(result, args.audience)


if __name__ == "__main__":
    main()
