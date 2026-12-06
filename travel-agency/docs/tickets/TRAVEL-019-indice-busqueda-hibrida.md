# TRAVEL-019 · Crear el índice híbrido y buscar con `rag.search()` y reranker

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones
> (`rag.search(question, mode, reranker, k, audience, add_current)`, `python -m rag.indexing`), y también las tools
> que ve el modelo y sus parámetros. Solo los comentarios, la documentación y el texto que lee el modelo van en
> castellano. El campo nuevo de la ficha (`audience`) también va en inglés, como los de TRAVEL-017 y TRAVEL-018; sus
> valores (`cliente`, `interno`) son los de la cabecera de los documentos.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`, `contracts/`) |
| Estado | Hecho (2026-12-06): los 15 criterios, el índice real y la muestra revisada con Mario |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, búsqueda, faiss, bm25, reranker, contratos |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** indexar los fragmentos de `rag/chunks/chunks.jsonl` y
buscar en ellos con una búsqueda híbrida (significado + palabras) reordenada por un reranker, **para** que el agente
(TRAVEL-021) reciba los 5 pasajes que responden a la pregunta, con su cita y su ficha, y que TRAVEL-020 pueda medir
cada etapa por separado.

## Contexto

TRAVEL-017 y TRAVEL-018 dejaron `python -m rag.chunking`: 968 fragmentos en `rag/chunks/chunks.jsonl` (754 del
Markdown y 214 de tabiji), cada uno con su ficha (`citation`, `trusted`, `status`, `superseded_by`…) y su
`indexed_text`. Falta el paso 2 y 3 del RAG de clase (`11_indice.py`, `12_buscar.py`): pasar cada fragmento a vector,
guardarlo en un índice y buscar. `PROYECTO.md` §4 fija la arquitectura: bge-m3 → FAISS `IndexFlatIP` + BM25 → RRF
(k = 60) → reranker → top-5. Los contratos `RagHit` / `RagResult` están pendientes desde la fase 1
(`contracts/AGENTS.md`); `RagMetrics` ya existe.

Los fragmentos no guardan hoy el público de los documentos de `empresa/`: 24 dicen «Público: cliente» y 2
(`interno/manual_agente.md`, `interno/relacion_proveedores.md`) «Público: interno». `PROYECTO.md` §9 pide que
`search_documents` busque solo en lo de cliente; se decide filtrar aquí, antes de buscar (opción A, decidido con
Mario el 2026-12-04).

### Tiempos (i7-9750H en CPU; medidos con el índice real el 2026-12-05, salvo lo que dice «estimado»)

Por qué el reranker por defecto no es el de `PROYECTO.md` y por qué no se indexa tabiji entero:

| Paso | Hoy (968 fragmentos) | Con tabiji entero (~27.000) | Cómo se sabe |
|---|---|---|---|
| Crear el índice: bge-m3 en CPU, una vez por corpus | **13 min** | **~6 h** | Medido con `python -m rag.indexing`: 793 s pasando los fragmentos a vectores (0,8 s cada uno); la primera vez, más la descarga de bge-m3. Con 27.000, a ese ritmo. Se había estimado ~20 min y ~9 h |
| Primera búsqueda de cada proceso: cargar bge-m3, el reranker y el índice con su BM25 | ~12 s | ~13 s | Medido (~8 s bge-m3 y ~4 s mMiniLM); el BM25 de 27.000, +1 s medido |
| Pregunta → vector, FAISS, BM25, RRF y regla «sustituye a» | **~0,09 s** | ~0,2 s | Medido con `rag.search()` y los modelos ya cargados (83–101 ms); con 27.000, lo que añaden las dos ramas (filas siguientes) |
| · de ello, rama densa (FAISS, top-50) | ~0,4 ms | ~8 ms | Medido con un producto escalar exacto (numpy), la misma cuenta que `IndexFlatIP` |
| · de ello, rama léxica (BM25 de `12_buscar.py`, top-50) | 2 ms | 79 ms | Medido con los fragmentos reales |
| Reranker mMiniLM (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`), 20 candidatos | **1,6 s** | 1,6 s | Medido con `rag.search()` (1,8 s el 2026-12-04, con 20 fragmentos sueltos) |
| Reranker bge-reranker-v2-m3, 20 candidatos | **15,7 s** | 15,7 s | Medido con `rag.search()`, 3 búsquedas en el mismo proceso (15,6 y 15,8 s; se habían estimado ~20–30 s). La primera vez, además, descarga ~2,2 GB y lo carga |
| **Total por pregunta sin reranker / mMiniLM / bge** (modelos cargados) | **~0,1 s / ~1,7 s / ~15,8 s** | **~0,2 s / ~1,8 s / ~15,9 s** | |

- **DuckDB frente a FAISS** (también medido): con DuckDB (`list_cosine_similarity`, tema 7) la rama densa tarda 5 ms
  hoy y 69 ms con 27.000. Las dos sirven; se elige FAISS, como `PROYECTO.md` §4.
- **tabiji no se indexa entero.** Las 5 tablas de todo el mundo (6.498 filas de `destinations`, 1.962 estafas, 250
  países, 208 alertas, 55 fichas de seguridad) darían unos 27.000 fragmentos: era la estimación de la guía de
  índices (11.000–27.000). Crear su índice con bge-m3 en CPU llevaría unas 6 horas (se estimaron 9), frente a 13
  minutos hoy. Solo
  entran las estafas de nuestras 19 ciudades y las secciones útiles de `safety` de nuestros 8 países (TRAVEL-018). La
  búsqueda en sí apenas cambiaría (unos 0,1 s más).
- **El reranker es lo que decide el tiempo**, no el índice: siempre reordena 20 candidatos, sea cual sea el corpus. El
  «1–3 s» de `PROYECTO.md` §5 para bge-reranker-v2-m3 no se cumple con nuestros pasajes (~350 tokens) en CPU.

**Referencias leídas:**
- `travel-agency/AGENTS.md` (fila 8), `PROYECTO.md` §4 («Arquitectura del RAG»: piezas, presupuestos, filtros), §5
  (modelos, hardware, qué corre a la vez), §8 (`RagMetrics`) y §9 (puntos de control «Resultados» y «Salida», mínimo
  privilegio, LLM08), `docs/guia-indices-vectoriales.md` §9–10 (`IndexFlatIP` paso a paso, `IDSelectorBatch`),
  `contracts/AGENTS.md` y `contracts/src/contracts/{sql.py, metrics/rag.py}`, `rag/AGENTS.md`, `rag/README.md`
  (formato de `chunks.jsonl`), `telemetry/src/telemetry/span.py`.
- Tema 7 S2 (`07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/`): `11_indice.py` (`embeber`,
  `cargar_corpus` con `SystemExit`, `crear` con la ficha junto al vector y la tabla `info`, `vista_indice`) y
  `12_buscar.py` (`normalizar`, `tokens`, `STOP`, `Buscador` con BM25 propio `k1=1.5, b=0.75`, `semantica`,
  `palabras`, `hibrida` con RRF `1/(60 + puesto)`, `buscar(…, vigentes=True)` con la regla del documento sustituido,
  `SystemExit` si falta el índice, la vista con el puesto en cada lista). Tema 7 S3: `09_indice_junio.py` (índice
  ampliado conservando ids).
- Tema 5: `05_rag_langchain/clases/03-recuper-info-2/Solución ejercicio propuesto.ipynb` (`reciprocal_rank_fusion`,
  `rerank` con `CrossEncoder("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")`, el `assert` de que el reranker conserva
  los candidatos, `evaluate_ranker`), `04-indexacion-busq-efic` (FAISS); `07-RAG/src/umbra/retrieval/hybrid.py`
  (`search`: pregunta de 1 a 2.000 caracteres, traza con candidatos por rama y latencia) y `domain/models.py`
  (`Evidence`, `SearchResult`). `Ejercicios/rag-tenerife/Velasco_Alonso_Mario_RAG_Tenerife/`:
  `experimentos/rerank.py` (`rerank` con posición inicial y final, `assert` de que no cambia el conjunto),
  `experimentos/chunks.py` (`crear_modelos`: embeddings en CPU y normalizados, «en CPU evita bloqueos con la GPU»;
  `ejecutar_pruebas_chunks`: una búsqueda con el k mayor y recortar, porque la búsqueda exacta da el mismo orden) y
  `utilidades.py` (`construir_contexto`: el contexto que llega al LLM, para `context_chars`).

**Desvíos respecto al patrón de clase:**
- **Embeddings con sentence-transformers en CPU** (`SentenceTransformer("BAAI/bge-m3")`, vectores normalizados, como
  la guía §9 y el tema 5), no con Ollama `/api/embed` (`embeber` de `11_indice.py`): es lo que dice `PROYECTO.md` §5,
  y así no se turna en la GPU con el Qwen. Dependencia nueva (`sentence-transformers`, que trae `torch`).
- **Índice denso con FAISS `IndexFlatIP`** (`PROYECTO.md` §4, tema 5 clase 04, guía §9), no la tabla de DuckDB con
  `list_cosine_similarity` de `11_indice.py`. FAISS solo guarda los vectores: la ficha se guarda aparte, junto al
  índice. Dependencia nueva (`faiss-cpu`).
- **Tokenizador del BM25 con «/»**: el de `12_buscar.py` parte «261/2004» en «261» y «2004»; aquí cuenta como una
  palabra (AC-6), como pide la fila 8 de `AGENTS.md`.
- **Presupuestos de `PROYECTO.md`**: top-50 por rama (en clase, 20) → RRF → top-20 al reranker → top-5.
- **Reranker configurable** con tres opciones: `minilm` (por defecto, el de clase), `bge` (bge-reranker-v2-m3, el de
  `PROYECTO.md`) y `none`. Por los tiempos de arriba; TRAVEL-020 decide con Hit@k cuál queda.
- **Campo `audience` y prefiltro por público** (`IDSelectorBatch` en FAISS y la misma lista en BM25): sin ejemplo de
  clase; lo piden `PROYECTO.md` §4 (filtros) y §9.
- **Contratos `RagHit` / `RagResult`** en `contracts/` (pydantic, como `SqlResult`), en vez de los dict de clase, y
  el span `rag.search` con `RagMetrics`.
- **Sin índice, `ComponentError("index_missing", "rag", …)`** en vez del `SystemExit` de `Buscador.__init__` (AC-12,
  acordado con Mario): el agente buscará dentro de un proceso que no debe cerrarse. El comando `python -m
  rag.retrieval` lo enseña como `python -m text2sql` («[ERROR] código: mensaje», sin traza) y sale con código 1.
- **Pregunta vacía o larga, `ComponentError`** (AC-14, acordado con Mario) en vez del `ValueError` de umbra, y un
  código por caso: `empty_question` (el mismo que el agente) y `question_too_long`. El límite, 2000 caracteres como
  umbra y `MAX_INPUT_CHARS` del agente, en una constante propia de rag (rag no depende del agente).

## Alcance

**Dentro**
- Comando `python -m rag.indexing` que crea el índice en `rag/index/` (fuera de git).
- `rag.search(question, …)` con los modos `dense`, `lexical` e `hybrid`, el reranker configurable, la regla de la
  versión sustituida y el filtro de público.
- Comando `python -m rag.retrieval "pregunta"` para probar una búsqueda.
- Campo `audience` en los fragmentos (cambio pequeño en el troceo de TRAVEL-017/018).
- Contratos `RagHit` / `RagResult` y el span `rag.search`.
- La tabla de tiempos y la nota de tabiji en `PROYECTO.md` §4 y §5 y en la guía de índices §10.

**Organización del código: un archivo por pieza, siempre que se pueda** (como el troceo, repartido en cuatro
archivos en TRAVEL-018), en vez de todo en uno como `11_indice.py` y `12_buscar.py`. Propuesta, a confirmar en `tdd`
al acordar los seams:

| Archivo | Qué lleva | De dónde sale en clase |
|---|---|---|
| `rag/src/rag/embeddings.py` | Cargar bge-m3 y pasar textos a vectores normalizados (lo comparten indexar y buscar) | `embeber` y `prefijos` de `11_indice.py`; `SentenceTransformer` del tema 5 |
| `rag/src/rag/indexing/index.py` | Leer `chunks.jsonl`, crear el índice FAISS y guardarlo con la ficha (borrando el viejo tras calcular los vectores, como `crear`) | `cargar_corpus` y `crear` de `11_indice.py` |
| `rag/src/rag/indexing/__main__.py` | El comando `python -m rag.indexing` y lo que enseña | `main` y `vista_indice` de `11_indice.py` |
| `rag/src/rag/retrieval/store.py` | Cargar el índice y la ficha; parar si falta | `Buscador.__init__` de `12_buscar.py` |
| `rag/src/rag/retrieval/dense.py` | La rama densa (FAISS, con el filtro de público) | `semantica` de `12_buscar.py` |
| `rag/src/rag/retrieval/lexical.py` | El BM25 con su tokenizador («261/2004») y sus palabras vacías | `normalizar`, `tokens`, `STOP` y `palabras` de `12_buscar.py` |
| `rag/src/rag/retrieval/fusion.py` | La fusión RRF (k = 60) | `hibrida` de `12_buscar.py`; `reciprocal_rank_fusion` del tema 5 |
| `rag/src/rag/retrieval/rerank.py` | El reranker configurable (`minilm`, `bge`, `none`) | `rerank` del tema 5 y de `rerank.py` de rag-tenerife |
| `rag/src/rag/retrieval/search.py` | `search()`: junta las piezas, la regla del documento sustituido, el span `rag.search` y sus métricas | `buscar` de `12_buscar.py` |
| `rag/src/rag/retrieval/__main__.py` | El comando `python -m rag.retrieval "pregunta"` | `main` de `12_buscar.py` (`--corto`) |
| `contracts/src/contracts/rag.py` | `RagHit` y `RagResult` | `Evidence` y `SearchResult` de umbra; `SqlResult` de `contracts/sql.py` |

El campo `audience` va en el lector del Markdown que ya existe (`rag/src/rag/chunking/markdown.py`) y en la ficha de
tabiji (`tabiji.py`). Repartir en archivos solo cambia la organización, no el código de clase: no es un desvío.

La carpeta se llama `retrieval/` (como `umbra/retrieval/` del tema 5) y no `search/`: si fuera `rag/search/`, el
nombre `rag.search` sería el paquete y no la función `rag.search(question)` que piden `PROYECTO.md` y TRAVEL-021. La
función se exporta desde `rag/__init__.py`, y el comando de prueba es `python -m rag.retrieval`.

**Fuera**
- La evaluación con Hit@k por etapa y la elección final del reranker y de los presupuestos (TRAVEL-020).
- La tool `search_documents`, las guardas alrededor de las tools, las citas y la abstención en el prompt (TRAVEL-021).
- Indexar tabiji entero (ver la tabla de tiempos).
- Usar la GPU para crear el índice o para el reranker.
- Detectar que `chunks.jsonl` cambió después de indexar (la búsqueda usa la ficha guardada con el índice).

## Criterios de aceptación

### Camino feliz

**AC-1 — Se crea el índice con un vector por fragmento**
- **Dado** `rag/chunks/chunks.jsonl` con los 968 fragmentos
- **Cuando** ejecuto `python -m rag.indexing`
- **Entonces** queda en `rag/index/` un índice con un vector de 1.024 números por fragmento (968) y la ficha de cada
  uno
- **Y** la consola dice cuántos fragmentos ha indexado, las dimensiones y los segundos, como `11_indice.py`

**AC-2 — La búsqueda devuelve los mejores pasajes con su ficha**
- **Dado** el índice creado
- **Cuando** llamo a `rag.search(question)` con una pregunta del corpus
- **Entonces** devuelve hasta 5 pasajes ordenados de más a menos relevante
- **Y** cada pasaje lleva su texto, cita, documento, sección o página, URL, score y ficha (oficial, `trusted`, estado
  y sustitución)

**AC-3 — Tres modos de búsqueda, como `12_buscar.py`**
- **Dado** el índice creado
- **Cuando** busco con `mode="dense"`, `mode="lexical"` o `mode="hybrid"` (por defecto)
- **Entonces** `dense` ordena solo por significado, `lexical` solo por BM25 e `hybrid` por la suma de 1/(60 + puesto)
  de las dos listas top-50

**AC-4 — El reranker es configurable**
- **Dado** el índice creado
- **Cuando** busco con `reranker="minilm"` (por defecto), `reranker="bge"` o `reranker="none"`
- **Entonces** con `minilm` y `bge` los 5 pasajes salen de reordenar los 20 mejores de la fusión, y todos están entre
  esos 20
- **Y** con `none` son los 5 primeros de la fusión, en su orden

**AC-5 — Un comando para probar una búsqueda**
- **Dado** el índice creado
- **Cuando** ejecuto `python -m rag.retrieval "pregunta"` (con `--mode`, `--reranker`, `-k` y `--audience`)
- **Entonces** la consola enseña el ranking con la cita, el score, si es fiable y el puesto en cada lista, como
  `12_buscar.py --corto`

### Casos límite

**AC-6 — Los códigos legales cuentan como una palabra**
- **Dado** el índice creado
- **Cuando** busco «artículo 7 del 261/2004» en modo `lexical`
- **Entonces** el primer pasaje es del Reglamento (CE) 261/2004, porque «261/2004» es una sola palabra y no «261» más
  «2004»

**AC-7 — Si sale una versión sustituida, se añade la vigente**
- **Dado** el índice creado
- **Cuando** una búsqueda devuelve un fragmento de un documento sustituido (POL-CAN-2023-01)
- **Entonces** el resultado lo avisa y añade un fragmento del vigente (POL-CAN-2025-02), marcado como añadido y sin
  score
- **Y** no lo añade si ya estaba entre los pasajes, ni con `add_current=False`

**AC-8 — Cada fragmento guarda su público**
- **Dado** `rag/markdown/` y los Parquet de tabiji
- **Cuando** ejecuto `python -m rag.chunking`
- **Entonces** cada fragmento de `empresa/` lleva en `audience` el público de su cabecera (`cliente` o `interno`) y el
  resto (leyes, salud, seguridad, tabiji) lleva `cliente`
- **Y** todos los demás campos de los 968 fragmentos quedan igual que antes

**AC-9 — El filtro de público se aplica antes de buscar**
- **Dado** el índice creado
- **Cuando** busco con `audience="cliente"` una pregunta sobre un documento interno (p. ej. la relación con
  proveedores)
- **Entonces** ningún pasaje viene de los 2 documentos internos y aun así salen 5
- **Y** sin el filtro, sí pueden salir

**AC-10 — Las fuentes no fiables llegan marcadas**
- **Dado** el índice creado
- **Cuando** una búsqueda devuelve pasajes de tabiji o de `empresa/pruebas/`
- **Entonces** llegan con `trusted: false`, y los demás con `trusted: true`

**AC-11 — Cada búsqueda deja sus métricas**
- **Dado** el índice creado
- **Cuando** hago una búsqueda
- **Entonces** se escribe el span `rag.search` con su `RagMetrics`: `search_ms`, `rerank_ms` (vacío con
  `reranker="none"`), `candidate_count`, `passages_returned`, `scores`, `distinct_docs`, `context_chars` y la huella
  del índice en `versions.index`
- **Y** el resultado lleva esas mismas métricas

### Estados de error

**AC-12 — Sin índice, la búsqueda para y dice cómo crearlo**
- **Dado** que `rag/index/` no tiene índice
- **Cuando** busco
- **Entonces** para con un mensaje que nombra el comando `python -m rag.indexing`, como `12_buscar.py`

**AC-13 — Sin `chunks.jsonl`, la indexación para sin tocar el índice anterior**
- **Dado** un índice anterior y que falta `rag/chunks/chunks.jsonl`
- **Cuando** ejecuto `python -m rag.indexing`
- **Entonces** para con un mensaje que nombra el archivo y el comando que lo crea, como `cargar_corpus` de
  `11_indice.py`
- **Y** el índice anterior no cambia

**AC-14 — Una pregunta vacía o demasiado larga da error sin buscar**
- **Dado** el índice creado
- **Cuando** busco una pregunta vacía, solo de espacios o de más de 2000 caracteres
- **Entonces** da un error que lo dice y no se busca nada, como `search` de `hybrid.py` (umbra), con el mismo límite
  de 2000 caracteres que los guardarraíles del agente (`MAX_INPUT_CHARS`)

### No funcionales

**AC-15 — Si la indexación falla a medias, nunca queda un índice mezclado**
- **Dado** un índice anterior
- **Cuando** la indexación falla al pasar los fragmentos a vectores
- **Entonces** el índice anterior sigue igual y la búsqueda lo usa
- **Y cuando** falla al escribir el índice nuevo (después de borrar el anterior, como `crear` de `11_indice.py`)
- **Entonces** la búsqueda dice que no hay índice y cómo crearlo (AC-12), nunca vectores nuevos con fichas viejas

Acordado con Mario: es un proyecto personal y nadie busca mientras se indexa, así que basta con el orden de clase
(calcular los vectores, borrar el índice viejo y escribir el nuevo, `info.json` el último); sin carpeta `.tmp`.

## Definición de hecho

- [x] Cada criterio cubierto por un test automático que pasa (16 tests, 20 casos; AC-15 con su guarda)
- [x] La suite entera del proyecto en verde (`uv run pytest`: 569)
- [x] `uv run ruff check . && uv run ruff format --check . && uv run ty check` en verde
- [x] Índice real creado y una muestra de búsquedas revisada con Mario (leyes, Sanidad, `empresa/`, tabiji), con el
      tiempo medido con cada reranker: ver «Muestra revisada» más abajo
- [x] Tabla de tiempos y nota de tabiji en `PROYECTO.md` §4 y §5 y en `docs/guia-indices-vectoriales.md` §10, con lo
      medido el 2026-12-05 y 06
- [x] `rag/AGENTS.md`, `rag/README.md` (comandos y campo `audience`), `contracts/AGENTS.md` (`RagHit` / `RagResult`
      tachados), fila 8 y línea de estado de `AGENTS.md` y fila de `docs/AGENTS.md` actualizados
- [x] Commits sin atribución a la IA

## Muestra revisada (2026-12-05 y 06, con Mario, índice real)

| Pregunta | Qué tenía que salir | Resultado |
|---|---|---|
| «¿Qué compensación me corresponde si mi vuelo llega con 4 horas de retraso?» | Reglamento 261/2004, artículo 7 | ✅ con mMiniLM y con bge: `reglamento_ce_261_2004.pdf · pág. 5` 1º, la guía de retrasos y la FAQ |
| «¿Qué vacunas necesito antes de viajar al extranjero?» | Guía de Sanidad | ✅ págs. 12, 8, 5 y 16, y `salud_seguridad_destino.md · Vacunas` |
| «¿Cuánto me devuelven si cancelo el viaje 20 días antes de salir?» | La tabla de `cancelacion_reembolsos.md` (vigente) y su FAQ | ❌ La híbrida los tenía en su top-20 (FAQ 1ª, tabla 9ª), pero mMiniLM los saca del top-5 (sube «Cambio de fecha» y «¿Puedo pagar a plazos?»); bge, algo mejor, tampoco trae la tabla ni la FAQ. Sale la v1 sustituida, con su aviso, y el vigente añadido es su «Cabecera» |
| «¿Qué excepciones comerciales puede hacer un agente?» | `manual_agente.md` (interno) | ✅ 1º sin filtro; con `--audience cliente` desaparece |
| «¿Qué estafas hay con los taxis en Roma?» | Estafas de Roma de tabiji, no fiables | ✅ tres de Roma (la 1ª, el taxi falso de Fiumicino), todas «no fiable» |

El caso de la cancelación pasa a TRAVEL-020 (caso conocido del examen): es lo que tiene que medir el Hit@k por
etapa, si el reranker ayuda o estorba. No se arregla aquí.

## Supuestos y preguntas abiertas

**Supuestos**
- Todo corre en CPU, también al buscar, para no quitarle VRAM al Qwen (`PROYECTO.md` §5). Crear el índice tarda 13
  minutos (medido); si molesta, se verá usar la GPU sin el Qwen cargado.
- El índice va a `rag/index/`, que ya está en `.gitignore`: lleva el texto de AESA y Exteriores.
- La ficha se guarda con el índice: si se vuelve a trocear sin reindexar, la búsqueda sigue con los fragmentos que
  se indexaron.
- La lista de palabras vacías del BM25 es la de `12_buscar.py`, solo en español, aunque tabiji está en inglés.
- El vigente que se añade (AC-7) es el primer fragmento de su documento, como `nuevos[:1]` de `12_buscar.py`.
- Los modelos se descargan de Hugging Face la primera vez (bge-m3 y bge-reranker-v2-m3, ~2,2 GB cada uno; mMiniLM ya
  está en la caché).

**Preguntas abiertas** (resueltas al empezar con `tdd`, 2026-12-04)
- ~~La licencia de mMiniLM~~: su ficha de Hugging Face dice Apache 2.0, igual que bge-reranker-v2-m3. Matiz: está
  entrenado con mMARCO, una traducción de MS MARCO, que tiene sus propias condiciones de uso (investigación); para
  este proyecto de máster no es un problema, pero hay que tenerlo en cuenta si se usara en un producto.
- ~~Cómo se instala `torch`~~: **solo CPU** (decidido con Mario). sentence-transformers usa PyTorch por debajo, así
  que `torch` entra sí o sí; lo que se elige es la versión:

  | | `torch` normal (PyPI) | `torch` solo CPU (elegido) |
  |---|---|---|
  | Qué trae | Código para CPU y para GPU NVIDIA (CUDA, cuDNN) | Solo el de CPU |
  | Tamaño | Varios GB (con las librerías de CUDA) | ~760 MB instalado (~200 MB de descarga) |
  | Usa la GTX 1650 | Sí, y por defecto si la ve | No |
  | Instalación | `uv add` | `uv add` + el índice de PyTorch (`download.pytorch.org/whl/cpu`) en `pyproject.toml` |

  **Por qué CPU:** la GTX 1650 tiene ~2,4 GB libres y el Qwen ocupa ~2,5 GB (`PROYECTO.md` §5). Si bge-m3 o el
  reranker usaran la GPU al buscar, Ollama tendría que sacar al Qwen y volver a cargarlo (varios segundos por
  pregunta), y con el `torch` normal sentence-transformers coge la GPU por defecto sin avisar. En CPU, pasar la
  pregunta a vector y buscar tarda ~0,09 s y el reranker mMiniLM 1,6 s (medido): no compensa. Lo que se pierde es
  crear el índice en la GPU (13 minutos en CPU con los 968 fragmentos, una vez por corpus); si un día molesta, se
  cambia la versión de
  `torch` sin tocar el código.

**Para revisar en el cierre** (apuntado durante el desarrollo)
- **Posible fallo: reranker sin candidatos** (2026-12-05, al escribir `rag/src/rag/README.md`). Con `mode="lexical"` y
  un reranker, si ninguna palabra de la pregunta está en el corpus (o el filtro de público deja la rama vacía), no hay
  candidatos, pero `search()` llama igual a `rerank()` con una lista vacía. En la versión instalada de
  sentence-transformers, `CrossEncoder.predict([])` parece devolver un array vacío, así que no rompería, pero **carga
  el modelo en vano** (segundos, y con `bge` unos 2 GB de RAM). Arreglo probable: si no hay candidatos, no llamar al
  reranker (0 pasajes, `rerank_ms` vacío). Va con su test, como un ciclo más, antes del `simplify` del cierre.
  **Revisado en el cierre (2026-12-06), no se arregla** (acordado con Mario): no le pasa al agente, que busca en
  `hybrid`, donde FAISS siempre da candidatos (y el público «cliente» tiene 956 fragmentos); solo con `--mode
  lexical`, en el comando de prueba (unos segundos de más) o en la evaluación de TRAVEL-020, donde el reranker ya
  estará cargado por las otras preguntas.
