# AGENTS.md — `rag/`

> Estado: **fase 4 hecha** (TRAVEL-015 y TRAVEL-016, 2026-12-03). `python -m rag.conversion` convierte los 43
> documentos del corpus a `markdown/` con metadata; la guía de Sanidad, desde su lectura guardada de PaddleOCR-VL
> (con errores de letras corregidos en TRAVEL-016, cada página «sin revisar»). Muestra revisada con Mario el
> 2026-12-04. **Fase 8 en curso**: TRAVEL-017 y TRAVEL-018 hechos (2026-12-04), `python -m rag.chunking` trocea
> `markdown/` y tabiji en `chunks/chunks.jsonl` (754 + 214 fragmentos). Siguiente: TRAVEL-019 (índice y
> `rag.search()`).

## Propósito

Corpus documental (`corpus/`), conversión a Markdown con metadata (`corpus/` → `markdown/`, código en
`src/rag/conversion/`), troceo en fragmentos con su ficha (`markdown/` → `chunks/chunks.jsonl`, código en
`src/rag/chunking/`) y búsqueda híbrida BM25 + FAISS + RRF + reranker (sección 4, fase 8).

Depende de: `contracts`, `telemetry` (y `duckdb` para leer los Parquet de tabiji). Detalle de diseño en [`../PROYECTO.md`](../PROYECTO.md).

## Archivos clave

- `src/rag/__init__.py`: punto de entrada del paquete (`import rag`).
- `src/rag/constants.py`: las rutas de cada paso (`CORPUS_DIR`, `READINGS_DIR`, `MARKDOWN_DIR`, `TABIJI_DIR`,
  `CHUNKS_PATH`, `INDEX_DIR`) y los nombres de sus archivos (`SOURCES_FILE`, `COMPANY_FOLDER` y los tres del índice:
  `INDEX_VECTORS_FILE`, `INDEX_CHUNKS_FILE`, `INDEX_INFO_FILE`). Cada paso lee lo que escribió el anterior: las rutas
  van aquí y no en cada comando. `paddleocr_reading.py` repite las suyas porque corre con `.venv-ocr` y no importa
  `rag`.
- `src/rag/utils.py`: leer y escribir esos archivos (`write_via_temp_file`, vía `.tmp` para no dejar nada a medias;
  `write_chunks` y `read_chunks`, un fragmento JSON por línea). Solo biblioteca estándar, para que la búsqueda no
  cargue las librerías de la conversión; lo que no sea leer o escribir estos archivos no va aquí.
- `src/rag/conversion/` (TRAVEL-015): `convert.py` (`convert_corpus()`, `ConversionSummary`, lectores de PDF y HTML,
  `SOURCES.md` y front matter), `reading.py` (lecturas guardadas de PaddleOCR-VL: copia de `lectura.py` del tema 7
  S3), `second_reader.py` (segundo lector: copia de `_md.py` y `convert_docs.py` de any-to-any), `__main__.py` (el
  comando y la lista `OCR_DOCUMENTS`), `paddleocr_reading.py` (TRAVEL-016: lee un PDF con PaddleOCR-VL y guarda la
  lectura, como `08_leer_documentos.py --guardar`; se lanza con `.venv-ocr`, no con el workspace).
- `src/rag/chunking/` (TRAVEL-017 y TRAVEL-018), copia de `10_corpus.py` del tema 7 S2 repartida en cuatro archivos:
  `chunk.py` (`chunk_corpus()`, `ChunkingSummary` y `build()`: junta los dos lectores, la cita, la regla «sustituye
  a», los ids y el texto indexado, como `construir`), `markdown.py` (el lector del Markdown: `leer_md`, `leer_pdf`,
  `unir_lineas`, `ruido_pdf` y los restos de los HTML), `tabiji.py` (el lector de los Parquet de tabiji, como
  `leer_llamada`), `common.py` (lo que usan los dos: `split_long`, que es `partir`, y los campos de `empresa/`) y
  `__main__.py` (el comando). `markdown.py` y `tabiji.py` no se importan entre sí: solo de `common.py`.
- `tests/`: tests con pytest. `test_rag_conversion.py` monta un corpus pequeño en `tmp_path` (`conversion_corpus.py`:
  PDF creados con PyMuPDF, HTML y `SOURCES.md` con sus huellas, y una lectura guardada).
  `test_rag_paddleocr_reading.py` prueba el script con un PaddleOCR falso. `test_rag_chunking.py` monta un
  `markdown/` pequeño en `tmp_path` (`chunking_markdown.py`: textos inventados con la forma del real, porque AESA y
  Exteriores no están en git). `test_rag_chunking_tabiji.py` lee los Parquet reales de tabiji (en git) y, para los
  casos raros, Parquet pequeños creados en el test con DuckDB. Los fixtures `markdown` y `chunks_file`, en
  `conftest.py`; `read_chunks`, en `chunking_markdown.py`.
- `conversion/readings/`: lecturas guardadas de PaddleOCR-VL, una por PDF, en la misma ruta que el PDF en
  `corpus/` con `.json` (`salud/<nombre>.json`; formato de `08_leer_documentos.py --guardar`). Van a git: son caras
  de repetir. `conversion/requirements_ocr.txt`: el entorno aparte de PaddleOCR (sección «Leer con PaddleOCR-VL»).
- `corpus/leyes/`
- `corpus/seguridad/`
- `corpus/salud/`
- `corpus/empresa/`
- `corpus/general/`
- `conversion/`
- `markdown/`
- `chunks/chunks.jsonl`: los fragmentos (fuera de git: llevan AESA y Exteriores). Se regenera con el comando.

## Función pública

La búsqueda (`rag.search()`) llega con TRAVEL-019. La conversión es un proceso por lotes, como `database.seed`:
`rag.conversion.convert_corpus(corpus_dir, output_dir, *, readings_dir, ocr_documents) -> ConversionSummary` y el
comando `python -m rag.conversion` (opciones `--corpus`, `--out`, `--readings`; por defecto, las carpetas de `rag/`).
El troceo, igual: `rag.chunking.chunk_corpus(markdown_dir, chunks_file, tabiji_dir=None) -> ChunkingSummary` y el
comando `python -m rag.chunking` (opciones `--markdown`, `--tabiji`, `--out` y `--only markdown|tabiji`, que trocea
solo esa parte, con sus ids desde 0, para revisarla; sin `--only`, las dos: es lo que lee el índice).

## Ejecutar y testear

Desde la raíz `travel-agency/`:

```bash
uv sync
uv run pytest rag/tests
uv run python -m rag.conversion        # corpus/ → markdown/ (unos 6 s, sin PaddleOCR ni red); eventos en logs/conversion/
uv run python -m rag.chunking          # markdown/ y tabiji → chunks/chunks.jsonl (menos de 1 s)
uv run python -m rag.chunking --only tabiji --out /tmp/tabiji.jsonl   # solo tabiji, para revisarlo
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
  (el original no cuadra con `SOURCES.md y sigo con la documentación del cierre`: vuelve a descargarlo o actualiza su fila), `unreadable`, `missing_reading`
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
- **Para la fase 8 (revisión de la muestra, 2026-12-04; hecho en TRAVEL-017)**: al trocear, unir las palabras partidas con guion al final
  de línea de las leyes («pasa-/jeros»; 89 en el 261/2004 y 26 en el 2027/97) y quitar los restos de página de los
  HTML: «Compartir esta página» con sus redes y «Elegir país Abrir Cerrar» (Tu Europa), «Más información» con
  noticias del ministerio (Exteriores), «¿No encuentras lo que buscas? / Contacta» (AESA) y el icono
  `<!-- imagen: Se abre en ventana nueva -->` dentro de los enlaces (Exteriores).
- Si cambia un original, vuelve a lanzar el comando: reescribe todos los `.md`. Si un original sale del corpus, su
  `.md` no se borra solo: bórralo a mano.

## Troceo (TRAVEL-017)

- **Como `10_corpus.py` de clase**: los PDF (leyes y Sanidad), por página (`<!-- página N -->`); el resto, por
  secciones. Más de 320 palabras se parte por líneas, sin partir una línea («(2)» en la sección). El `id` es la
  posición en el corpus, recorriendo `markdown/` en orden de ruta: el mismo Markdown da el mismo archivo.
- **Desvío: títulos hasta `###`** (clase corta solo en `##`). La sección es la ruta desde el `##` («Francia ›
  Seguridad»); el `#` es el título de la página; un `####` no corta; un `###` sin `##` encima sale solo. Lo que va
  antes del primer `##` es la «Cabecera», y solo da fragmento si tiene 25 palabras o más (regla de clase).
- **Ficha** de cada fragmento: la del front matter (`source`, `folder`, `title`, `url`, `license`, `official`,
  `reviewed`) más `section`, `page`, `citation` («reglamento_ce_261_2004.pdf · pág. 5», «exteriores_francia.html ·
  Francia › Seguridad») e `indexed_text` (una línea de contexto con título, versión y sección, y debajo el texto).
  En `empresa/`, también `code`, `version`, `valid_from`, `owner`, `status` y `key` («POL-CAN-2025-02 v2»: la versión
  va en la clave). La regla «sustituye a CÓDIGO» de clase marca la v1 de cancelación como `sustituido`, con
  `superseded_by`, `superseded_evidence` y `superseded_mention`.
- **Limpieza**: las cabeceras y pies de los PDF (`DISCARD`, `pdf_noise`: DOUE, BOE, EUR-Lex consolidado, Sanidad),
  las palabras partidas con guion, los restos de página de cada sitio (`REMNANT_SECTIONS`, `REMNANT_TAIL`, el icono
  de enlace externo) y los caracteres invisibles (U+200B de Exteriores). Una página o sección sin texto no da
  fragmento. Si una página nueva trae otro resto, se añade su título a `REMNANT_SECTIONS`.
- **Límites conocidos** (se miran con el Hit@k): quedan unas 7 secciones de listas de enlaces (menú de AESA,
  «Downloads» y «Related Content» de EASA, listas de Tu Europa) y el título «Se abre en ventana nueva:
  URL» de los enlaces de Exteriores.
- **Errores**: sin `.md` en `markdown/`, para pidiendo `python -m rag.conversion`; un `.md` inválido (sin front
  matter, YAML roto, no UTF-8, sin una clave de la ficha, o un PDF sin `<!-- página 1 -->` al principio) para
  nombrando el archivo. En los dos casos el `chunks.jsonl` anterior no cambia (escritura atómica).

## Fragmentos de tabiji (TRAVEL-018)

- **Un lector propio**, como `leer_llamada` de `10_corpus.py` (`tabiji.py`): lee los Parquet de
  `corpus/general/tabiji/` con DuckDB (`read_parquet`, como `read_csv_auto` de `02_capa_semantica.py`) y sus
  fragmentos van detrás de los del Markdown, como la llamada en `construir()`: los ids del Markdown no cambian.
- **Qué entra**: las estafas de las 19 ciudades de nuestros aeropuertos (`OUR_CITIES`, a mano desde
  `database/data/aeropuertos.csv`; 145 fragmentos, una estafa = un fragmento, entera aunque pase de 320 palabras) y
  las secciones útiles de `safety` de nuestros 8 países (`SAFETY_SECTIONS`: emergencias, sanidad, medicamentos,
  seguridad, costumbres, conectividad, datos prácticos, hospitales y catástrofes; 69 fragmentos, partidas a 320).
  Fuera: embajadas, avisos y pasos de EE. UU. y Reino Unido, frases, `alerts`, `countries` y `destinations`. Países
  Bajos no tiene fila en `safety`: solo da las estafas de Ámsterdam.
- **Texto**: cabecera en español («tabiji · Estafas en París (Francia) · París › The Gold Ring Trick») y cuerpo en
  inglés, sin traducir. El JSON pasa a texto con una línea por dato, sin ids, coordenadas ni URL.
- **Ficha**: `official: false`, `trusted: false`, licencia CC BY 4.0, `country` y `city` en español y la URL de
  tabiji.ai. `trusted` está en todos los fragmentos: `false` también en `empresa/pruebas/` (el documento trampa).
- **`--only markdown|tabiji`** trocea solo esa parte, con sus ids desde 0, para revisarla. El índice se crea con las
  dos (el comando sin `--only`).
- **Errores**: si falta `tabiji_scams.parquet` o `tabiji_safety.parquet`, para nombrándolo y el `chunks.jsonl`
  anterior no cambia.

## Leer con PaddleOCR-VL (TRAVEL-016)

Solo para la guía de Sanidad (capa de texto rota). PaddleOCR va en un **entorno aparte**, `travel-agency/.venv-ocr`
(fuera del uv workspace y de git), como `.venv-ocr` del tema 7 S3. Se crea una vez, desde `travel-agency/`:

```bash
uv venv --python 3.12 .venv-ocr
export UV_HTTP_TIMEOUT=600 UV_HTTP_RETRIES=10       # pypi.nvidia.com corta a veces: relanzar sigue donde se quedó
uv pip install --python .venv-ocr/bin/python --index-url https://download.pytorch.org/whl/cu126 torch==2.8.0 torchvision==0.23.0
uv pip install --python .venv-ocr/bin/python -r rag/conversion/requirements_ocr.txt
```

Leer (la primera vez baja ~2 GB de modelos a `~/.paddlex/official_models/`):

```bash
.venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py --page 34    # una página, sin guardar (medir)
.venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py              # las 49 páginas → readings/…json
uv run python -m rag.conversion                                               # y después, convertir
```

- Comprueba antes la huella del PDF con `SOURCES.md`: si no cuadra, para sin tocar la lectura guardada.
- GTX 1650 (4 GB), medido el 2026-12-03: cabe a 150 ppp (pico 3,5 GB), ~10 s por página, carga 9,4 s; las 49
  páginas en ~8 min. A 300 ppp no cabe; `--device cpu` si no hay GPU (~40 s por página en clase).
- La lectura tenía errores de letras («H5NI» por H5N1, «pneumonia»…, anotados en AC-3 de TRAVEL-016). Están
  **corregidos a mano en el JSON**, con la lista en su cabecera (`correcciones`): si se vuelve a leer con PaddleOCR,
  hay que volver a aplicarla, porque `paddleocr_reading.py` escribe la salida del modelo tal cual. Cada página sigue
  «sin revisar» en el Markdown.
