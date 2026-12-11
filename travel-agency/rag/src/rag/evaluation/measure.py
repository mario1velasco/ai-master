"""Medir la búsqueda en cada etapa y calcular sus métricas.

Como `evaluar_recuperacion` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`:
por cada etapa, cuántas preguntas tienen la fuente esperada entre los `k` primeros (`aciertos`) y el MRR (la media de
1/puesto, 0 si no sale). Desvío del ticket: también Hit@20, que dice si el reranker tenía la fuente entre sus
candidatos.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any

from contracts.rag import Mode, RagHit, Reranker
from evaluation import print_breakdown
from rag import embeddings
from rag.evaluation.evaluate import matches, rank_of
from rag.retrieval import rerank
from rag.retrieval.rerank import CANDIDATES
from rag.retrieval.search import TOP_K, search


@dataclass(frozen=True, slots=True)
class Stage:
    """Una etapa del examen: cómo se busca (modo y reranker) y cómo se llama en el informe."""

    name: str  # en el código y en el JSON
    label: str  # en la pantalla
    mode: Mode
    reranker: Reranker


# Las 7 etapas, de la más sencilla a la más completa (en clase, los `MODOS` de cada modelo de embeddings).
STAGES = (
    Stage("bm25", "BM25", "lexical", "none"),
    Stage("dense", "denso", "dense", "none"),
    Stage("hybrid", "híbrido", "hybrid", "none"),
    Stage("hybrid_minilm", "híbrido + mMiniLM", "hybrid", "minilm"),
    Stage("hybrid_bge", "híbrido + bge", "hybrid", "bge"),
    # TRAVEL-022: dos rerankers pequeños para la CPU (desvío, Mario 2026-12-08).
    Stage("hybrid_hs", "híbrido + hs-rerank-1", "hybrid", "hs"),
    Stage("hybrid_horizon", "híbrido + Horizon", "hybrid", "horizon"),
)
STAGES_BY_NAME = {stage.name: stage for stage in STAGES}
# Las que se miden sin `--stages` (TRAVEL-022, Mario 2026-12-08): el híbrido y los 3 rerankers que tardan ~5 s o
# menos. bge (25 s por pregunta), BM25 y denso siguen disponibles con `--stages`.
DEFAULT_STAGES = ("hybrid", "hybrid_minilm", "hybrid_hs", "hybrid_horizon")
# Se busca solo entre lo que puede ver el cliente, como buscará el agente (desvío del ticket: clase no tiene público).
AUDIENCE = "cliente"
# Caracteres del texto de cada pasaje que se guardan en el JSON: bastan para ver de qué habla.
ANSWER_TEXT_CHARS = 200
# La etapa de la que salen los candidatos de los rerankers, y las etapas que los reordenan: su Hit@20 es el de ella.
CANDIDATES_STAGE = "hybrid"
RERANKED_STAGES = tuple(stage.name for stage in STAGES if stage.reranker != "none")


def is_off_topic(question: Mapping[str, Any]) -> bool:
    """¿Es una pregunta fuera de tema? (TRAVEL-021): no tiene fuentes, porque nada del corpus la responde. Como las
    `sin_respuesta` de rag-tenerife, no cuenta en los aciertos de las que sí tienen respuesta; de ella se mira la nota
    de su mejor pasaje, para calibrar el umbral del agente («mejora propuesta 2»)."""
    return not question["sources"]


@dataclass(slots=True)
class StageRun:
    """Lo que sale de buscar las preguntas en una etapa: el puesto de la fuente esperada en cada una, los 5 pasajes
    que salieron y los ms."""

    # id de la pregunta → puesto (None: no salió); solo las que tienen fuentes (no las fuera de tema)
    ranks: dict[str, int | None] = field(default_factory=dict)
    # id de la pregunta → la nota del primer pasaje que salió (el mejor; None sin pasajes o si no tiene nota), de todas
    first_scores: dict[str, float | None] = field(default_factory=dict)
    search_ms: float = 0.0  # la suma de lo que tardan sus búsquedas
    # id de la pregunta → los 5 pasajes que salieron, como los guarda el JSON (`passage_answer`)
    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


def ranks_within(ranks: Iterable[int | None], top: int) -> list[int]:
    """Los puestos que caen entre los `top` primeros (None es que no salió)."""
    return [rank for rank in ranks if rank is not None and rank <= top]


def is_hit(rank: int | None) -> bool:
    """¿La fuente esperada sale entre los 5 primeros? (`rank` None: no salió)."""
    return rank is not None and rank <= TOP_K


def stage_metrics(
    stage: str, ranks: Mapping[str, int | None], candidate_ranks: Mapping[str, int | None] | None
) -> dict[str, Any]:
    """Las métricas de una etapa a partir del puesto de la fuente esperada en cada pregunta (`ranks`, id → puesto).

    `candidate_ranks` son los puestos entre los 20 candidatos de los que sale Hit@20: los de la propia etapa o, si
    tiene reranker, los del híbrido; None si no se midieron (Hit@20 queda en None).
    """
    question_count = len(ranks)
    hit_ranks = ranks_within(ranks.values(), TOP_K)
    return {
        "stage": stage,
        "hits_at_5": len(hit_ranks),
        "total": question_count,
        "mrr": round(sum(1 / rank for rank in hit_ranks) / question_count, 3) if question_count else 0.0,
        "hits_at_20": None if candidate_ranks is None else len(ranks_within(candidate_ranks.values(), CANDIDATES)),
    }


def compute_metrics(ranks_by_stage: Mapping[str, Mapping[str, int | None]]) -> list[dict[str, Any]]:
    """Las métricas de cada etapa medida (`filas` de `evaluar_recuperacion`), en el mismo orden."""
    return [
        stage_metrics(
            stage,
            ranks,
            ranks_by_stage.get(CANDIDATES_STAGE) if stage in RERANKED_STAGES else ranks,
        )
        for stage, ranks in ranks_by_stage.items()
    ]


def load_models(stages: Iterable[Stage]) -> None:
    """Carga los modelos antes de cronometrar: en clase, `Buscador(modelo)` los carga fuera de `t0`. Aquí se cargan en
    la primera búsqueda, y la primera etapa llevaría ~12 s de más."""
    print("   Cargando modelos…")
    embeddings.load_model()
    for stage in stages:
        if stage.reranker != "none":
            rerank.load_model(stage.reranker)


def search_stage(question: str, stage: Stage, index_dir: Path) -> list[RagHit]:
    """Los pasajes de la etapa, solo de `AUDIENCE` y sin añadir vigentes (`vigentes=False` de clase). Sin reranker, los
    20 primeros (de ahí sale Hit@20); con reranker, los 5 que devuelve."""
    top = CANDIDATES if stage.reranker == "none" else TOP_K
    result = search(
        question,
        mode=stage.mode,
        reranker=stage.reranker,
        k=top,
        add_current=False,
        audience=AUDIENCE,
        index_dir=index_dir,
    )
    return result.hits


def passage_answer(hit: RagHit, sources: list[str]) -> dict[str, Any]:
    """Un pasaje que salió, como se guarda en el JSON: su cita, si es de alguna fuente esperada, la nota con la que
    salió en la etapa y el principio de su texto (sin saltos de línea), para juzgarlo sin volver a buscar."""
    return {
        "passage": hit.citation,
        "expected": any(matches(hit, source) for source in sources),
        "score": None if hit.score is None else round(hit.score, 4),
        "text": " ".join(hit.text.split())[:ANSWER_TEXT_CHARS],
    }


def rank_text(rank: int | None) -> str:
    """Un puesto en la pantalla: «3º», o «—» si no salió."""
    return "—" if rank is None else f"{rank}º"


def run_stages(
    questions: list[dict[str, Any]], index_dir: Path, stages: Iterable[Stage] = STAGES
) -> dict[str, StageRun]:
    """Busca cada pregunta en cada etapa y apunta el puesto de su fuente esperada (`evaluar_recuperacion`). Desvío:
    pregunta a pregunta (en clase, etapa a etapa), para enseñar una línea por pregunta mientras mide; por eso los ms
    se cuentan búsqueda a búsqueda."""
    stages = tuple(stages)
    load_models(stages)
    runs = {stage.name: StageRun() for stage in stages}
    for question in questions:
        for stage in stages:
            stage_run = runs[stage.name]
            started = perf_counter()
            hits = search_stage(question["question"], stage, index_dir)
            stage_run.search_ms += (perf_counter() - started) * 1000
            stage_run.first_scores[question["id"]] = hits[0].score if hits else None
            stage_run.answers[question["id"]] = [passage_answer(hit, question["sources"]) for hit in hits[:TOP_K]]
            if not is_off_topic(question):
                stage_run.ranks[question["id"]] = rank_of(hits, question["sources"])
        if is_off_topic(question):
            scores_text = " · ".join(
                f"{stage.label} {score_text(runs[stage.name].first_scores[question['id']])}" for stage in stages
            )
            print(f"  {question['id']}  fuera de tema · {scores_text}")
            continue
        ranks_text = " · ".join(
            f"{stage.label} {rank_text(runs[stage.name].ranks[question['id']])}" for stage in stages
        )
        print(f"  {question['id']}  {ranks_text}")
    return runs


def score_text(score: float | None) -> str:
    """Una nota en la pantalla, con 3 decimales, o «—» si no hay."""
    return "—" if score is None else f"{score:.3f}"


def threshold_scores(run: StageRun) -> dict[str, Any]:
    """Lo que hace falta para elegir el umbral en una etapa con reranker (TRAVEL-021): la nota del primer pasaje de
    cada pregunta fuera de tema y la más baja de las preguntas que aciertan (el «Nota del 1º cuando acierta (la más
    baja)» de `resultados_analisis.md`). Un umbral por encima de esta cortaría algún acierto."""
    hit_scores = [
        (question_id, run.first_scores[question_id])
        for question_id, rank in run.ranks.items()
        if is_hit(rank) and run.first_scores[question_id] is not None
    ]
    lowest = min(hit_scores, key=lambda item: item[1], default=None)
    return {
        "lowest_hit_score": None if lowest is None else {"question": lowest[0], "score": lowest[1]},
        "off_topic_scores": {
            question_id: score for question_id, score in run.first_scores.items() if question_id not in run.ranks
        },
    }


def stage_rows(runs: dict[str, StageRun]) -> dict[str, dict[str, Any]]:
    """Una fila por etapa, con su nombre como clave, como las `filas` de clase: su etiqueta, sus métricas, los ms por
    pregunta y los ids de las preguntas que fallan (la fuente esperada no sale entre los 5 primeros), como los `fallos`
    de clase."""
    rows = {}
    for metrics in compute_metrics({name: run.ranks for name, run in runs.items()}):
        stage_name = metrics.pop("stage")
        run = runs[stage_name]
        rows[stage_name] = (
            {"label": STAGES_BY_NAME[stage_name].label}
            | metrics
            | {
                "ms_per_question": round(run.search_ms / len(run.answers)),
                "failures": [question_id for question_id, rank in run.ranks.items() if not is_hit(rank)],
            }
            # TRAVEL-021: las notas para el umbral, solo en las etapas con reranker (sin él, la nota es RRF)
            | (threshold_scores(run) if stage_name in RERANKED_STAGES else {})
        )
    return rows


def print_off_topic_scores(rows: dict[str, dict[str, Any]]) -> None:
    """En cada etapa con reranker, la nota del acierto más bajo y la de cada pregunta fuera de tema (TRAVEL-021):
    una fuera de tema con más nota que el acierto más bajo no se puede cortar sin cortar ese acierto. Si no hay
    preguntas fuera de tema o etapas con reranker, no imprime nada."""
    reranked = [row for row in rows.values() if row.get("off_topic_scores")]
    if not reranked:
        return
    label_width = max(len(row["label"]) for row in reranked)
    print("\nNota del primer pasaje en las preguntas fuera de tema (para el umbral):")
    for row in reranked:
        lowest = row["lowest_hit_score"]
        lowest_text = "—" if lowest is None else f"{score_text(lowest['score'])} ({lowest['question']})"
        scores = " · ".join(
            f"{question_id} {score_text(score)}" for question_id, score in row["off_topic_scores"].items()
        )
        print(f"  {row['label']:<{label_width}}  acierto más bajo {lowest_text} · {scores}")


def print_table(rows: dict[str, dict[str, Any]], question_count: int, off_topic_count: int = 0) -> None:
    """La tabla de `main()` de `14_evaluar_rag.py`: una fila por etapa, con la columna Hit@20 (desvío del ticket).
    `question_count` son las preguntas con fuentes; las fuera de tema (TRAVEL-021) no cuentan y se dicen aparte."""
    off_topic = f"; {off_topic_count} fuera de tema, aparte" if off_topic_count else ""
    print(f"\n¿Está la fuente esperada entre los {TOP_K} primeros? ({question_count} preguntas{off_topic})\n")
    print(f"{'etapa':20}{'aciertos':>10}{'MRR':>8}{'Hit@20':>8}{'ms':>8}  fallos")
    for row in rows.values():
        hits_at_5 = f"{row['hits_at_5']}/{row['total']}"
        hits_at_20 = "—" if row["hits_at_20"] is None else f"{row['hits_at_20']}/{row['total']}"
        print(
            f"{row['label']:20}{hits_at_5:>10}{row['mrr']:>8.3f}{hits_at_20:>8}{row['ms_per_question']:>8}  "
            + " ".join(row["failures"])
        )


def failure_note(ranks: Mapping[str, int | None]) -> str:
    """Por qué falla una pregunta, según sus puestos (`ranks`: etapa → puesto). Sale del híbrido, que busca los 20
    candidatos de los rerankers; si no se midió el híbrido, no hay nota."""
    if CANDIDATES_STAGE not in ranks:
        return ""
    hybrid_rank = ranks[CANDIDATES_STAGE]
    if hybrid_rank is None:
        return "ni la búsqueda la encuentra: revisar el examen, el troceo o el índice"
    reranked_ranks = [ranks[name] for name in RERANKED_STAGES if name in ranks]
    if not reranked_ranks or any(is_hit(rank) for rank in reranked_ranks):
        return ""
    if is_hit(hybrid_rank):
        return "la búsqueda la encuentra; los rerankers la bajan"
    return "está en los 20 del híbrido; ningún reranker la sube"


def print_repeated_failures(runs: dict[str, StageRun]) -> None:
    """Las preguntas que fallan en más de una etapa, con esas etapas y la nota de `failure_note` (desvío del ticket:
    separa los fallos de la búsqueda de los del reranker). Si no hay ninguna, no imprime nada."""
    question_ids = next(iter(runs.values())).ranks
    repeated_failures = []
    for question_id in question_ids:
        ranks = {stage_name: run.ranks[question_id] for stage_name, run in runs.items()}
        failed_labels = [STAGES_BY_NAME[stage_name].label for stage_name, rank in ranks.items() if not is_hit(rank)]
        if len(failed_labels) < 2:
            continue
        where = f"en las {len(runs)}" if len(failed_labels) == len(runs) else ", ".join(failed_labels)
        repeated_failures.append((question_id, where, failure_note(ranks)))
    if not repeated_failures:
        return
    where_width = max(len(where) for _, where, _ in repeated_failures)
    print("\nFallan en varias etapas:")
    for question_id, where, note in repeated_failures:
        print(f"  {question_id}  {where:<{where_width}}" + (f" → {note}" if note else ""))


def print_category_breakdown(runs: dict[str, StageRun], questions: list[dict[str, Any]]) -> None:
    """Para cada etapa, los aciertos de cada categoría: `print_breakdown` del paquete `evaluation/` (`por_categoria()`
    de `medir.py` del tema 9), con una fila por pregunta: su categoría y si acierta."""
    for stage_name, run in runs.items():
        rows = [
            {"category": question["category"], "success": is_hit(run.ranks[question["id"]])}
            for question in questions
            if not is_off_topic(question)  # las fuera de tema no tienen aciertos (TRAVEL-021)
        ]
        print_breakdown(rows, "category", f"Por categoría · {STAGES_BY_NAME[stage_name].label}")


def question_rows(questions: list[dict[str, Any]], runs: dict[str, StageRun]) -> list[dict[str, Any]]:
    """Cada pregunta del examen con, por etapa, el puesto de su fuente esperada (las `posiciones` de clase), si acierta
    y los 5 pasajes que salieron: todo junto, para evaluar la pregunta de un vistazo."""
    return [
        question | {"by_stage": {name: question_stage(question, run) for name, run in runs.items()}}
        for question in questions
    ]


def question_stage(question: Mapping[str, Any], run: StageRun) -> dict[str, Any]:
    """Una pregunta en una etapa, como la guarda el JSON: el puesto de su fuente esperada y si acierta; si es fuera de
    tema (TRAVEL-021), la nota de su mejor pasaje. Y los 5 pasajes que salieron."""
    question_id = question["id"]
    if is_off_topic(question):
        return {"best_score": run.first_scores[question_id], "answers": run.answers[question_id]}
    rank = run.ranks[question_id]
    return {"position": rank, "hit": is_hit(rank), "answers": run.answers[question_id]}
