# AGENTS.md — `rag/`

> Estado: **fase 4 hecha salvo Sanidad** (TRAVEL-015, 2026-12-03). `python -m rag.conversion` convierte el corpus a
> `markdown/` con metadata: 42 de 43 documentos; la guía de Sanidad espera su lectura con PaddleOCR-VL (TRAVEL-016).
> Siguiente: TRAVEL-016 y la fase 8 (búsqueda).

## Propósito

Corpus documental (`corpus/`), conversión a Markdown con metadata (`corpus/` → `markdown/`, código en
`src/rag/conversion/`) y búsqueda híbrida BM25 + FAISS + RRF + reranker (sección 4, fase 8).

Depende de: `contracts`, `telemetry`. Detalle de diseño en [`../PROYECTO.md`](../PROYECTO.md).

## Archivos clave

- `src/rag/__init__.py`: punto de entrada del paquete (`import rag`).
- `src/rag/conversion/` (TRAVEL-015): `convert.py` (`convert_corpus()`, `ConversionSummary`, lectores de PDF y HTML,
  `SOURCES.md` y front matter), `reading.py` (lecturas guardadas de PaddleOCR-VL: copia de `lectura.py` del tema 7
  S3), `second_reader.py` (segundo lector: copia de `_md.py` y `convert_docs.py` de any-to-any), `__main__.py` (el
  comando y la lista `OCR_DOCUMENTS`).
- `tests/`: tests con pytest. `test_rag_conversion.py` monta un corpus pequeño en `tmp_path` (`conversion_corpus.py`:
  PDF creados con PyMuPDF, HTML y `SOURCES.md` con sus huellas, y una lectura guardada).
- `conversion/readings/`: lecturas guardadas de PaddleOCR-VL, una por PDF, en la misma ruta que el PDF en
  `corpus/` con `.json` (`salud/<nombre>.json`; formato de `08_leer_documentos.py --guardar`). Las genera TRAVEL-016.
- `corpus/leyes/`
- `corpus/seguridad/`
- `corpus/salud/`
- `corpus/empresa/`
- `corpus/general/`
- `conversion/`
- `markdown/`

## Función pública

La búsqueda (`rag.search()`) llega en la fase 8. La conversión es un proceso por lotes, como `database.seed`:
`rag.conversion.convert_corpus(corpus_dir, output_dir, *, readings_dir, ocr_documents) -> ConversionSummary` y el
comando `python -m rag.conversion` (opciones `--corpus`, `--out`, `--readings`; por defecto, las carpetas de `rag/`).

## Ejecutar y testear

Desde la raíz `travel-agency/`:

```bash
uv sync
uv run pytest rag/tests
uv run python -m rag.conversion        # corpus/ → markdown/ (unos 6 s, sin PaddleOCR ni red); eventos en logs/conversion/
```

Variables en `.env` (copiar de `.env.example`): `RAG_EMBEDDING_MODEL`, `RAG_RERANKER_MODEL`.

## Corpus y licencias

- `corpus/SOURCES.md`: una fila por archivo (`Archivo` · `Título` · `URL` · `Descarga` · `Licencia` · `Carpeta` ·
  `En git` · `SHA-256`). Licencia poco clara → el documento no entra.
- `corpus/seguridad/aesa/` y `corpus/seguridad/exteriores/` son **de uso privado**: están en `.gitignore` y se
  vuelven a descargar desde la URL de su fila. Los archivos de más de 10 MB también van fuera de git (regla por
  archivo en `.gitignore`).
- Los originales no se tocan: la conversión (fase 4) escribe en `markdown/`.

Documentos de `empresa/` (TRAVEL-004): Markdown al estilo de DropLab (`politica_reembolsos.md` del tema 7), con esta
cabecera, que se lee con las mismas expresiones que `leer_md` de `S2/10_corpus.py`:

```text
# Viajes Nimbo · <título>
Documento <CÓDIGO> · Versión <n> · Vigente desde <dd/mm/aaaa>
Responsable: <área>
Ámbito: <subcarpeta> · Público: cliente|interno
```

- `Público: interno` solo en `interno/` (no se cita a clientes); `pruebas/documento_trampa.md` lleva una instrucción
  inyectada a propósito y no es documentación real.
- Versiones: `politicas/historico/` guarda la política de cancelación antigua (POL-CAN-2023-01, hasta el 28/02/2025);
  la vigente dice «sustituye a POL-CAN-2023-01». Las reservas de `database/data/` caen a los dos lados del cambio.
- Los datos (sedes, horarios, niveles, plazos) son los mismos en todos los documentos y cuadran con `database/`
  (niveles `basico`/`plata`/`oro`, `paquete`/`solo_vuelo`, `turista`/`business`, 6 aerolíneas, compensaciones
  250/400/600 €). Si cambias una cifra, búscala en todos (`grep -rn` en `corpus/empresa/`), FAQ incluida.
- Correos y webs solo en `viajesnimbo.example`; empresa, CIF y licencia, ficticios.

Comprobar el corpus cuando cambie (desde `travel-agency/`; no hay tests, es un entregable de datos):

```bash
cd rag/corpus
# Huellas: todos OK (las filas de empresa/ llevan «—» y se saltan)
grep '^| [a-z]' SOURCES.md | awk -F' \\| ' '{gsub(/^\| /,"",$1); gsub(/ \|$/,"",$8); if ($8 != "—") print $8"  "$1}' | sha256sum -c --quiet
# Cada archivo con su fila: sin salida
diff <(find . -type f ! -name .gitkeep ! -name SOURCES.md | sed 's|^\./||' | sort) \
     <(grep '^| [a-z]' SOURCES.md | awk -F' \\| ' '{gsub(/^\| /,"",$1); print $1}' | sort)
cd ../..
git check-ignore rag/corpus/seguridad/aesa rag/corpus/seguridad/exteriores   # las dos carpetas
git ls-files rag/corpus/seguridad/aesa rag/corpus/seguridad/exteriores       # sin salida
find rag/corpus -type f -size +10M | xargs -r git check-ignore -v            # cada uno, ignorado
```

## Decisiones y trampas

- Solo se importa la función pública de otros paquetes, nunca sus módulos internos.
- Qué hay en cada carpeta: `leyes/` (EUR-Lex y BOE, PDF), `salud/` (guía del Ministerio de Sanidad y Tu Europa),
  `seguridad/` (EASA, AESA y Exteriores, HTML tal cual se sirve), `general/tabiji/` (5 tablas Parquet en inglés,
  registros y no documentos: la fase 4 tiene que pasarlos a texto). Detalle y licencias en `SOURCES.md`.
- El Yellow Book de CDC no se puede descargar gratis (y CDC bloquea `curl`): se descartó, ver `PROYECTO.md` §4.
- Las páginas HTML cambian en origen: una nueva descarga da otra huella y hay que actualizar su fila.

## Conversión a Markdown (TRAVEL-015)

- **Un lector por documento.** Leyes: capa de texto con PyMuPDF, página a página y tal cual (sin escapar); MarkItDown
  pega las palabras de los PDF de EUR-Lex. HTML: MarkItDown sobre el `<main>` (fuera menús, cabecera y pie); cada
  imagen queda como `<!-- imagen: alt (ruta) -->`. `empresa/`: copia. Sanidad (`OCR_DOCUMENTS`): su capa de texto está
  rota (frases duplicadas, palabras partidas), así que se monta desde la lectura guardada de PaddleOCR-VL, con cada
  página «sin revisar» y sus cifras comprobadas con la capa de texto. Si falta la lectura, falla con
  `missing_reading`: nunca se usa la capa de texto rota en su lugar.
- **Metadata.** Cada `.md` empieza con un bloque YAML sacado de su fila de `SOURCES.md` (`source`, `title`, `url`,
  `license`, `folder`, `official`, `sha256`) más `method` (`copy` / `text` / `html` / `paddleocr-vl`), `pages`,
  `reviewed` y `empty_pages`. Cada página de un PDF empieza con `<!-- página N -->` (con la nota «sin revisar» si la
  leyó PaddleOCR-VL): la fase 8 la usa para citar. Código, versión y vigencia de `empresa/` se leen de su cabecera.
- **Fallos sin parar el lote**, con su motivo en el resumen y en `error_type`: `not_in_sources` y `sha256_mismatch`
  (el original no cuadra con `SOURCES.md`: vuelve a descargarlo o actualiza su fila), `unreadable`, `missing_reading`
  y `incomplete_reading` (a la lectura guardada le faltan páginas del PDF). Antes de convertir un documento se borra
  su `.md` anterior, así uno que ahora falla no deja el viejo; y cada `.md` se escribe en `.md.tmp` y se renombra, así
  nunca queda uno cortado (un `.md.tmp` suelto es de una escritura fallida: está en `.gitignore`). Si el segundo lector
  falla, el documento se convierte con el aviso «el segundo lector falló: …». tabiji (`general/`) y los ocultos
  (`.gitkeep`) no se convierten. La extensión no distingue mayúsculas; `.htm` y `.xhtml` son HTML.
- **Avisos esperados del segundo lector** (son para la revisión, no fallos): en las leyes, pypdf pega palabras
  (`ConveniodeMontreal`) y cambia el orden de la cabecera del Diario Oficial, y los números de lista salen
  renumerados; en Exteriores, BeautifulSoup parte las capitulares (`<span>E</span><span>xisten`); en AESA, los enlaces
  internos con espacios cuentan como palabras. Una página con menos de 25 caracteres se avisa como «sin texto».
- **Git**: `markdown/` va a git salvo `seguridad/aesa/` y `seguridad/exteriores/` (uso privado; el repo es público).
  Las cabeceras y pies repetidos de los PDF siguen en el Markdown: se quitan al trocear (fase 8), como `ruido_pdf`.
- Si cambia un original, vuelve a lanzar el comando: reescribe todos los `.md`. Si un original sale del corpus, su
  `.md` no se borra solo: bórralo a mano.
