"""TRAVEL-017: trocear el Markdown de la fase 4 en fragmentos con su ficha (como `10_corpus.py` del tema 7 S2)."""

import re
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
    SKIPPED_LEVELS,
    TU_EUROPA,
    add_document,
    html_metadata,
    pdf_metadata,
    read_chunks,
    write_document,
)

from rag.chunking import chunk_corpus
from rag.chunking.__main__ import main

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


def test_command_chunks_every_document_into_jsonl(
    markdown: Path, chunks_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--markdown", str(markdown), "--out", str(chunks_file), "--only", "markdown"])

    chunks = read_chunks(chunks_file)
    assert chunks
    assert all(FIELDS <= chunk.keys() for chunk in chunks)
    assert {chunk["source"] for chunk in chunks} == {metadata["source"] for metadata, _ in DOCUMENTS.values()}
    assert f"3 documentos, {len(chunks)} fragmentos" in capsys.readouterr().out


def test_pdf_documents_are_chunked_by_page(markdown: Path, chunks_file: Path) -> None:
    chunk_corpus(markdown, chunks_file)

    law = [chunk for chunk in read_chunks(chunks_file) if chunk["source"] == "leyes/reglamento_prueba.pdf"]
    # Una página = un fragmento; la página 3 (400 palabras) sale en dos, 32 líneas + 8, marcadas «(2)».
    assert [(chunk["page"], chunk["section"]) for chunk in law] == [(1, ""), (2, ""), (3, ""), (3, "(2)")]
    assert [chunk["citation"] for chunk in law] == [
        "reglamento_prueba.pdf · pág. 1",
        "reglamento_prueba.pdf · pág. 2",
        "reglamento_prueba.pdf · pág. 3",
        "reglamento_prueba.pdf · pág. 3",
    ]
    assert "250 euros" in law[0]["text"]
    assert "asistencia gratuita" in law[1]["text"]
    first, second = law[2]["text"].splitlines(), law[3]["text"].splitlines()
    assert (len(first), len(second)) == (32, 8)
    assert first[0].startswith("Línea 1 ") and second[-1].startswith("Línea 40 ")


def test_markdown_is_cut_by_headings_up_to_h3(markdown: Path, chunks_file: Path) -> None:
    chunk_corpus(markdown, chunks_file)

    page = [c for c in read_chunks(chunks_file) if c["source"] == "seguridad/exteriores/exteriores_prueba.html"]
    # La ruta empieza en el «##»: el «#» es el título de la página y, sin texto debajo, no da fragmento.
    assert [chunk["section"] for chunk in page] == [
        "Francia",
        "Francia › Seguridad",
        "Francia › Direcciones y teléfonos",
        "Francia › Direcciones y teléfonos (2)",
    ]
    assert [chunk["page"] for chunk in page] == [None] * 4
    _, security, phones, phones_2 = page
    assert security["citation"] == "exteriores_prueba.html · Francia › Seguridad"
    # Un «####» no corta: su texto sigue en la sección de su «###».
    assert "#### En París" in security["text"] and "carteristas" in security["text"]
    # Más de 320 palabras: se parte por líneas.
    assert phones["text"].startswith("Teléfono 1 ") and phones_2["text"].splitlines()[-1].startswith("Teléfono 40 ")


def test_heading_without_parent_level_starts_its_own_path(markdown: Path, chunks_file: Path) -> None:
    add_document(markdown, SKIPPED_LEVELS)

    chunk_corpus(markdown, chunks_file)

    sections = [
        c["section"] for c in read_chunks(chunks_file) if c["source"] == "seguridad/easa/easa_niveles_prueba.html"
    ]
    # Del «#» al «###» sin «##»: cada «###» sale solo, no colgado del anterior; bajo un «##», con su ruta.
    assert sections == ["Lithium batteries", "E-cigarettes", "Liquids › Medicines"]


def test_indexed_text_starts_with_context_header(markdown: Path, chunks_file: Path) -> None:
    chunk_corpus(markdown, chunks_file)

    chunks = {chunk["citation"]: chunk for chunk in read_chunks(chunks_file)}
    law_page = chunks["reglamento_prueba.pdf · pág. 2"]
    security = chunks["exteriores_prueba.html · Francia › Seguridad"]
    # La cabecera de contexto (título del documento y su página o sección) y, debajo, el texto del fragmento.
    assert law_page["indexed_text"] == ("Reglamento de prueba, derechos de los pasajeros · pág. 2\n" + law_page["text"])
    assert security["indexed_text"] == (
        "Exteriores · Recomendaciones de viaje: Prueba · Francia › Seguridad\n" + security["text"]
    )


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
    assert {c["superseded_evidence"] for c in v1} == {"cancelacion_prueba.md · Cabecera"}
    assert {c["superseded_mention"] for c in v1} == {"sustituye a POL-CAN-2023-01"}
    assert {c["status"] for c in v2} == {"vigente"}
    # La cabecera del texto indexado lleva (código y versión, estado, fecha), como en clase.
    v1_section = next(c for c in v1 if c["section"] == "Cancelación de un paquete")
    assert v1_section["indexed_text"].startswith(
        "Viajes Nimbo · Política de cancelación y reembolsos (versión anterior) "
        "(POL-CAN-2023-01 v1, sustituido, 01/09/2023) · Cancelación de un paquete\n"
    )


def test_pdf_lines_and_hyphenated_words_are_joined(markdown: Path, chunks_file: Path) -> None:
    chunk_corpus(markdown, chunks_file)

    law = [chunk for chunk in read_chunks(chunks_file) if chunk["source"] == "leyes/reglamento_prueba.pdf"]
    # «los pasa-» + «jeros recibirán una compensación» + «por valor de 400 euros.»: una frase, una línea.
    assert law[1]["text"] == (
        "Artículo 2\n"
        "Cuando se haga referencia al presente artículo, los pasajeros recibirán una compensación "
        "por valor de 400 euros.\n"
        "La compañía aérea ofrecerá asistencia gratuita."
    )
    assert not any(re.search(r"\w-\n", chunk["text"]) for chunk in law)


def test_pdf_header_and_footer_noise_is_removed(markdown: Path, chunks_file: Path) -> None:
    for document in (BOE_LAW, CONSOLIDATED_LAW, HEALTH_GUIDE):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    texts = {chunk["source"]: chunk["text"] for chunk in read_chunks(chunks_file) if chunk["page"] == 1}
    # DOUE: la cabecera se va; el «ES» que es un dato del texto, lejos de ella, se queda.
    assert texts["leyes/reglamento_prueba.pdf"].splitlines() == [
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

    chunks = read_chunks(chunks_file)

    def sections(source: str) -> list[str]:
        return [chunk["section"] for chunk in chunks if chunk["source"] == source]

    # Las secciones que son resto de la página (países, noticias, «Contacta», migas) no dan fragmento.
    assert sections("salud/tueuropa_prueba.html") == [
        "Cabecera",
        "Solicitar la tarjeta sanitaria europea (TSE)",
        "¿Necesitas recurrir a los servicios de asistencia?",
    ]
    assert sections("seguridad/exteriores/exteriores_prueba_italia.html") == ["Italia"]
    assert sections("seguridad/aesa/aesa_prueba.html") == ["¿Qué no puedo transportar como equipaje de mano?"]
    assert sections("seguridad/easa/easa_prueba.html") == ["Cabecera"]
    texts = {chunk["citation"]: chunk["text"] for chunk in chunks}
    # «Compartir esta página» y lo que le sigue se van; lo de antes, en la misma sección, se queda.
    assert texts["tueuropa_prueba.html · ¿Necesitas recurrir a los servicios de asistencia?"] == (
        "Última comprobación: 16/09/2026"
    )
    # Del icono de enlace externo se va el comentario; el enlace y su texto se quedan.
    italy = texts["exteriores_prueba_italia.html · Italia"]
    assert "[Registro de viajeros" in italy and "registroviajeros.exteriores.gob.es" in italy
    assert "Se abre en ventana nueva (" not in italy
    assert texts["easa_prueba.html · Cabecera"].startswith("Some items are forbidden on board.")


def test_parts_without_text_give_no_chunk(markdown: Path, chunks_file: Path) -> None:
    for document in (EMPTY_PAGES_LAW, SHORT_POLICY):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    chunks = read_chunks(chunks_file)
    # La página 2 solo tiene ruido del BOE y la 3 está vacía: ninguna da fragmento.
    assert [c["page"] for c in chunks if c["source"] == "leyes/rdl_paginas_vacias_prueba.pdf"] == [1]
    # La cabecera de empresa/ (15 palabras, menos de 25) y «## Equipaje especial», sin texto, tampoco.
    assert [c["section"] for c in chunks if c["source"] == SHORT_POLICY] == ["Equipaje de mano"]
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


def test_short_header_gives_no_chunk_in_any_document(markdown: Path, chunks_file: Path) -> None:
    add_document(markdown, BANNER_PAGE)

    chunk_corpus(markdown, chunks_file)

    # Como `leer_md` de clase: la cabecera de menos de 25 palabras (aquí, solo el banner) no da fragmento.
    sections = [c["section"] for c in read_chunks(chunks_file) if c["source"].endswith("exteriores_prueba_grecia.html")]
    assert sections == ["Grecia"]


def test_invisible_format_characters_are_removed(markdown: Path, chunks_file: Path) -> None:
    for document in (INVISIBLE_PAGE, INVISIBLE_LAW):
        add_document(markdown, document)

    chunk_corpus(markdown, chunks_file)

    texts = {chunk["citation"]: chunk["text"] for chunk in read_chunks(chunks_file)}
    # Sin los U+200B, «Alemania» y «desconocimiento» se pueden encontrar; el guion blando sigue uniendo «pasajeros».
    assert texts["exteriores_prueba_alemania.html · Alemania"] == (
        "Para entrar en Alemania basta el DNI, pero por desconocimiento se viaja con pasaporte."
    )
    assert texts["ley_invisibles_prueba.pdf · pág. 1"] == "Artículo 1\nLos pasajeros recibirán la compensación."


# Revisión de código del cierre (2026-12-04): un caso por hallazgo, con documentos escritos aquí mismo.


def chunks_of(markdown: Path, chunks_file: Path, relative: str, metadata: dict[str, Any], body: str) -> list[dict]:
    """Trocea `markdown/` con un documento más y devuelve los fragmentos de ese documento."""
    write_document(markdown, relative, metadata, body)
    chunk_corpus(markdown, chunks_file)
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
    sections = [
        c["section"] for c in chunks_of(markdown, chunks_file, "seguridad/exteriores/grecia.md", metadata, body)
    ]
    assert sections == ["Grecia", "Otra sección"]


def test_accordion_text_is_removed_from_headings(markdown: Path, chunks_file: Path) -> None:
    body = "# Preguntas\n\n### ¿Quién decide si es «necesario»? Abrir Cerrar\n\nEl médico del país.\n"
    metadata = html_metadata("salud/tueuropa_faq.html", "salud")
    (faq,) = chunks_of(markdown, chunks_file, "salud/tueuropa_faq.md", metadata, body)
    assert faq["citation"] == "tueuropa_faq.html · ¿Quién decide si es «necesario»?"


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
    assert note["indexed_text"].startswith("Viajes Nimbo · Nota · Aviso\n")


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
