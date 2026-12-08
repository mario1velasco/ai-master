"""TRAVEL-017: trocear el Markdown de la fase 4 en fragmentos con su ficha (como `10_corpus.py` del tema 7 S2)."""

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest
from chunking_markdown import (
    AESA,
    BANNER_PAGE,
    BOE_LAW,
    CONSOLIDATED_LAW,
    DOCUMENTS,
    EASA,
    EMPTY_PAGES_LAW,
    EXTERIORES_NEWS,
    EXTRA_DOCUMENTS,
    HEALTH_GUIDE,
    INVISIBLE_LAW,
    INVISIBLE_PAGE,
    POLICY,
    POLICY_V1,
    SHORT_POLICY,
    TU_EUROPA,
    add_document,
    html_metadata,
    pdf_metadata,
    read_chunks,
    write_document,
)
from retrieval_fixtures import FakeEncoder

from rag import search
from rag.chunking import chunk_corpus
from rag.chunking.__main__ import main
from rag.chunking.common import CHUNK_OVERLAP, CHUNK_SIZE
from rag.indexing import build_index

FIELDS = {
    "id",
    "source",
    "folder",
    "title",
    "url",
    "license",
    "official",
    "section",
    "page",
    "reviewed",
    "citation",
    "text",
    "indexed_text",
}


# Una respuesta de la FAQ de prueba: unas 570 letras, para que el documento pase del tamaño de un trozo.
ANSWER = "Respuesta de prueba con el plazo, el importe y el canal para pedirlo. " * 8


def heading_path_before(body: str, text: str) -> str:
    """La ruta de títulos («## › ###») abierta donde empieza `text` en `body` (contando un título que sea su primera
    línea): el sitio que tiene que llevar el trozo."""
    first_line = text.splitlines()[0]
    before = body[: body.index(text[:60]) + len(first_line)]
    path: list[tuple[int, str]] = []
    for line in before.splitlines():
        if heading := re.match(r"(#{1,3}) (.+)", line):
            level = len(heading[1])
            path = [(lv, n) for lv, n in path if lv < level] + [(level, heading[2])] if level > 1 else []
    return " › ".join(name for _, name in path)


def test_command_chunks_every_document_into_jsonl(
    markdown: Path, chunks_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--markdown", str(markdown), "--out", str(chunks_file), "--only", "markdown"])

    chunks = read_chunks(chunks_file)
    assert chunks
    assert all(FIELDS <= chunk.keys() for chunk in chunks)
    assert {chunk["source"] for chunk in chunks} == {metadata["source"] for metadata, _ in DOCUMENTS.values()}
    assert f"3 documentos, {len(chunks)} fragmentos" in capsys.readouterr().out


def test_short_company_document_is_one_chunk(markdown: Path, chunks_file: Path) -> None:
    """AC-1 (TRAVEL-022): un documento de `empresa/` más corto que el trozo queda entero en un trozo, con su
    cabecera y sus «##»; su texto indexado empieza con «título (clave, estado, fecha)», sin sección (el trozo empieza
    antes del primer «##»)."""
    chunk_corpus(markdown, chunks_file)

    (policy,) = [c for c in read_chunks(chunks_file) if c["source"] == DOCUMENTS[POLICY][0]["source"]]
    assert policy["text"] == DOCUMENTS[POLICY][1].strip()
    assert policy["section"] == ""
    assert policy["citation"] == "cancelacion_prueba.md"
    assert policy["indexed_text"] == (
        "Viajes Nimbo · Política de cancelación y reembolsos (POL-CAN-2025-02 v2, vigente, 01/03/2025)\n"
        + policy["text"]
    )


def test_long_document_is_split_with_overlap_and_labelled(markdown: Path, chunks_file: Path) -> None:
    """AC-2 (TRAVEL-022): un documento largo sale en trozos del tamaño por defecto o menos (1500), cada uno con el
    final del anterior al principio (200 de solape) y con el último «##»/«###» antes de donde empieza (la ruta desde
    el «##»)."""
    body = "# Preguntas frecuentes\n\n" + "".join(
        f"## {block}\n\n" + "".join(f"### ¿Pregunta {block} {n}?\n\nA {block} {n}: {ANSWER}\n\n" for n in range(1, 5))
        for block in ("Reservas", "Pagos", "Equipaje")
    )
    faq = chunks_of(markdown, chunks_file, "empresa/faq.md", {**DOCUMENTS[POLICY][0], "source": "empresa/faq.md"}, body)

    assert len(faq) >= 3
    assert all(len(chunk["text"]) <= CHUNK_SIZE for chunk in faq)
    for previous, chunk in zip(faq, faq[1:], strict=False):
        # El solape: el trozo empieza con lo último del anterior (el splitter lo toma en piezas enteras, hasta 200).
        assert chunk["text"].splitlines()[0] in previous["text"][-CHUNK_OVERLAP:]
    for chunk in faq:
        assert chunk["section"] == heading_path_before(body, chunk["text"])
        assert chunk["citation"] == " · ".join(part for part in ("faq.md", chunk["section"]) if part)


def test_pdf_pages_do_not_cut_but_are_kept(markdown: Path, chunks_file: Path) -> None:
    """AC-3 (TRAVEL-022): en un PDF las páginas no cortan: un trozo puede abarcar varias, sin las marcas de página
    (tampoco los comentarios de PaddleOCR), y guarda su primera y su última página para la cita."""
    add_document(markdown, HEALTH_GUIDE)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    pdf_chunks = [c for c in chunks if c["page"] is not None]
    assert not any("<!-- página" in c["text"] or "PaddleOCR" in c["text"] for c in chunks)
    law = [c for c in pdf_chunks if c["source"] == "leyes/reglamento_prueba.pdf"]
    # Las págs. 1 y 2 son cortas: el primer trozo sigue en la 3 (400 palabras), que necesita otro trozo.
    assert [(c["page"], c["last_page"]) for c in law] == [(1, 3), (3, 3)]
    # El segundo empieza en la pág. 3, que sigue en el artículo 2 (es una ley: su sitio es el artículo, AC-4).
    assert [c["citation"] for c in law] == [
        "reglamento_prueba.pdf · págs. 1–3",
        "reglamento_prueba.pdf · art. 2 · pág. 3",
    ]
    assert "250 euros" in law[0]["text"] and "400 euros" in law[0]["text"]


def test_company_chunks_carry_code_version_and_owner(markdown: Path, chunks_file: Path) -> None:
    add_document(markdown, POLICY_V1)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    v2 = [chunk for chunk in chunks if chunk["source"] == DOCUMENTS[POLICY][0]["source"]]
    v1 = [chunk for chunk in chunks if chunk["source"] == POLICY_V1]
    # De la cabecera «Documento POL-CAN-2025-02 · Versión 2 · Vigente desde 01/03/2025» y «Responsable: …».
    assert {(c["code"], c["version"], c["valid_from"], c["owner"]) for c in v2} == {
        ("POL-CAN-2025-02", "2", "01/03/2025", "Atención al cliente")
    }
    # La versión va en la clave: la v1 es otro documento.
    assert {c["key"] for c in v2} == {"POL-CAN-2025-02 v2"}
    assert {c["key"] for c in v1} == {"POL-CAN-2023-01 v1"}


def test_superseded_document_is_marked_with_evidence(markdown: Path, chunks_file: Path) -> None:
    add_document(markdown, POLICY_V1)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    v2 = [chunk for chunk in chunks if chunk["source"] == DOCUMENTS[POLICY][0]["source"]]
    v1 = [chunk for chunk in chunks if chunk["source"] == POLICY_V1]
    # La v2 dice «Este documento sustituye a POL-CAN-2023-01»: la v1 sale sustituida, con dónde y qué lo dice.
    assert {(c["status"], c["superseded_by"]) for c in v1} == {("sustituido", "POL-CAN-2025-02")}
    assert {c["superseded_evidence"] for c in v1} == {"cancelacion_prueba.md"}
    assert {c["superseded_mention"] for c in v1} == {"sustituye a POL-CAN-2023-01"}
    assert {c["status"] for c in v2} == {"vigente"}
    # La cabecera del texto indexado lleva (código y versión, estado, fecha), como en clase.
    (v1_chunk,) = v1
    assert v1_chunk["indexed_text"].startswith(
        "Viajes Nimbo · Política de cancelación y reembolsos (versión anterior) "
        "(POL-CAN-2023-01 v1, sustituido, 01/09/2023)\n"
    )


def test_pdf_lines_and_hyphenated_words_are_joined(markdown: Path, chunks_file: Path) -> None:
    chunk_corpus(markdown, chunks_file)

    law = [chunk for chunk in read_chunks(chunks_file) if chunk["source"] == "leyes/reglamento_prueba.pdf"]
    # «los pasa-» + «jeros recibirán una compensación» + «por valor de 400 euros.»: una frase, una línea.
    assert (
        "Artículo 2\n"
        "Cuando se haga referencia al presente artículo, los pasajeros recibirán una compensación "
        "por valor de 400 euros.\n"
        "La compañía aérea ofrecerá asistencia gratuita.\n"
    ) in law[0]["text"]
    assert not any(re.search(r"\w-\n", chunk["text"]) for chunk in law)


def test_pdf_header_and_footer_noise_is_removed(markdown: Path, chunks_file: Path) -> None:
    for document in (BOE_LAW, CONSOLIDATED_LAW, HEALTH_GUIDE):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    texts = {chunk["source"]: chunk["text"] for chunk in read_chunks(chunks_file) if chunk["page"] == 1}
    # DOUE: la cabecera se va; el «ES» que es un dato del texto, lejos de ella, se queda.
    assert texts["leyes/reglamento_prueba.pdf"].splitlines()[:6] == [
        "REGLAMENTO DE PRUEBA",
        "Artículo 1",
        "Los pasajeros recibirán una compensación por valor de 250 euros.",
        "Estados miembros citados:",
        "ES",
        "FR",
    ]
    assert texts["leyes/rdl_prueba.pdf"] == (
        "Artículo 1. Ámbito de aplicación.\nEsta ley se aplica a las relaciones entre consumidores y empresarios."
    )
    assert texts["leyes/consolidado_prueba.pdf"] == (
        "▼B\nArtículo 1\nEl presente Reglamento desarrolla la responsabilidad de las compañías aéreas."
    )
    assert texts["salud/sanidad_prueba.pdf"] == "## Antes del viaje\nVacúnese al menos 4 semanas antes del viaje."


def test_html_page_remnants_are_removed(markdown: Path, chunks_file: Path) -> None:
    for document in (TU_EUROPA, EXTERIORES_NEWS, AESA, EASA):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    texts = {chunk["source"]: chunk["text"] for chunk in read_chunks(chunks_file)}
    # Las secciones que son resto de la página (países, noticias, «Contacta», migas) no entran en el texto.
    europa = texts["salud/tueuropa_prueba.html"]
    assert "Elegir país" not in europa and "Austria" not in europa
    assert "## Solicitar la tarjeta sanitaria europea (TSE)" in europa
    italy = texts["seguridad/exteriores/exteriores_prueba_italia.html"]
    assert "Más información" not in italy and "Albares" not in italy
    aesa = texts["seguridad/aesa/aesa_prueba.html"]
    assert "Los líquidos, en envases de 100 ml o menos." in aesa
    assert not any(remnant in aesa for remnant in ("No encuentras", "Preguntas frecuentes", "Contacta"))
    easa = texts["seguridad/easa/easa_prueba.html"]
    assert "You are here" not in easa and "[Home]" not in easa
    assert "Some items are forbidden on board." in easa
    # «Compartir esta página» y lo que le sigue se van; lo de antes, en la misma sección, se queda.
    assert europa.endswith("Última comprobación: 16/09/2026")
    # Del icono de enlace externo se va el comentario; el enlace y su texto se quedan.
    assert "[Registro de viajeros" in italy and "registroviajeros.exteriores.gob.es" in italy
    assert "Se abre en ventana nueva (" not in italy


def test_parts_without_text_give_no_chunk(markdown: Path, chunks_file: Path) -> None:
    for document in (EMPTY_PAGES_LAW, SHORT_POLICY):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    # La página 2 solo tiene ruido del BOE y la 3 está vacía: no aportan texto ni páginas al trozo.
    law = [c for c in chunks if c["source"] == "leyes/rdl_paginas_vacias_prueba.pdf"]
    assert [(c["page"], c["last_page"]) for c in law] == [(1, 1)]
    assert "BOLETÍN" not in law[0]["text"]
    assert all(chunk["text"].strip() for chunk in chunks)


def test_unreviewed_reading_travels_in_the_card(markdown: Path, chunks_file: Path) -> None:
    for document in (HEALTH_GUIDE, BOE_LAW):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    # Sanidad se leyó con PaddleOCR-VL y nadie la ha revisado: su ficha lo dice en todos sus fragmentos.
    assert {c["reviewed"] for c in chunks if c["source"] == "salud/sanidad_prueba.pdf"} == {False}
    assert {c["reviewed"] for c in chunks if c["folder"] == "leyes"} == {True}


def test_same_markdown_gives_the_same_file(markdown: Path, tmp_path: Path) -> None:
    for document in EXTRA_DOCUMENTS:
        add_document(markdown, document)
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"

    main(["--markdown", str(markdown), "--out", str(first)])
    main(["--markdown", str(markdown), "--out", str(second)])

    # Mismo orden de documentos y de fragmentos: los `id` (por posición) no cambian entre una vuelta y otra.
    assert first.read_bytes() == second.read_bytes()
    assert [c["id"] for c in read_chunks(first)] == list(range(len(read_chunks(first))))


@pytest.mark.parametrize("state", ["missing", "empty"])
def test_without_markdown_nothing_is_chunked(state: str, tmp_path: Path, chunks_file: Path) -> None:
    markdown = tmp_path / "markdown"
    if state == "empty":
        markdown.mkdir()
    chunks_file.parent.mkdir(parents=True)
    chunks_file.write_text('{"id": 0}\n', encoding="utf-8")

    with pytest.raises(SystemExit, match=r"python -m rag\.conversion"):
        chunk_corpus(markdown, chunks_file)

    # El JSONL de la vuelta anterior se queda como estaba.
    assert chunks_file.read_text(encoding="utf-8") == '{"id": 0}\n'


@pytest.mark.parametrize(
    "content",
    [
        "# Sin ficha\n\nUn Markdown sin front matter.\n",
        "---\ntitle: Sin fuente\nfolder: salud\n---\n# Sin fuente\n\nUn front matter sin source.\n",
    ],
    ids=["no-front-matter", "no-source"],
)
def test_markdown_without_valid_front_matter_stops_without_half_written_jsonl(
    content: str, markdown: Path, chunks_file: Path
) -> None:
    # En medio del corpus: los documentos de antes ya se han leído cuando llega a él.
    broken = markdown / "salud" / "roto.md"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text(content, encoding="utf-8")
    chunks_file.parent.mkdir(parents=True)
    chunks_file.write_text('{"id": 0}\n', encoding="utf-8")

    with pytest.raises(SystemExit, match=r"salud/roto\.md"):
        chunk_corpus(markdown, chunks_file)

    assert chunks_file.read_text(encoding="utf-8") == '{"id": 0}\n'
    assert list(chunks_file.parent.iterdir()) == [chunks_file]


def test_short_header_stays_inside_the_document_chunk(markdown: Path, chunks_file: Path) -> None:
    """TRAVEL-022: la cabecera ya no es un fragmento aparte (en TRAVEL-017, si tenía menos de 25 palabras, se
    descartaba): va en el trozo con el resto del documento, como cualquier otra parte del texto."""
    add_document(markdown, BANNER_PAGE)

    chunk_corpus(markdown, chunks_file)

    (greece,) = [c for c in read_chunks(chunks_file) if c["source"].endswith("exteriores_prueba_grecia.html")]
    assert greece["text"].startswith("# Detalle recomendaciones de viaje")
    assert "Se recomienda viajar con el DNI" in greece["text"]


def test_invisible_format_characters_are_removed(markdown: Path, chunks_file: Path) -> None:
    for document in (INVISIBLE_PAGE, INVISIBLE_LAW):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    texts = {chunk["source"]: chunk["text"] for chunk in read_chunks(chunks_file)}
    # Sin los U+200B, «Alemania» y «desconocimiento» se pueden encontrar; el guion blando sigue uniendo «pasajeros».
    assert texts["seguridad/exteriores/exteriores_prueba_alemania.html"].endswith(
        "Para entrar en Alemania basta el DNI, pero por desconocimiento se viaja con pasaporte."
    )
    assert texts["leyes/ley_invisibles_prueba.pdf"] == "Artículo 1\nLos pasajeros recibirán la compensación."


# Revisión de código del cierre (2026-12-04): un caso por hallazgo, con documentos escritos aquí mismo.


def chunks_of(
    markdown: Path,
    chunks_file: Path,
    relative: str,
    metadata: dict[str, Any],
    body: str,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[dict]:
    """Trocea `markdown/` con un documento más (con ese tamaño y solape) y devuelve los fragmentos de ese
    documento."""
    write_document(markdown, relative, metadata, body)
    chunk_corpus(markdown, chunks_file, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return [chunk for chunk in read_chunks(chunks_file) if chunk["source"] == metadata["source"]]


def test_pdf_invisible_characters_do_not_break_lines_nor_hide_noise(markdown: Path, chunks_file: Path) -> None:
    body = (
        "<!-- página 1 -->\n"
        "﻿Diario Oficial de la Unión Europea\n"
        "ES\n"
        "Una línea sin punto\n"
        "​\n"
        "sigue aquí. Los pasa­\n"
        "­\n"
        "jeros cobran.\n"
    )
    (law,) = chunks_of(
        markdown, chunks_file, "leyes/invisibles.md", pdf_metadata("leyes/invisibles.pdf", "leyes"), body
    )
    # Una línea que solo tiene invisibles no rompe la unión de líneas, y la cabecera con U+FEFF se reconoce.
    assert law["text"] == "Una línea sin punto sigue aquí. Los pasajeros cobran."


def test_codes_cut_at_line_end_keep_their_hyphen(markdown: Path, chunks_file: Path) -> None:
    body = "<!-- página 1 -->\nVéase la política POL-CAN-\n2025-02 de la agencia.\n"
    (law,) = chunks_of(markdown, chunks_file, "leyes/codigo.md", pdf_metadata("leyes/codigo.pdf", "leyes"), body)
    assert "CAN2025" not in law["text"] and "POL-CAN-" in law["text"]


def test_markdown_without_body_gives_no_chunk(markdown: Path, chunks_file: Path) -> None:
    metadata = html_metadata("seguridad/easa/vacia.html", "seguridad")
    assert chunks_of(markdown, chunks_file, "seguridad/easa/vacia.md", metadata, "") == []


def test_subsections_of_a_remnant_section_are_remnants_too(markdown: Path, chunks_file: Path) -> None:
    body = (
        "# Detalle recomendaciones de viaje\n\n## Grecia\n\nTexto del país.\n\n"
        "## Más información\n\n### Noticia\n\nNoticia uno.\n\n## Otra sección\n\nOtro texto.\n"
    )
    metadata = html_metadata("seguridad/exteriores/grecia.html", "seguridad")
    (greece,) = chunks_of(markdown, chunks_file, "seguridad/exteriores/grecia.md", metadata, body)
    assert "Noticia" not in greece["text"] and "Más información" not in greece["text"]
    assert "## Grecia\n\nTexto del país." in greece["text"] and "## Otra sección\n\nOtro texto." in greece["text"]


def test_accordion_text_is_removed_from_headings(markdown: Path, chunks_file: Path) -> None:
    body = "# Preguntas\n\n### ¿Quién decide si es «necesario»? Abrir Cerrar\n\nEl médico del país.\n"
    metadata = html_metadata("salud/tueuropa_faq.html", "salud")
    chunks = chunks_of(markdown, chunks_file, "salud/tueuropa_faq.md", metadata, body, chunk_size=40, chunk_overlap=0)
    (answer,) = [chunk for chunk in chunks if chunk["text"] == "El médico del país."]
    assert answer["citation"] == "tueuropa_faq.html · ¿Quién decide si es «necesario»?"
    assert not any("Abrir Cerrar" in chunk["text"] for chunk in chunks)


@pytest.mark.parametrize(
    "content",
    [
        "---\nsource: x\ntitle: [sin cerrar\n---\nTexto.\n",
        "---\nsource: salud/roto.html\ntitle: Sin carpeta\nlicense: L\nofficial: true\nreviewed: true\n---\nTexto.\n",
        b"---\nsource: x\n---\nTexto \xff.\n",
        "---\nsource: salud/roto.pdf\nfolder: salud\ntitle: T\nlicense: L\nofficial: true\nreviewed: true\npages: 1\n"
        "---\n# Texto antes de la primera página\n<!-- página 1 -->\nTexto.\n",
        "---\nsource: salud/roto.pdf\nfolder: salud\ntitle: T\nlicense: L\nofficial: true\nreviewed: true\npages: 1\n"
        "---\nUn PDF sin marcas de página.\n",
    ],
    ids=["yaml-error", "missing-folder", "not-utf8", "text-before-page-1", "no-page-markers"],
)
def test_any_invalid_markdown_stops_naming_the_file(content: str | bytes, markdown: Path, chunks_file: Path) -> None:
    broken = markdown / "salud" / "roto.md"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    with pytest.raises(SystemExit, match=r"salud/roto\.md"):
        chunk_corpus(markdown, chunks_file)

    assert not chunks_file.exists()


def test_only_company_documents_can_supersede_another(markdown: Path, chunks_file: Path) -> None:
    for path in markdown.rglob("cancelacion_prueba.md"):
        path.unlink()  # sin la v2, nadie de empresa/ sustituye a la v1
    add_document(markdown, POLICY_V1)
    body = "# Guía\n\n## Cambios\n\nEsta guía sustituye a POL-CAN-2023-01 y sustituye a las anteriores.\n"
    metadata = html_metadata("salud/guia.html", "salud")
    chunks_of(markdown, chunks_file, "salud/guia.md", metadata, body)

    v1 = [c for c in read_chunks(chunks_file) if c["source"] == POLICY_V1]
    assert {c["status"] for c in v1} == {"vigente"}


def test_company_document_without_code_has_no_key(markdown: Path, chunks_file: Path) -> None:
    metadata = {**DOCUMENTS[POLICY][0], "source": "empresa/sin_codigo.md", "title": "Viajes Nimbo · Nota"}
    body = "# Viajes Nimbo · Nota\nResponsable: Atención al cliente\n\n## Aviso\n\nTexto del aviso.\n"
    (note,) = chunks_of(markdown, chunks_file, "empresa/sin_codigo.md", metadata, body)
    assert note["key"] is None
    assert note["indexed_text"].startswith("Viajes Nimbo · Nota\n")


# Los Parquet reales de tabiji (en git, CC BY 4.0), como en `test_rag_chunking_tabiji.py`.
TABIJI = Path(__file__).resolve().parents[1] / "corpus" / "general" / "tabiji"
INTERNAL = "empresa/interno/manual_prueba.md"


def test_chunks_carry_audience(markdown: Path, chunks_file: Path) -> None:
    """AC-8 de TRAVEL-019: los fragmentos de `empresa/` llevan el público de su cabecera («Público: interno») y el resto
    (aquí, una ley, una página de Exteriores y tabiji) es para el cliente."""
    metadata = {**DOCUMENTS[POLICY][0], "source": INTERNAL, "title": "Viajes Nimbo · Manual del agente"}
    body = (
        "# Viajes Nimbo · Manual del agente\n"
        "Documento INT-MAN-01 · Versión 1 · Vigente desde 01/01/2025\n"
        "Responsable: Operaciones\n"
        "Ámbito: interno · Público: interno\n\n"
        "## Comisiones\n\n"
        "La comisión de los proveedores hoteleros es del 12 %.\n"
    )
    write_document(markdown, INTERNAL, metadata, body)

    chunk_corpus(markdown, chunks_file, TABIJI)

    chunks = read_chunks(chunks_file)
    audience = {source: {c["audience"] for c in chunks if c["source"] == source} for source in (INTERNAL, POLICY)}
    assert audience == {INTERNAL: {"interno"}, POLICY: {"cliente"}}
    outside = [c for c in chunks if c["folder"] != "empresa"]
    assert {c["folder"] for c in outside} == {"leyes", "seguridad", "general"}
    assert {c["audience"] for c in outside} == {"cliente"}


# Las leyes y la guía de Sanidad (TRAVEL-022), con líneas de más de 80 caracteres: con trozos de 150 y sin solape,
# cada línea sale en su trozo, y se ve la etiqueta de cada sitio.
LINE = "texto de relleno del apartado para que la línea pase de ochenta caracteres y salga sola"
SMALL_SIZE = 150
RDL_BODY = (
    "<!-- página 1 -->\n"
    "LIBRO PRIMERO. Disposiciones generales . . . . . . . . . . . . . . . . . . . . . . . . . . 5\n"
    f"Primera línea de la ley, {LINE}.\n"
    "<!-- página 2 -->\n"
    "LIBRO CUARTO\n"
    "Viajes combinados y servicios de viaje vinculados\n"
    "BOLETÍN OFICIAL DEL ESTADO\n"
    "LEGISLACIÓN CONSOLIDADA\n"
    "Página 2\n"
    "<!-- página 3 -->\n"
    "TÍTULO II\n"
    "Viajes combinados\n"
    "CAPÍTULO IV\n"
    "Ejecución del viaje combinado\n"
    "Artículo 161.  Responsabilidad por la ejecución del viaje combinado y derecho de\n"
    "resarcimiento.\n"
    f"1. Los organizadores responderán, {LINE}.\n"
    "Disposición transitoria primera.  Garantía comercial.\n"
    f"Lo dispuesto en esta disposición, {LINE}.\n"
)
DIRECTIVE_BODY = (
    "<!-- página 1 -->\n"
    "Considerando lo siguiente:\n"
    f"(1) Los viajes combinados, {LINE}.\n"
    "CAPÍTULO III\n"
    "MODIFICACIONES DEL CONTRATO DE VIAJE COMBINADO ANTES DEL INICIO DEL VIAJE\n"
    "Artículo 12\n"
    "Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje\n"
    f"1. Los Estados miembros garantizarán, {LINE}.\n"
    "<!-- página 2 -->\n"
    "ANEXO I\n"
    "Parte A\n"
    f"Formulario de información normalizada, {LINE}.\n"
    "Artículo 2, apartado 1\n"
    f"Otra fila de la tabla de correspondencias, {LINE}.\n"
)
REGULATION_BODY = (
    f"<!-- página 1 -->\nArtículo 7\nDerecho a compensación\n1. Los pasajeros recibirán una compensación, {LINE}.\n"
)


def section_with(chunks: Iterable[dict[str, Any]], phrase: str) -> str:
    """El sitio del único trozo que contiene la frase."""
    (chunk,) = [chunk for chunk in chunks if phrase in chunk["text"]]
    return chunk["section"]


def law_chunks(markdown: Path, chunks_file: Path, name: str, body: str) -> dict[str, dict[str, Any]]:
    """Los trozos de una ley de prueba (trozos de una línea), por el principio de su texto."""
    metadata = pdf_metadata(f"leyes/{name}.pdf", "leyes")
    chunks = chunks_of(
        markdown, chunks_file, f"leyes/{name}.md", metadata, body, chunk_size=SMALL_SIZE, chunk_overlap=0
    )
    return {chunk["text"][:30]: chunk for chunk in chunks}


def test_law_place_is_the_path_with_names(markdown: Path, chunks_file: Path) -> None:
    """AC-4 (TRAVEL-022): en una ley, el sitio es la ruta con sus nombres: Libro · Título · Capítulo · Artículo en el
    RDL (a través del salto de página y del pie del BOE), Capítulo · Artículo en la Directiva (nombres debajo, en
    mayúsculas el del capítulo) y Artículo en los Reglamentos. La cita lleva solo el artículo."""
    rdl = law_chunks(markdown, chunks_file, "rdl_prueba", RDL_BODY)["1. Los organizadores responder"]
    directive = law_chunks(markdown, chunks_file, "directiva_prueba", DIRECTIVE_BODY)["1. Los Estados miembros garant"]
    regulation = law_chunks(markdown, chunks_file, "reglamento_prueba_7", REGULATION_BODY)[
        "1. Los pasajeros recibirán una"
    ]

    assert rdl["section"] == (
        "Libro cuarto. Viajes combinados y servicios de viaje vinculados · Título II. Viajes combinados · "
        "Capítulo IV. Ejecución del viaje combinado · Artículo 161. Responsabilidad por la ejecución del viaje "
        "combinado y derecho de resarcimiento"
    )
    assert rdl["citation"] == "rdl_prueba.pdf · art. 161 · pág. 3"
    assert rdl["indexed_text"].startswith(f"Documento de prueba leyes/rdl_prueba.pdf · {rdl['section']}\n")
    assert directive["section"] == (
        "Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 12. "
        "Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje"
    )
    assert regulation["section"] == "Artículo 7. Derecho a compensación"


def test_what_is_not_law_structure_stays_out_of_the_path(markdown: Path, chunks_file: Path) -> None:
    """AC-10 (TRAVEL-022): el índice del RDL no abre ninguna ruta; los considerandos llevan «Considerandos»; un anexo
    cierra la ruta («Anexo I · Parte A») y una fila «Artículo 2, apartado 1» de su tabla no es un artículo; una
    disposición del final ya no lleva la ruta del Libro cuarto."""
    rdl = law_chunks(markdown, chunks_file, "rdl_prueba", RDL_BODY)
    directive = law_chunks(markdown, chunks_file, "directiva_prueba", DIRECTIVE_BODY)

    assert rdl["Primera línea de la ley, texto"]["section"] == ""
    assert rdl["Lo dispuesto en esta disposici"]["section"] == "Disposición transitoria primera. Garantía comercial"
    assert section_with(directive.values(), "(1) Los viajes combinados") == "Considerandos"
    assert directive["Formulario de información norm"]["section"] == "Anexo I · Parte A"
    assert directive["Otra fila de la tabla de corre"]["section"] == "Anexo I · Parte A"
    assert (
        directive["Otra fila de la tabla de corre"]["citation"] == "directiva_prueba.pdf · Anexo I · Parte A · pág. 2"
    )


def test_health_guide_place_is_part_and_theme(markdown: Path, chunks_file: Path) -> None:
    """AC-5 (TRAVEL-022): en Sanidad, el título que el OCR repite al principio de cada página («Antes del viaje») es
    la parte, y el último que no se repite es el tema: «Antes del viaje · Prevención del DENGUE…» (opción C)."""
    body = (
        "<!-- página 24 · PaddleOCR-VL-1.6 · sin revisar -->\n"
        "## Antes del viaje\n"
        "## Prevención del DENGUE, CHIKUNGUNYA y VIRUS ZIKA\n"
        f"El dengue se transmite por mosquitos, {LINE}.\n"
        "<!-- página 26 · PaddleOCR-VL-1.6 · sin revisar -->\n"
        "LA SALUD TAMBIÉN VIAJA\n"
        "## Antes del viaje\n"
        f"El virus Chikungunya se transmite por mosquitos del género Aedes, {LINE}.\n"
    )
    metadata = pdf_metadata("salud/sanidad_prueba.pdf", "salud", method="paddleocr-vl", reviewed=False)
    chunks = chunks_of(
        markdown, chunks_file, "salud/sanidad_prueba.md", metadata, body, chunk_size=SMALL_SIZE, chunk_overlap=0
    )

    (chikungunya,) = [chunk for chunk in chunks if chunk["text"].startswith("El virus Chikungunya")]
    assert chikungunya["section"] == "Antes del viaje · Prevención del DENGUE, CHIKUNGUNYA y VIRUS ZIKA"
    assert chikungunya["citation"] == "sanidad_prueba.pdf · Prevención del DENGUE, CHIKUNGUNYA y VIRUS ZIKA · pág. 26"


def test_chunk_size_and_overlap_are_options(markdown: Path, chunks_file: Path) -> None:
    """AC-6 (TRAVEL-022): `--chunk-size` y `--chunk-overlap` cambian el troceo del Markdown (no el de tabiji), y
    cada trozo lleva con qué tamaño y solape salió; sin ellos, 1500/200."""
    long_body = "# Guía\n\n" + "".join(f"## Apartado {n}\n\nA {n}: {ANSWER}\n\n" for n in range(1, 10))
    write_document(markdown, "salud/guia_larga.md", html_metadata("salud/guia_larga.html", "salud"), long_body)
    default_file, small_file = chunks_file.with_name("default.jsonl"), chunks_file.with_name("small.jsonl")

    main(["--markdown", str(markdown), "--out", str(default_file), "--only", "markdown"])
    main(["--markdown", str(markdown), "--out", str(small_file), "--only", "markdown"] + SIZE_1000)

    default, small = read_chunks(default_file), read_chunks(small_file)
    assert {(c["chunk_size"], c["chunk_overlap"]) for c in default} == {(1500, 200)}
    assert {(c["chunk_size"], c["chunk_overlap"]) for c in small} == {(1000, 150)}
    assert max(len(c["text"]) for c in default) > 1000
    assert max(len(c["text"]) for c in small) <= 1000


SIZE_1000 = ["--chunk-size", "1000", "--chunk-overlap", "150"]


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--chunk-size", "1500", "--chunk-overlap", "2000"], r"--chunk-overlap .* \(2000 con 1500\)"),
        (["--chunk-size", "1500", "--chunk-overlap", "1500"], r"--chunk-overlap .* \(1500 con 1500\)"),
        (["--chunk-size", "0"], r"--chunk-size tiene que ser mayor que 0 \(es 0\)"),
        (["--chunk-size", "-5"], r"--chunk-size tiene que ser mayor que 0 \(es -5\)"),
    ],
    ids=["overlap_bigger", "overlap_equal", "size_zero", "size_negative"],
)
def test_impossible_size_or_overlap_stops_without_writing(
    options: list[str], message: str, markdown: Path, chunks_file: Path
) -> None:
    """AC-14 (TRAVEL-022): un solape mayor o igual que el tamaño, o un tamaño de 0 o menos, paran el comando con un
    mensaje que dice qué valor está mal, y `chunks.jsonl` no cambia."""
    chunks_file.parent.mkdir(parents=True)
    chunks_file.write_text('{"id": 0}\n', encoding="utf-8")

    with pytest.raises(SystemExit, match=message):
        main(["--markdown", str(markdown), "--out", str(chunks_file), "--only", "markdown", *options])

    assert chunks_file.read_text(encoding="utf-8") == '{"id": 0}\n'


def test_heading_path_labels_like_sections(markdown: Path, chunks_file: Path) -> None:
    """AC-2 (TRAVEL-022), la ruta de títulos de TRAVEL-017: un «###» sin «##» encima sale solo, uno bajo un «##» va
    con su ruta, y un «####» no cambia el sitio."""
    body = (
        f"# Dangerous Goods\n\n### Lithium batteries\n\nSpare batteries go in cabin baggage, {LINE}.\n\n"
        f"## Liquids\n\n### Medicines\n\nMedicines are allowed in cabin baggage, {LINE}.\n\n"
        f"#### Insulin\n\nInsulin pens are allowed too, {LINE}.\n"
    )
    metadata = html_metadata("seguridad/easa/niveles.html", "seguridad")
    chunks = chunks_of(
        markdown, chunks_file, "seguridad/easa/niveles.md", metadata, body, chunk_size=SMALL_SIZE, chunk_overlap=0
    )

    assert section_with(chunks, "Spare batteries") == "Lithium batteries"
    assert section_with(chunks, "Medicines are allowed") == "Liquids › Medicines"
    assert section_with(chunks, "Insulin pens") == "Liquids › Medicines"


def test_current_document_added_brings_the_policy(
    markdown: Path, chunks_file: Path, tmp_path: Path, fake_encoder: FakeEncoder
) -> None:
    """AC-12 (TRAVEL-022): la regla «sustituye a» sigue marcando la v1, y cuando una búsqueda la devuelve, el vigente
    que se añade (`nuevos[:1]` de `12_buscar.py`) es el primer trozo de la v2: con la política, no solo su cabecera."""
    add_document(markdown, POLICY_V1)
    chunk_corpus(markdown, chunks_file)
    build_index(chunks_file, tmp_path / "index")

    result = search(
        "Con más de 15 días de antelación la cancelación no tiene coste",
        mode="lexical",
        reranker="none",
        k=1,
        index_dir=tmp_path / "index",
    )

    found, added = result.hits
    assert (found.source, found.status, added.added) == (POLICY_V1, "sustituido", True)
    assert added.source == DOCUMENTS[POLICY][0]["source"]
    assert "## Cancelación de un paquete\nLa penalización depende de los días" in added.text
