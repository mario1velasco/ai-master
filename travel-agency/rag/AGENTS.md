# AGENTS.md — `rag/`

> Estado: **fase 4 hecha** (TRAVEL-015 y TRAVEL-016, 2026-12-03). `python -m rag.conversion` convierte los 43
> documentos del corpus a `markdown/` con metadata; la guía de Sanidad, desde su lectura guardada de PaddleOCR-VL
> (con errores de letras corregidos en TRAVEL-016, cada página «sin revisar»). Muestra revisada con Mario el
> 2026-12-04. **Fase 8 en curso**: TRAVEL-017 y TRAVEL-018 hechos (2026-12-04), `python -m rag.chunking` trocea
> `markdown/` y tabiji en `chunks/chunks.jsonl` (730 + 214 fragmentos desde TRAVEL-022). TRAVEL-019 hecho (2026-12-06):
> `python -m rag.indexing` crea el índice en `index/` (bge-m3 en CPU + FAISS, 13 min) y `rag.search()` busca con BM25,
> FAISS, RRF y reranker (Horizon por defecto desde TRAVEL-022; mMiniLM, hs, bge o ninguno), con filtro de público. TRAVEL-020 hecho (2026-12-08):
> `python -m rag.evaluation` mide Hit@5, MRR y Hit@20 por etapa con la batería (37) y el examen final (14); línea base:
> híbrido 44 de 51, + mMiniLM 44, + bge 43 (informes en `src/rag/evaluation/exams/results/`). TRAVEL-022 hecho
> (2026-12-08): troceo por caracteres con título y sitio en la cabecera, que leen también los rerankers; elegido
> **1500/200 + Horizon**, 48 de 51 a ~4,5 s por pregunta (`resultados_analisis.md`, D15). Sigue TRAVEL-021 (la tool
> `search_documents`).

## Propósito

Corpus documental (`corpus/`), conversión a Markdown con metadata (`corpus/` → `markdown/`, código en
`src/rag/conversion/`), troceo en fragmentos con su ficha (`markdown/` → `chunks/chunks.jsonl`, código en
`src/rag/chunking/`), índice (`chunks/chunks.jsonl` → `index/`, código en `src/rag/indexing/`) y búsqueda híbrida
BM25 + FAISS + RRF + reranker (`rag.search()`, código en `src/rag/retrieval/`).

Depende de: `contracts`, `telemetry`, `duckdb` (los Parquet de tabiji), `faiss-cpu`, `sentence-transformers` y `torch`
**solo CPU** (el índice `pytorch-cpu` del `pyproject.toml` raíz: el RAG no usa la GPU, que es del Qwen; `PROYECTO.md`
§5). Detalle de diseño en [`../PROYECTO.md`](../PROYECTO.md); el flujo entero, en
[`src/rag/README.md`](src/rag/README.md).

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
- `src/rag/chunking/` (TRAVEL-017, TRAVEL-018 y TRAVEL-022), copia de `10_corpus.py` del tema 7 S2 repartida por
  trabajos: `chunk.py` (`chunk_corpus()`, `ChunkingSummary` y `build()`: junta los dos lectores, la cita, la regla
  «sustituye a», los ids y el texto indexado, como `construir`); el lector del Markdown en cuatro archivos:
  `markdown_card.py` (la ficha: el front matter y la cabecera de `empresa/`, como `leer_md` y `estado_normalizado`),
  `markdown_cleaning.py` (el texto limpio: `leer_pdf`, `unir_lineas`, `ruido_pdf` y los restos de los HTML),
  `markdown_laws.py` (TRAVEL-022: el sitio Libro · Título · Capítulo · Artículo de las leyes; lo único hecho a medida
  de unos documentos, aparte para poder quitarlo) y `markdown.py` (TRAVEL-022: el troceo 1500/200 con
  `RecursiveCharacterTextSplitter`, como `fragmentar` de rag-tenerife, y el sitio de cada trozo por títulos);
  `tabiji.py` (el lector de los Parquet de tabiji, como `leer_llamada`), `common.py` (lo que usan los lectores:
  `split_long`, que es `partir`, los campos de `empresa/`, el troceo 1500/200 y `Places`) y `__main__.py` (el
  comando). `tabiji.py` y los `markdown*.py` no se importan entre sí: los dos lectores solo comparten `common.py`.
- `src/rag/embeddings.py` (TRAVEL-019): bge-m3 con sentence-transformers en CPU (`load_model`, `embed`, vectores
  normalizados). Lo usan la indexación y la búsqueda.
- `src/rag/indexing/` (TRAVEL-019), como `11_indice.py`: `index.py` (`build_index()`: los vectores a FAISS
  `IndexFlatIP`, la copia de la ficha y `info.json` con la huella) y `__main__.py` (el comando).
- `src/rag/retrieval/` (TRAVEL-019), como `12_buscar.py`, un archivo por pieza: `store.py` (el índice en memoria, una
  vez por proceso, y `index_missing` si falta), `dense.py` (FAISS con el filtro de público), `lexical.py` (BM25 con
  «261/2004» como una palabra), `fusion.py` (RRF, k = 60), `rerank.py` (los cross-encoders), `search.py` (`search()`,
  las reglas, el span y las métricas) y `__main__.py` (el comando de prueba). Explicado paso a paso, con todas las
  combinaciones, en [`src/rag/README.md`](src/rag/README.md).
- `src/rag/evaluation/` (TRAVEL-020), como la parte de recuperación de `14_evaluar_rag.py`: `evaluate.py` (`matches`
  y `rank_of`: en qué puesto sale la fuente esperada, como `coincide` y `posicion`), `measure.py` (las 7 etapas, 4 por
  defecto desde TRAVEL-022: el híbrido, + mMiniLM, + hs y + Horizon;
  `run_stages`, las métricas, la tabla, «Fallan en varias etapas» y el desglose por categoría), `exam.py`
  (`load_exam`, que comprueba ids y fuentes contra el índice, y `view`), `__main__.py` (el comando y el JSON) y
  `exams/` (la batería, el examen final y `results/`). Qué significa cada cifra y todos los comandos, en
  [`src/rag/evaluation/README.md`](src/rag/evaluation/README.md).
- `tests/`: tests con pytest. `test_rag_conversion.py` monta un corpus pequeño en `tmp_path` (`conversion_corpus.py`:
  PDF creados con PyMuPDF, HTML y `SOURCES.md` con sus huellas, y una lectura guardada).
  `test_rag_paddleocr_reading.py` prueba el script con un PaddleOCR falso. `test_rag_chunking.py` monta un
  `markdown/` pequeño en `tmp_path` (`chunking_markdown.py`: textos inventados con la forma del real, porque AESA y
  Exteriores no están en git). `test_rag_chunking_tabiji.py` lee los Parquet reales de tabiji (en git) y, para los
  casos raros, Parquet pequeños creados en el test con DuckDB. `test_rag_indexing.py` y `test_rag_retrieval.py`
  crean un índice de 9 fragmentos (`retrieval_fixtures.py`) con **modelos falsos**: `fake_encoder` (un vector por
  palabras) y `fake_reranker` (cuenta palabras en común); ningún test carga bge-m3 ni un reranker de verdad.
  `test_rag_evaluation.py` mide un examen de 3 preguntas sobre ese índice, con los resultados en `tmp_path`. Los
  fixtures `markdown`, `chunks_file`, `fake_encoder` y `fake_reranker`, en `conftest.py`; `read_chunks`, en
  `chunking_markdown.py`.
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
- `index/`: el índice (`index.faiss`, `chunks.jsonl` e `info.json`; fuera de git por lo mismo). Se regenera con
  `python -m rag.indexing`.

## Función pública

La búsqueda (TRAVEL-019): `rag.search(question, *, mode="hybrid", reranker="horizon", k=5, add_current=True,
audience=None, index_dir=INDEX_DIR) -> RagResult` (en `contracts/rag.py`: los pasajes `RagHit` con su ficha, sus
puestos y `trusted`, los avisos, las métricas `RagMetrics` y el `trace_id` del span `rag.search`). `mode`: `dense`,
`lexical` o `hybrid`; `reranker`: `horizon` (Horizon, por defecto), `minilm`, `bge`, `hs` (hs-rerank-1) o `none` (TRAVEL-022); el
reranker lee la cabecera y el texto; `audience="cliente"` busca solo en lo que puede ver el
cliente. Errores (`ComponentError` de `contracts`, pieza `rag`): `index_missing`, `empty_question` y
`question_too_long` (más de 2000 caracteres, como los guardarraíles del agente). El índice se crea con
`rag.indexing.build_index(chunks_file, index_dir)` y el comando `python -m rag.indexing` (`--chunks`, `--out`).

La conversión es un proceso por lotes, como `database.seed`:
`rag.conversion.convert_corpus(corpus_dir, output_dir, *, readings_dir, ocr_documents) -> ConversionSummary` y el
comando `python -m rag.conversion` (opciones `--corpus`, `--out`, `--readings`; por defecto, las carpetas de `rag/`).
El troceo, igual: `rag.chunking.chunk_corpus(markdown_dir, chunks_file, tabiji_dir=None, chunk_size=2000,
chunk_overlap=300) -> ChunkingSummary` y el comando `python -m rag.chunking` (opciones `--markdown`, `--tabiji`,
`--out`, `--chunk-size`, `--chunk-overlap` y `--only markdown|tabiji`, que trocea solo esa parte, con sus ids desde 0,
para revisarla; sin `--only`, las dos: es lo que lee el índice).

## Ejecutar y testear

Desde la raíz `travel-agency/`:

```bash
uv sync
uv run pytest rag/tests
uv run python -m rag.conversion        # corpus/ → markdown/ (unos 6 s, sin PaddleOCR ni red); eventos en logs/conversion/
uv run python -m rag.chunking          # markdown/ y tabiji → chunks/chunks.jsonl, troceo 1500/200 (unos segundos)
uv run python -m rag.chunking --chunk-size 2000 --chunk-overlap 300 --out /tmp/c.jsonl   # otro troceo, para comparar
uv run python -m rag.chunking --only tabiji --out /tmp/tabiji.jsonl   # solo tabiji, para revisarlo
uv run python -m rag.indexing          # chunks/chunks.jsonl → index/ (14 min en CPU; la 1.ª vez baja bge-m3, ~2,2 GB)
uv run python -m rag.retrieval "¿Qué compensación tengo si el vuelo llega 4 horas tarde?"   # probar una búsqueda
uv run python -m rag.retrieval "artículo 7 del 261/2004" --mode lexical --reranker none     # sin cargar modelos
uv run python -m rag.evaluation --view                     # ver el examen (necesita el índice; no carga modelos)
uv run python -m rag.evaluation                            # la batería: el híbrido, + mMiniLM, + hs y + Horizon (~6 min)
uv run python -m rag.evaluation --stages hybrid hybrid_bge --questions R05   # solo esas etapas y preguntas
```

Más comandos de prueba y cómo leer su salida, en [`src/rag/README.md`](src/rag/README.md) §11. Sin variables de
entorno: los modelos son constantes (`MODEL` en `embeddings.py`, `MODELS` en `retrieval/rerank.py`) y el reranker se
elige en cada búsqueda. `rag/.env.example` (de la fase 0) no lo lee ningún código.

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
- **Para la fase 8 (revisión de la muestra, 2026-12-04; hecho en TRAVEL-017)**: al trocear, unir las palabras partidas con guion al final
  de línea de las leyes («pasa-/jeros»; 89 en el 261/2004 y 26 en el 2027/97) y quitar los restos de página de los
  HTML: «Compartir esta página» con sus redes y «Elegir país Abrir Cerrar» (Tu Europa), «Más información» con
  noticias del ministerio (Exteriores), «¿No encuentras lo que buscas? / Contacta» (AESA) y el icono
  `<!-- imagen: Se abre en ventana nueva -->` dentro de los enlaces (Exteriores).
- Si cambia un original, vuelve a lanzar el comando: reescribe todos los `.md`. Si un original sale del corpus, su
  `.md` no se borra solo: bórralo a mano.

## Troceo (TRAVEL-017 y TRAVEL-022)

- **Por caracteres, como `fragmentar` de rag-tenerife** (TRAVEL-022): `RecursiveCharacterTextSplitter` sobre el texto
  limpio de cada Markdown, 1500 caracteres con 200 de solape por defecto (`--chunk-size`, `--chunk-overlap`), elegidos
  midiendo también 2000/300 y el troceo por secciones (D15 de `resultados_analisis.md`). Un documento corto queda
  entero. **Desvío: las páginas no cortan** (rag-tenerife trocea
  página a página): las marcas `<!-- página N -->` se quitan y cada trozo guarda `page` y `last_page`. El `id` es la
  posición en el corpus, recorriendo `markdown/` en orden de ruta: el mismo Markdown da el mismo archivo.
- **El sitio donde empieza cada trozo** (`section`, en la cabecera indexada; desvío): en los Markdown con títulos, la
  ruta desde el `##` («Francia › Seguridad»; el `#` la cierra, un `####` no cuenta, un `###` sin `##` sale solo); en
  las leyes (`leyes/`), Libro · Título · Capítulo · Artículo con sus nombres (el índice del RDL no cuenta, los
  considerandos son «Considerandos», un anexo es «Anexo I · Parte A» y una disposición cierra la ruta; los artículos
  del 2027/97 no tienen nombre: `UNNAMED_ARTICLES`); en Sanidad, parte · tema (el título que el OCR repite en cada
  página es la parte). Un trozo que empieza antes del primer título no lleva sitio.
- **Ficha** de cada fragmento: la del front matter (`source`, `folder`, `title`, `url`, `license`, `official`,
  `reviewed`) más `section`, `page`, `last_page`, `chunk_size`, `chunk_overlap`, `citation` («rdl_1_2007_consolidado.pdf
  · art. 161 · págs. 87–88», «exteriores_francia.html · Francia › Seguridad») e `indexed_text` (una línea de contexto
  con título, versión y sitio, y debajo el texto). BM25, el denso y el reranker leen `indexed_text`.
  En `empresa/`, también `code`, `version`, `valid_from`, `owner`, `status` y `key` («POL-CAN-2025-02 v2»: la versión
  va en la clave). La regla «sustituye a CÓDIGO» de clase marca la v1 de cancelación como `sustituido`, con
  `superseded_by`, `superseded_evidence` y `superseded_mention`.
- **Limpieza**: las cabeceras y pies de los PDF (`DISCARD`, `pdf_noise`: DOUE, BOE, EUR-Lex consolidado, Sanidad),
  las palabras partidas con guion, los restos de página de cada sitio (`REMNANT_SECTIONS`, `REMNANT_TAIL`, el icono
  de enlace externo) y los caracteres invisibles (U+200B de Exteriores). Una página sin texto no aporta páginas al
  trozo. Si una página nueva trae otro resto, se añade su título a `REMNANT_SECTIONS`.
- **Límites conocidos** (se miran con el Hit@k): quedan unas 7 secciones de listas de enlaces (menú de AESA,
  «Downloads» y «Related Content» de EASA, listas de Tu Europa) y el título «Se abre en ventana nueva:
  URL» de los enlaces de Exteriores.
- **Errores**: sin `.md` en `markdown/`, para pidiendo `python -m rag.conversion`; un `.md` inválido (sin front
  matter, YAML roto, no UTF-8, sin una clave de la ficha, o un PDF sin `<!-- página 1 -->` al principio) para
  nombrando el archivo; un tamaño o un solape imposibles (solape ≥ tamaño, tamaño ≤ 0) paran antes de leer. En todos
  los casos el `chunks.jsonl` anterior no cambia (escritura atómica).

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

## Índice y búsqueda (TRAVEL-019)

- **Como `11_indice.py` y `12_buscar.py`**, con los presupuestos de `PROYECTO.md` §4: top-50 por rama → RRF (k = 60)
  → top-20 al reranker → 5 pasajes. Desvíos (en el ticket): bge-m3 con sentence-transformers en CPU (no Ollama),
  FAISS `IndexFlatIP` (no DuckDB), «/» en el tokenizador del BM25, el reranker configurable, el filtro de público,
  `RagHit` / `RagResult` y los `ComponentError`.
- **Posiciones**: la posición i de FAISS, de la ficha y del BM25 es el mismo fragmento. Por eso la ficha se guarda
  **con** el índice (`index/chunks.jsonl`): si se vuelve a trocear sin reindexar, la búsqueda sigue con los
  fragmentos que se indexaron. Para que entren los nuevos, `python -m rag.indexing`.
- **Público**: el campo `audience` sale de «Público:» de la cabecera de `empresa/` (sin él, `null`: no lo ve el
  cliente); el resto es `cliente`. Con `audience`, las dos ramas buscan solo en esos fragmentos (`IDSelectorBatch` en
  FAISS, la misma lista en BM25), y el vigente que se añade también sale de ellos.
- **Documento sustituido** (regla de `12_buscar.py`): si sale uno, siempre hay aviso en `warnings` y, con
  `add_current`, se añade al final el primer fragmento del vigente (`added: true`, sin score). Las métricas cuentan
  solo los pasajes encontrados; el añadido entra en el contexto.
- **Índice a medias**: la indexación borra el índice viejo después de calcular los vectores, como `crear` de clase, e
  `info.json` va el último. Si falla calculando, el viejo sigue; si falla escribiendo, la búsqueda da `index_missing`.
  Nunca quedan vectores nuevos con fichas viejas. No se reindexa con búsquedas en marcha (proyecto personal).
- **Tiempos**: índice 14 min; primera búsqueda de cada proceso ~12 s (cargar los modelos, medido el 2026-12-05);
  después ~4,5 s por pregunta con Horizon, el de por defecto (1,8 s con mMiniLM o hs, ~0,1 s sin reranker; medidos el
  2026-12-08 con 1500/200). Tabla en `PROYECTO.md` §4.
  tabiji entero no se indexa: ~27.000 fragmentos, ~6 h de índice.
- **Reranker sin candidatos** (solo con `--mode lexical` y ninguna palabra en común): carga el modelo para nada; no se
  arregla porque al agente, que busca en `hybrid`, no le pasa (FAISS siempre da candidatos).

## Evaluación de la búsqueda (TRAVEL-020)

- **Como `evaluar_recuperacion` de `14_evaluar_rag.py`**: cada pregunta lleva su fuente esperada («archivo» o
  «archivo#página»), se mira en qué puesto sale y se cuentan aciertos en los 5 primeros y MRR (1/puesto, 0 si no
  sale). Sin LLM: la búsqueda da siempre lo mismo, así que no se repite ninguna pregunta (no hay pass^k).
- **Las 7 etapas** (`STAGES` de `measure.py`): BM25, denso, híbrido, e híbrido + mMiniLM, + bge, + hs y + Horizon
  (TRAVEL-022). Sin `--stages` se miden 4: el híbrido, + mMiniLM, + hs y + Horizon. Las tres sin
  reranker piden 20 pasajes (de ahí Hit@20); las de reranker, 5, y su Hit@20 es el del híbrido (reordenan sus mismos
  20 candidatos). Con `--stages` solo se miden algunas; sin el híbrido, ese Hit@20 queda en «—».
- **Se busca como el agente**: `audience="cliente"` y sin añadir vigentes (`vigentes=False` de clase). La v1
  sustituida no cuenta como acierto de la vigente: son archivos distintos.
- **La fuente se compara por el nombre del archivo** (`Path(source).name`): en clase la ficha solo guardaba el nombre.
  En el índice no hay dos documentos con el mismo nombre; si llegara a haberlos, habría que comparar la ruta.
- **Desvíos** (en el ticket): Hit@20, cada pregunta con lo que salió en cada etapa (`by_stage`: puesto, acierto y los
  5 pasajes con su cita, si es esperado, su nota y 200 caracteres de texto), «Fallan en varias etapas»
  con su nota, desglose por categoría (`print_breakdown` del paquete `evaluation/`, por eso `rag` depende de
  `travel-evaluation`), una línea por pregunta mientras mide (pregunta a pregunta, no etapa a etapa) y los modelos
  cargados antes de cronometrar.
- **El examen se comprueba antes de buscar**: un id repetido o una fuente que no está en el índice paran con
  `[ERROR] examen …`. Por eso `--view` también necesita el índice (lee sus fichas, no carga modelos).
- **Línea base y examen** (2026-12-08): la batería (37) y el examen final (14) usan «archivo#texto» en todas las
  fuentes, para medir cualquier troceo con el mismo examen. Los resultados y su informe van en `exams/results/`
  (`resultados_<fecha>.md`, uno por medida, con lo que respondió cada etapa).
- **Pendiente**: `--questions` con ids que no existen deja 0 preguntas y la medida divide entre cero (text2sql tiene
  el mismo hueco). Guardar el JSON con fecha (`results_path`) está igual que en el agente: si se repite una tercera
  vez, al paquete común `evaluation/`.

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
