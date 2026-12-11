"""Tests de la evaluación de la búsqueda (TRAVEL-020): `python -m rag.evaluation` mide en qué puesto sale la fuente
esperada de cada pregunta, en cada etapa."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from retrieval_fixtures import CHUNKS, CHUNKS_BY_ID, FakeEncoder, fragment, write_chunks

from contracts.rag import RagHit
from rag.evaluation.__main__ import main
from rag.evaluation.evaluate import rank_of
from rag.evaluation.exam import load_exam
from rag.evaluation.measure import (
    STAGES,
    StageRun,
    compute_metrics,
    passage_answer,
    print_repeated_failures,
    search_stage,
)
from rag.indexing import build_index
from rag.retrieval.search import to_hit

# Las 5 etapas de TRAVEL-020, con BM25 y denso: desde TRAVEL-022 ya no son las de por defecto, y los tests que miran
# sus cifras las piden con `--stages`.
TRAVEL_020_STAGES = ["--stages", "bm25", "dense", "hybrid", "hybrid_minilm", "hybrid_bge"]


def as_hit(chunk: dict[str, Any]) -> RagHit:
    """El pasaje que devolvería la búsqueda para un fragmento de la ficha (con `to_hit`, como la búsqueda)."""
    return to_hit(chunk, score=1.0, initial_rank=1)


# Un examen pequeño sobre el índice falso (`retrieval_fixtures.CHUNKS`), buscando solo lo del cliente. Puestos de su
# fuente esperada en cada etapa (BM25, denso, híbrido, + mMiniLM, + bge):
# R01 1, 1, 1, 1, 1; R02 1, 4, 1, 1, 1; R03 —, 6, 6, —, —.
EXAM: list[dict[str, Any]] = [
    {
        "id": "R01",
        "category": "sanidad",
        "question": "¿Qué vacunas necesito antes de viajar?",
        "sources": ["sanidad_la_salud_tambien_viaja_2025.pdf"],
    },
    {
        "id": "R02",
        "category": "leyes",
        "question": "¿Qué compensación por retraso del vuelo?",
        "sources": ["reglamento_ce_261_2004.pdf"],
    },
    # Una fuente que no responde a la pregunta: falla en todas las etapas
    {
        "id": "R03",
        "category": "empresa",
        "question": "¿Qué vacunas necesito antes de viajar?",
        "sources": ["documento_trampa.md"],
    },
]


@pytest.fixture
def evaluation_dir(
    tmp_path: Path, fake_encoder: FakeEncoder, fake_reranker: list[str], monkeypatch: pytest.MonkeyPatch
) -> Path:
    """El índice falso, la batería `EXAM` y la carpeta de resultados, temporales, para `python -m rag.evaluation`."""
    index_dir = tmp_path / "index"
    build_index(write_chunks(tmp_path / "chunks.jsonl"), index_dir)
    exams_dir = tmp_path / "exams"
    exams_dir.mkdir()
    (exams_dir / "battery.json").write_text(json.dumps(EXAM, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr("rag.evaluation.__main__.EXAMS_DIR", exams_dir)
    monkeypatch.setattr("rag.evaluation.__main__.INDEX_DIR", index_dir)
    monkeypatch.setattr("rag.evaluation.__main__.RESULTS_DIR", tmp_path / "results")
    return tmp_path


@pytest.fixture
def embedding_loads(evaluation_dir: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Apunta cada carga de bge-m3 después de crear el índice falso, para ver que un comando no carga el modelo."""
    loads: list[str] = []
    monkeypatch.setattr("rag.embeddings.load_model", lambda: loads.append("bge-m3"))
    return loads


def read_only_result(evaluation_dir: Path) -> tuple[Path, dict[str, Any]]:
    """El único JSON de resultados de la carpeta temporal: su ruta y su contenido."""
    [results_file] = list((evaluation_dir / "results").iterdir())
    return results_file, json.loads(results_file.read_text(encoding="utf-8"))


REGULATION_PAGE_5 = fragment(
    9,
    "leyes/reglamento_ce_261_2004.pdf",
    "Artículo 7",
    "Retraso de cuatro horas: compensación según la distancia.",
    page=5,
    citation="reglamento_ce_261_2004.pdf · pág. 5",
)


def test_hit_by_file_or_by_page() -> None:
    """AC-2: «archivo» acierta con cualquier sección de ese archivo; «archivo#página», solo con esa página (`coincide`
    y `posicion` de `14_evaluar_rag.py`). El puesto es el del primer pasaje que coincide, desde 1."""
    hits = [
        as_hit(CHUNKS_BY_ID[0]),  # 1.º reglamento, pág. 4
        as_hit(CHUNKS_BY_ID[4]),  # 2.º cancelacion_reembolsos_2023.md (la v1): otro archivo
        as_hit(CHUNKS_BY_ID[5]),  # 3.º cancelacion_reembolsos.md · Plazos
        as_hit(REGULATION_PAGE_5),  # 4.º reglamento, pág. 5
    ]

    assert rank_of(hits, ["cancelacion_reembolsos.md"]) == 3
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf"]) == 1
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf#5"]) == 4
    assert rank_of(hits[:3], ["reglamento_ce_261_2004.pdf#5"]) is None
    # Con varias fuentes, basta una: el puesto de la primera que sale
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf#5", "cancelacion_reembolsos.md"]) == 3


# Dos secciones de la misma política: la tabla responde a «¿cuánto cuesta cancelar 20 días antes?»; la otra, no.
REFUND_TERM = fragment(
    10,
    "empresa/politicas/cancelacion_reembolsos.md",
    "Plazo y forma del reembolso",
    "Devolvemos el dinero en un máximo de 7 días naturales desde que se acepta la cancelación.",
)
PENALTY_TABLE = fragment(
    11,
    "empresa/politicas/cancelacion_reembolsos.md",
    "Cancelación de un paquete",
    "| Antelación | Penalización |\n|---|---|\n| Más de 30 días | 0 % |\n| De 30 a 15\ndías | 25 % del precio |",
)


def test_hit_by_text_in_passage() -> None:
    """AC-2: «archivo#texto» solo acierta con un pasaje de ese archivo cuya cita o cuyo texto contiene la frase, sin
    distinguir tildes, mayúsculas ni saltos de línea. Sirve en los documentos sin páginas, donde «archivo» acepta
    cualquier sección, y no depende del troceo."""
    hits = [
        as_hit(REFUND_TERM),  # 1.º misma política, otra sección
        as_hit(CHUNKS_BY_ID[3]),  # 2.º tabiji · París › Taxi scam
        as_hit(PENALTY_TABLE),  # 3.º la tabla («De 30 a 15» y «días» en dos líneas)
    ]

    assert rank_of(hits, ["cancelacion_reembolsos.md#De 30 a 15 días"]) == 3
    assert rank_of(hits, ["cancelacion_reembolsos.md#DE 30 A 15 DIAS"]) == 3
    assert rank_of(hits[:2], ["cancelacion_reembolsos.md#De 30 a 15 días"]) is None
    assert rank_of(hits, ["preguntas_frecuentes.md#De 30 a 15 días"]) is None  # la frase, pero en otro archivo
    # En la cita: la ciudad de tabiji está en la sección («París › …»), no en el texto
    assert rank_of(hits, ["tabiji_scams.parquet#París ›"]) == 2
    assert rank_of(hits, ["tabiji_scams.parquet#Lisboa ›"]) is None


def test_metrics_follow_class_formulas() -> None:
    """AC-3: con la fuente esperada 1.ª, 3.ª y 12.ª, Hit@5 = 2/3, MRR = (1 + 1/3 + 0) / 3 = 0,444 (`aciertos` y `mrr`
    de `evaluar_recuperacion`) y Hit@20 = 3/3. Una etapa con reranker reordena los 20 candidatos del híbrido: su
    Hit@20 es el del híbrido, aunque ella solo devuelva 5."""
    hybrid_ranks = {"R01": 1, "R02": 3, "R03": 12}
    reranked_ranks = {"R01": 1, "R02": None, "R03": None}

    metrics_by_stage = {
        stage_metrics["stage"]: stage_metrics
        for stage_metrics in compute_metrics({"hybrid": hybrid_ranks, "hybrid_bge": reranked_ranks})
    }

    assert metrics_by_stage["hybrid"] == {
        "stage": "hybrid",
        "hits_at_5": 2,
        "total": 3,
        "mrr": 0.444,
        "hits_at_20": 3,
    }
    assert metrics_by_stage["hybrid_bge"] == {
        "stage": "hybrid_bge",
        "hits_at_5": 1,
        "total": 3,
        "mrr": 0.333,
        "hits_at_20": 3,
    }


def test_battery_prints_one_row_per_stage(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-1: una fila por etapa, como la tabla de `14_evaluar_rag.py`: aciertos en los 5 primeros, MRR, Hit@20, ms por
    pregunta y los ids que fallan. Mientras mide, una línea por pregunta con su puesto en cada etapa."""
    main(TRAVEL_020_STAGES)

    out = capsys.readouterr().out
    assert "🧪 Examen «battery»: 3 preguntas × 5 etapas" in out
    assert "R03  BM25 — · denso 6º · híbrido 6º · híbrido + mMiniLM — · híbrido + bge —" in out
    expected_rows = [
        ("BM25", "2/3", "0.667", "2/3"),
        ("denso", "2/3", "0.417", "3/3"),
        ("híbrido", "2/3", "0.667", "3/3"),
        ("híbrido + mMiniLM", "2/3", "0.667", "3/3"),
        ("híbrido + bge", "2/3", "0.667", "3/3"),
    ]
    for label, hits_at_5, mrr, hits_at_20 in expected_rows:
        row = rf"^{re.escape(label)}\s+{hits_at_5}\s+{mrr}\s+{hits_at_20}\s+\d+\s+R03$"
        assert re.search(row, out, re.MULTILINE), f"falta la fila de {label}"


def test_repeated_failures_with_their_note(capsys: pytest.CaptureFixture[str]) -> None:
    """AC-1: debajo de la tabla, «Fallan en varias etapas»: cada pregunta que falla en más de una, con esas etapas («en
    las 5» si son todas) y una nota que sale de sus puestos en el híbrido (sus 20 candidatos) y en los rerankers."""
    ranks_by_question: dict[str, tuple[int | None, ...]] = {
        # (BM25, denso, híbrido, + mMiniLM, + bge)
        "R01": (1, 1, 1, 1, 1),  # acierta en todas: no sale
        "R04": (None, None, None, None, None),
        "R05": (1, 2, 3, None, None),
        "R06": (2, 8, 12, None, None),
        "R07": (None, None, 2, 1, 1),
        "R08": (None, 1, 1, 1, 1),  # falla en una sola: no sale
    }
    stage_names = ["bm25", "dense", "hybrid", "hybrid_minilm", "hybrid_bge"]
    runs = {
        stage_name: StageRun(ranks={question_id: ranks[i] for question_id, ranks in ranks_by_question.items()})
        for i, stage_name in enumerate(stage_names)
    }

    print_repeated_failures(runs)

    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "Fallan en varias etapas:"
    assert [line.split()[0] for line in lines[1:]] == ["R04", "R05", "R06", "R07"]
    assert re.search(
        r"R04\s+en las 5\s+→ ni la búsqueda la encuentra: revisar el examen, el troceo o el índice$", lines[1]
    )
    assert re.search(
        r"R05\s+híbrido \+ mMiniLM, híbrido \+ bge\s+→ la búsqueda la encuentra; los rerankers la bajan$", lines[2]
    )
    assert re.search(
        r"R06\s+denso, híbrido, híbrido \+ mMiniLM, híbrido \+ bge\s+→ está en los 20 del híbrido; ningún reranker la"
        r" sube$",
        lines[3],
    )
    assert re.search(r"R07\s+BM25, denso$", lines[4])


def test_searches_like_the_agent(evaluation_dir: Path) -> None:
    """AC-6: se busca como lo hará el agente, solo entre lo que puede ver el cliente (nada de `empresa/interno/`) y sin
    añadir el vigente de un documento sustituido (`vigentes=False` de clase). La v1 sustituida no cuenta como acierto:
    el puesto es el de la política vigente."""
    question = "¿Cuánto me devuelven si cancelo con más de 30 días?"
    current_policy = ["cancelacion_reembolsos.md"]

    for stage in STAGES:
        hits = search_stage(question, stage, evaluation_dir / "index")

        sources = [hit.source for hit in hits]
        assert not [source for source in sources if source.startswith("empresa/interno/")], stage.name
        assert not [hit for hit in hits if hit.added], stage.name
        assert "empresa/politicas/cancelacion_reembolsos_2023.md" in sources, stage.name
        assert rank_of(hits, current_policy) == sources.index("empresa/politicas/cancelacion_reembolsos.md") + 1


def test_breakdown_by_category(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-4: para cada etapa, cuántas preguntas de cada categoría tienen la fuente esperada entre los 5 primeros
    (`print_breakdown` del paquete `evaluation/`, como text2sql y el agente)."""
    main(TRAVEL_020_STAGES)

    out = capsys.readouterr().out
    for label in ["BM25", "denso", "híbrido", "híbrido + mMiniLM", "híbrido + bge"]:
        assert (
            f"   Por categoría · {label}:\n"
            "   · sanidad     1/1 aciertos\n"
            "   · leyes       1/1 aciertos\n"
            "   · empresa     0/1 aciertos\n"
        ) in out, f"falta el desglose de {label}"


def test_results_saved_without_overwriting(evaluation_dir: Path) -> None:
    """AC-5: cada medida deja un JSON nuevo en la carpeta de resultados (el `--guardar` de clase, con la fecha en el
    nombre como text2sql y el agente) y ninguno anterior cambia. Lleva el examen, la huella del índice, las métricas de
    cada etapa con los ids de sus fallos, y en cada pregunta, por etapa, el puesto de su fuente esperada, si acierta y
    los 5 pasajes que salieron (cita, si es esperado, nota y texto)."""
    results_dir = evaluation_dir / "results"
    main(TRAVEL_020_STAGES)
    [first_file] = list(results_dir.iterdir())
    first_content = first_file.read_bytes()

    main(TRAVEL_020_STAGES)

    assert len(list(results_dir.iterdir())) == 2
    assert first_file.read_bytes() == first_content
    saved = json.loads(first_content)
    fingerprint = json.loads((evaluation_dir / "index" / "info.json").read_text(encoding="utf-8"))["fingerprint"]
    assert (saved["exam"], saved["index_fingerprint"], saved["audience"], saved["k"]) == (
        "battery",
        fingerprint,
        "cliente",
        5,
    )
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", saved["date"])
    assert list(saved["stages"]) == ["bm25", "dense", "hybrid", "hybrid_minilm", "hybrid_bge"]
    dense = saved["stages"]["dense"]
    assert (dense["label"], dense["hits_at_5"], dense["total"], dense["mrr"], dense["hits_at_20"]) == (
        "denso",
        2,
        3,
        0.417,
        3,
    )
    assert isinstance(dense["ms_per_question"], int)
    assert dense["failures"] == ["R03"]
    questions = {question["id"]: question for question in saved["questions"]}
    assert {name: value for name, value in questions["R03"].items() if name != "by_stage"} == EXAM[2]
    assert list(questions["R03"]["by_stage"]) == list(saved["stages"])
    missed = questions["R03"]["by_stage"]["dense"]
    assert (missed["position"], missed["hit"], len(missed["answers"])) == (6, False, 5)
    first_answer = missed["answers"][0]
    assert first_answer["passage"] == "sanidad_la_salud_tambien_viaja_2025.pdf · pág. 12"
    assert first_answer["text"] == CHUNKS_BY_ID[1]["text"]
    assert isinstance(first_answer["score"], float)
    assert not [answer for answer in missed["answers"] if answer["expected"]]
    found = questions["R02"]["by_stage"]["dense"]
    assert (found["position"], found["hit"]) == (4, True)
    assert [answer["expected"] for answer in found["answers"]] == [False, False, False, True, False]
    assert found["answers"][3]["passage"] == "reglamento_ce_261_2004.pdf · pág. 4"


def test_answer_text_is_cut_at_200_characters() -> None:
    """AC-5: el texto de cada pasaje guardado son sus primeros 200 caracteres, con los saltos de línea como espacios,
    para leerlo en el JSON sin que ocupe el pasaje entero."""
    long_passage = fragment(9, "leyes/reglamento_ce_261_2004.pdf", "Artículo 7", "Línea uno.\n" + "x" * 300)

    answer = passage_answer(as_hit(long_passage), ["reglamento_ce_261_2004.pdf"])

    assert answer["text"] == ("Línea uno. " + "x" * 300)[:200]
    assert answer["expected"] is True


def test_final_test_is_measured_apart(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-7: `--exam final_test` mide las preguntas del examen final reservado, no las de la batería, y el JSON lo dice
    (como `--exam` de text2sql y del agente)."""
    final_test = [
        {
            "id": "F01",
            "category": "seguridad",
            "question": "¿Qué estafas de taxi hay en el aeropuerto?",
            "sources": ["tabiji_scams.parquet"],
        }
    ]
    (evaluation_dir / "exams" / "final_test.json").write_text(json.dumps(final_test, ensure_ascii=False), "utf-8")

    main(["--exam", "final_test"])

    assert "🧪 Examen «final_test»: 1 preguntas × 4 etapas" in capsys.readouterr().out
    results_file, saved = read_only_result(evaluation_dir)
    assert results_file.name.startswith("final_test_")
    assert saved["exam"] == "final_test"
    assert [question["id"] for question in saved["questions"]] == ["F01"]


def test_questions_option_measures_only_those(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-9: `--questions R01 R03` mide solo esas dos preguntas, en las 5 etapas (`--questions` de text2sql)."""
    main(["--questions", "R01", "R03", *TRAVEL_020_STAGES])

    out = capsys.readouterr().out
    assert "🧪 Examen «battery»: 2 preguntas × 5 etapas" in out
    assert "  R02  " not in out
    _, saved = read_only_result(evaluation_dir)
    assert [question["id"] for question in saved["questions"]] == ["R01", "R03"]
    assert [(stage_name, stage["total"]) for stage_name, stage in saved["stages"].items()] == [
        ("bm25", 2),
        ("dense", 2),
        ("hybrid", 2),
        ("hybrid_minilm", 2),
        ("hybrid_bge", 2),
    ]


def test_view_loads_no_model(
    evaluation_dir: Path,
    fake_reranker: list[str],
    embedding_loads: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC-8: `--view` enseña cada pregunta con su id, su categoría y sus fuentes esperadas, sin cargar ningún modelo
    ni guardar resultados (`view()` de text2sql y `--ver` de `04_examen.py`)."""
    main(["--view"])

    out = capsys.readouterr().out
    assert "Examen «battery»: 3 preguntas" in out
    for question in EXAM:
        assert f"[{question['id']}] {question['category']} · fuentes {', '.join(question['sources'])}" in out
        assert question["question"] in out
    assert embedding_loads == []
    assert fake_reranker == []
    assert not (evaluation_dir / "results").exists()


def test_missing_index_exits_with_error(
    evaluation_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-10: sin índice, «[ERROR] index_missing: …» con el comando que lo crea, sin traza, código 1 y sin guardar
    nada (el `[ERROR]` de `python -m rag.retrieval` y de text2sql)."""
    monkeypatch.setattr("rag.evaluation.__main__.INDEX_DIR", evaluation_dir / "no_index")

    with pytest.raises(SystemExit) as exit_info:
        main([])

    assert exit_info.value.code == 1
    err = capsys.readouterr().err
    assert err.startswith("[ERROR] index_missing: ")
    assert "python -m rag.indexing" in err
    assert "Traceback" not in err
    assert not (evaluation_dir / "results").exists()


@pytest.mark.parametrize(
    ("question_index", "change", "message"),
    [
        (1, {"sources": ["reglamento_ce_261_2004.pdf#99"]}, "R02: la fuente reglamento_ce_261_2004.pdf#99 no está"),
        (1, {"sources": ["reglamento_ce_261_2O04.pdf"]}, "R02: la fuente reglamento_ce_261_2O04.pdf no está"),
        (2, {"id": "R01"}, "R01: id repetido"),
        # La frase existe en el índice, pero en otro archivo (la guía de Sanidad), no en el reglamento
        (
            1,
            {"sources": ["reglamento_ce_261_2004.pdf#centro de vacunación"]},
            "R02: la fuente reglamento_ce_261_2004.pdf#centro de vacunación no está",
        ),
    ],
    ids=["page_not_in_index", "misspelled_file", "repeated_id", "text_not_in_file"],
)
def test_bad_exam_stops_before_searching(
    evaluation_dir: Path,
    embedding_loads: list[str],
    capsys: pytest.CaptureFixture[str],
    question_index: int,
    change: dict[str, Any],
    message: str,
) -> None:
    """AC-11: un examen con una fuente que no está en el índice (una página que no existe, un archivo mal escrito, una
    frase que no está en ningún fragmento de ese archivo) o con un id repetido para antes de buscar, con un mensaje que
    nombra la pregunta y la fuente o el id (como `load_exam` de text2sql), código 1 y sin guardar nada."""
    bad_exam = [dict(question) for question in EXAM]
    bad_exam[question_index] |= change
    (evaluation_dir / "exams" / "battery.json").write_text(json.dumps(bad_exam, ensure_ascii=False), "utf-8")
    with pytest.raises(SystemExit) as exit_info:
        main([])

    assert exit_info.value.code == 1
    err = capsys.readouterr().err
    assert err.startswith("[ERROR] examen battery: ")
    assert message in err
    assert embedding_loads == []
    assert not (evaluation_dir / "results").exists()


def test_text_sources_in_the_index_are_measured(evaluation_dir: Path) -> None:
    """AC-11 (ampliado): una fuente «archivo#texto» cuya frase está en un fragmento de ese archivo (sin tildes ni
    mayúsculas, como la compara `matches`) no para el examen: se mide, con los mismos puestos que «archivo» en el
    índice falso, donde cada archivo tiene un solo fragmento."""
    text_exam = [dict(question) for question in EXAM]
    text_exam[0]["sources"] = ["sanidad_la_salud_tambien_viaja_2025.pdf#CENTRO DE VACUNACION internacional"]
    text_exam[1]["sources"] = ["reglamento_ce_261_2004.pdf#derecho a compensacion"]
    (evaluation_dir / "exams" / "battery.json").write_text(json.dumps(text_exam, ensure_ascii=False), "utf-8")

    main(TRAVEL_020_STAGES)

    _, result = read_only_result(evaluation_dir)
    ranks = {
        question["id"]: {stage_name: stage["position"] for stage_name, stage in question["by_stage"].items()}
        for question in result["questions"]
    }
    assert ranks["R01"] == dict.fromkeys(["bm25", "dense", "hybrid", "hybrid_minilm", "hybrid_bge"], 1)
    assert ranks["R02"] == {"bm25": 1, "dense": 4, "hybrid": 1, "hybrid_minilm": 1, "hybrid_bge": 1}


@pytest.mark.parametrize(
    ("stages", "hits_at_20_text", "hits_at_20"),
    [(["hybrid_bge"], "—", None), (["hybrid", "hybrid_bge"], "3/3", 3)],
    ids=["only_chosen_stage", "with_hybrid"],
)
def test_stages_option_measures_only_those(
    evaluation_dir: Path,
    fake_reranker: list[str],
    capsys: pytest.CaptureFixture[str],
    stages: list[str],
    hits_at_20_text: str,
    hits_at_20: int | None,
) -> None:
    """AC-13: `--stages` busca solo con esas etapas, y solo ellas salen en la tabla y en el JSON. Sin el híbrido, el
    Hit@20 de una etapa con reranker queda en «—» (null): sale de los 20 candidatos del híbrido, que no se han
    buscado."""
    main(["--stages", *stages])

    out = capsys.readouterr().out
    assert f"🧪 Examen «battery»: 3 preguntas × {len(stages)} etapas" in out
    assert set(fake_reranker) == {"bge"}  # solo el reranker de la etapa pedida, nunca mMiniLM
    assert re.search(rf"^híbrido \+ bge\s+2/3\s+0\.667\s+{hits_at_20_text}\s+\d+\s+R03$", out, re.MULTILINE)
    assert not re.search(r"^(BM25|denso|híbrido \+ mMiniLM)\s", out, re.MULTILINE)
    _, saved = read_only_result(evaluation_dir)
    assert list(saved["stages"]) == stages
    assert saved["stages"]["hybrid_bge"]["hits_at_20"] == hits_at_20
    assert list(saved["questions"][0]["by_stage"]) == stages


def test_measure_is_deterministic_and_uses_no_llm(evaluation_dir: Path, log_dir: Path) -> None:
    """AC-12 (guarda): con el mismo índice y el mismo examen, dos medidas dan los mismos puestos y las mismas métricas
    (solo cambian los ms y la fecha). No hay LLM: los únicos eventos son las búsquedas `rag.search`, una por pregunta
    y etapa, sin repetir ninguna."""
    main([])
    main([])

    first, second = (
        json.loads(path.read_text(encoding="utf-8")) for path in sorted((evaluation_dir / "results").iterdir())
    )
    assert first["questions"] == second["questions"]
    for saved in (first, second):
        for stage in saved["stages"].values():
            stage.pop("ms_per_question")
    assert first["stages"] == second["stages"]
    assert [folder.name for folder in log_dir.iterdir()] == ["rag"]
    event_names = [
        json.loads(line)["metrics"]["name"]
        for events_file in (log_dir / "rag").iterdir()
        for line in events_file.read_text(encoding="utf-8").splitlines()
    ]
    assert event_names == ["rag.search"] * (2 * len(EXAM) * 4)


def test_default_stages_and_new_rerankers(evaluation_dir: Path, fake_reranker: list[str]) -> None:
    """AC-9 (TRAVEL-022): sin `--stages` se miden el híbrido y los 3 rerankers que tardan ~5 s o menos, y las
    etapas nuevas buscan con hs-rerank-1 (`hs`) y Horizon (`horizon`). bge, BM25 y denso siguen con `--stages`."""
    main([])

    _, saved = read_only_result(evaluation_dir)
    assert list(saved["stages"]) == ["hybrid", "hybrid_minilm", "hybrid_hs", "hybrid_horizon"]
    assert saved["stages"]["hybrid_hs"]["label"] == "híbrido + hs-rerank-1"
    assert saved["stages"]["hybrid_horizon"]["label"] == "híbrido + Horizon"
    assert set(fake_reranker) == {"minilm", "hs", "horizon"}


def test_result_says_how_the_index_was_chunked(evaluation_dir: Path) -> None:
    """AC-7 (TRAVEL-022): el JSON de resultados lleva el tamaño y el solape del troceo del índice medido, además de su
    huella; con un índice de antes de TRAVEL-022 (sin esos datos), null."""
    chunked = [chunk | {"chunk_size": 1500, "chunk_overlap": 200} for chunk in CHUNKS]
    build_index(write_chunks(evaluation_dir / "chunks_1500.jsonl", chunked), evaluation_dir / "index")

    main(["--stages", "hybrid"])
    _, saved = read_only_result(evaluation_dir)

    assert saved["chunking"] == {"chunk_size": 1500, "chunk_overlap": 200}
    assert saved["index_fingerprint"]


def test_result_of_an_old_index_has_no_chunking(evaluation_dir: Path) -> None:
    """AC-7 (TRAVEL-022): un índice de antes de TRAVEL-022 no dice con qué troceo se hizo: `chunking` es null."""
    main(["--stages", "hybrid"])

    _, saved = read_only_result(evaluation_dir)
    assert saved["chunking"] is None


def test_page_source_hits_a_passage_spanning_that_page() -> None:
    """AC-13 (TRAVEL-022): «archivo#88» acierta con un trozo que abarca las págs. 87–88 (las páginas ya no cortan), y
    no con uno de las 85–86."""
    spanning = fragment(9, "leyes/rdl_1_2007_consolidado.pdf", "", "Artículo 161.", page=87, last_page=88)
    before = fragment(10, "leyes/rdl_1_2007_consolidado.pdf", "", "Artículo 158.", page=85, last_page=86)

    assert rank_of([as_hit(before), as_hit(spanning)], ["rdl_1_2007_consolidado.pdf#88"]) == 2
    assert rank_of([as_hit(before)], ["rdl_1_2007_consolidado.pdf#87"]) is None


def test_page_source_inside_a_passage_is_in_the_index(tmp_path: Path) -> None:
    """AC-13 (TRAVEL-022): al comprobar el examen, una fuente «archivo#88» está en el índice si algún trozo de ese
    archivo abarca la pág. 88 (aunque empiece en la 87)."""
    exam_file = tmp_path / "battery.json"
    exam = [{"id": "R01", "category": "leyes", "question": "¿Y el art. 161?", "sources": ["rdl.pdf#88"]}]
    exam_file.write_text(json.dumps(exam, ensure_ascii=False), encoding="utf-8")
    chunks = [fragment(0, "leyes/rdl.pdf", "", "Artículo 161.", page=87, last_page=88)]

    assert [question["id"] for question in load_exam(exam_file, chunks)] == ["R01"]


# TRAVEL-021, AC-20: una pregunta fuera de tema, sin fuentes (como las `sin_respuesta` de rag-tenerife). Con el
# reranker falso (palabras en común), su mejor pasaje saca 2; el acierto con la nota más baja es R02, también 2 (R01, 5)
OFF_TOPIC = {
    "id": "X01",
    "category": "fuera_de_tema",
    "question": "¿Cuánto vale un teclado de ordenador?",
    "sources": [],
}


def test_off_topic_out_of_metrics_with_its_score(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (evaluation_dir / "exams" / "battery.json").write_text(json.dumps([*EXAM, OFF_TOPIC], ensure_ascii=False), "utf-8")

    main(["--stages", "hybrid", "hybrid_minilm"])

    out = capsys.readouterr().out
    # No cuenta en los aciertos, el MRR, el Hit@20 ni los fallos: las mismas cifras que sin ella
    assert "¿Está la fuente esperada entre los 5 primeros? (3 preguntas; 1 fuera de tema, aparte)" in out
    for label in ["híbrido", "híbrido + mMiniLM"]:
        row = rf"^{re.escape(label)}\s+2/3\s+0.667\s+3/3\s+\d+\s+R03$"
        assert re.search(row, out, re.MULTILINE), f"falta la fila de {label}"
    repeated = out.split("Fallan en varias etapas:")[1].split("\n\n")[0]
    assert "R03" in repeated and "X01" not in repeated
    assert "fuera_de_tema" not in out
    # En cada etapa con reranker, su mejor nota junto a la del acierto más bajo
    assert (
        "Nota del primer pasaje en las preguntas fuera de tema (para el umbral):\n"
        "  híbrido + mMiniLM  acierto más bajo 2.000 (R02) · X01 2.000\n"
    ) in out
    _, saved = read_only_result(evaluation_dir)
    assert "off_topic_scores" not in saved["stages"]["hybrid"]
    assert saved["stages"]["hybrid_minilm"]["off_topic_scores"] == {"X01": 2.0}
    assert saved["stages"]["hybrid_minilm"]["lowest_hit_score"] == {"question": "R02", "score": 2.0}
    [off_topic] = [question for question in saved["questions"] if question["id"] == "X01"]
    assert off_topic["by_stage"]["hybrid_minilm"]["best_score"] == 2.0
    assert "hit" not in off_topic["by_stage"]["hybrid_minilm"]


def test_view_says_off_topic_has_no_sources(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (evaluation_dir / "exams" / "battery.json").write_text(json.dumps([*EXAM, OFF_TOPIC], ensure_ascii=False), "utf-8")

    main(["--view"])

    out = capsys.readouterr().out
    assert "[X01] fuera_de_tema · sin fuentes\n     ¿Cuánto vale un teclado de ordenador?" in out
    assert "[R01] sanidad · fuentes sanidad_la_salud_tambien_viaja_2025.pdf" in out
