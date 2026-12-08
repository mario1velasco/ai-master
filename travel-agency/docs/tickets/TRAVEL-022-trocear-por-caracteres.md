# TRAVEL-022 · Trocear por caracteres con etiquetas y elegir reranker y troceo con Hit@k

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones
> (`python -m rag.chunking --chunk-size --chunk-overlap`, `--stages hybrid_hs hybrid_horizon`), y también los valores
> de `rag.search(reranker=…)` (`hs`, `horizon`). Solo los comentarios, la documentación y el texto que lee el modelo van
> en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`, `contracts/`) |
| Estado | **Hecho** (2026-12-08): elegido **1500/200 + Horizon** (48 de 51, ~4,5 s por pregunta). Medidas y decisiones en `rag/src/rag/evaluation/exams/results/resultados_analisis.md`; plan en `TRAVEL-022-plan-de-medidas.md` |
| Creado | 2026-12-07 (borrador); criterios el 2026-12-08 |
| Etiquetas | rag, fase-8, troceo, reranker, hit@k |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** trocear los Markdown por caracteres (2000 con 300 de solape,
como `fragmentar` de rag-tenerife) con el título del documento y el sitio donde empieza delante de cada trozo, que los
rerankers lean esa cabecera, y poder medir rerankers y troceos con el examen de TRAVEL-020 en dos fases (primero el
reranker, después el tamaño), **para** que cada pasaje que lee el agente traiga la respuesta entera y TRAVEL-021 se
monte sobre la búsqueda definitiva.

## Contexto

Hoy el troceo es el de clase (`leer_md` y `leer_pdf` de `10_corpus.py`): un fragmento por sección `##`/`###` en los
Markdown y por página en los PDF, partidos a 320 palabras ([markdown.py](../../rag/src/rag/chunking/markdown.py)). La
línea base de TRAVEL-020 (`rag/src/rag/evaluation/exams/results/resultados_2026-12-08_074800.md`, 51 preguntas) dejó:

- **Empate**: híbrido 44, + mMiniLM 44, + bge 43 (MRR 0,698, 0,704 y 0,703); Hit@20 48 en los tres.
- **Los rerankers fallan sobre todo porque leen solo el texto**, sin la cabecera que sí leen BM25 y el denso: B35 (el
  texto del timo no dice «Barcelona»), F04 y B10 (la tabla de la política antigua no dice «versión anterior»), F05 (el
  código POL-CAM-01 está en la cabecera). Hoy el reranker recibe `text` y la búsqueda indexa `indexed_text`
  ([search.py](../../rag/src/rag/retrieval/search.py)).
- **Artículos que no encuentra nadie** (B15 «artículo 7», B23 excepción del art. 103, F06 denegación de embarque): el
  artículo empieza al final de una página que habla de otro, o se pide por número.
- **bge tarda 23,5 s por pregunta en CPU** (la GPU la ocupa el Qwen): fuera para el agente.

### Por qué 2000/300 y no por secciones

- Los 26 documentos de `empresa/` miden de 700 a 2400 caracteres, pero están en **178 fragmentos de 12 a 80
  palabras**. `cancelacion_reembolsos.md` (2245 caracteres) está en 7: la tabla que responde «¿cuánto me devuelven si
  cancelo 20 días antes?» está en uno y sus excepciones en otros.
- Con 2000/300 (medido con el `RecursiveCharacterTextSplitter` de verdad el 2026-12-07): **20 de 26 documentos
  enteros, 34 trozos en vez de 178**; la FAQ en 4. La política de cancelación queda en 1601 + 693, con la tabla y sus
  excepciones en el primero.
- El vigente añadido (`nuevos[:1]` de `12_buscar.py`) hoy trae la «Cabecera» del documento; con el documento en un
  trozo, trae la política.
- 2000 caracteres ≈ `MAX_PALABRAS = 320` de clase y unos 450–500 tokens; 300 de solape es un 15 % (rag-tenerife: 150 de
  900; lo habitual, 10–20 %).
- Descartado (Mario, 2026-12-07): juntar secciones hasta 2000 caracteres. No está en clase ni en rag-tenerife; solo se
  vuelve a mirar si los fallos medidos son trozos que mezclan dos secciones o dos artículos.

| Tamaño / solape | Docs de `empresa/` enteros | Trozos de `empresa/` | FAQ |
|---|---|---|---|
| Actual (por cabeceras) | 0 de 26 | 178 | 45 |
| 1000 / 150 | 1 de 26 | 67 | 8 |
| 1500 / 200 | 8 de 26 | 48 | 6 |
| **2000 / 300** | **20 de 26** | **34** | **4** |
| 2500 / 375 | 25 de 26 | 29 | 4 |

### La etiqueta: título del documento · sitio donde empieza

Cada trozo lleva delante (en lo que indexan BM25, el denso y, desde este ticket, el reranker) el título del documento
(con «(clave, estado, fecha)» en `empresa/`) y el sitio donde empieza el trozo:

| Documentos | Sitio |
|---|---|
| `empresa/`, Exteriores, Tu Europa, AESA, EASA | El último `##`/`###` antes del principio del trozo (sin sección si empieza antes del primero) |
| RDL 1/2007 | Libro · Título · Capítulo · Artículo, con sus nombres (el Libro, porque «Título I · Capítulo I» se repite en cada libro) |
| Directiva 2015/2302 | Capítulo · Artículo |
| Reglamentos 261/2004 y 2027/97 | Artículo |
| Sanidad | Parte · tema: el título que el OCR repite en cada página («Antes del viaje», 15 veces; «Durante el viaje», 10) es la parte; el último título que no se repite es el tema |
| tabiji | No cambia (no es Markdown): una estafa o apartado por fragmento |

Ejemplo de la Directiva, como se indexa:

```
Directiva (UE) 2015/2302, viajes combinados y servicios de viaje vinculados · Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 12. Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje
1. Los Estados miembros garantizarán que el viajero pueda poner fin al contrato de viaje combinado en cualquier momento antes del inicio del viaje…
```

Ejemplo de Sanidad (un trozo que empieza en la pág. 26, bajo «## Antes del viaje» repetido; el tema es el de la pág. 24):

```
La salud también viaja · Antes del viaje · Prevención del DENGUE, CHIKUNGUNYA y VIRUS ZIKA
El virus Chikungunya se transmite por mosquitos del género Aedes…
```

Lo que hay que cuidar al leer la estructura de las leyes (texto sacado de PDF), visto en la simulación del 2026-12-07:

- El RDL empieza con un **índice** («TÍTULO I. … . . . .»): no es estructura.
- «CAPITULO I» sin tilde en una línea del RDL (Libro segundo, Título II).
- El nombre del artículo va en la misma línea en el RDL («Artículo 160.  Resolución…», a veces sigue abajo: 161, 163) y
  en la línea de abajo en la Directiva.
- Entre «LIBRO CUARTO» y «TÍTULO I» hay un salto de página con el pie del BOE: la ruta se mantiene entre páginas.
- Antes del Capítulo I de la Directiva están los considerandos (1)–(54): «Considerandos».
- En los anexos de la Directiva el capítulo deja de valer («Anexo I · Parte A…»); la tabla del Anexo III tiene líneas
  «Artículo 2, apartado 1» que no son artículos.
- Las disposiciones del final del RDL no son del Libro cuarto: la ruta se vacía.

La cabecera cuesta unos 150–230 caracteres por trozo; bge-m3 admite 8192 tokens.

### Los rerankers que se prueban (Mario, 2026-12-08)

BM25 y denso salen como etapas (siguen disponibles con `--stages`). Se miden:

| Etapa (`--stages`) | Modelo | Por qué |
|---|---|---|
| `hybrid` | — | Sin reranker: la referencia y los 20 candidatos de los demás |
| `hybrid_minilm` | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | El de clase. Corta a 512 tokens: con 2000 caracteres más la cabecera puede no leer el final |
| `hybrid_bge` | `BAAI/bge-reranker-v2-m3` | Para comparar calidad; para el agente, fuera por tiempo |
| `hybrid_hs` | [`hindsight-ai/hs-rerank-1`](https://huggingface.co/hindsight-ai/hs-rerank-1) | mmBERT-small: 114M parámetros, ~15M calculan; en/es y 6 más; 8192 tokens; MIT; ONNX; sentence-transformers |
| `hybrid_horizon` | [`Horizon-Labs/multilingual-reranker-small`](https://huggingface.co/Horizon-Labs/multilingual-reranker-small) | mmBERT-small (~141M): 47 idiomas, 8192 tokens, Apache 2.0, ONNX int8; en formato `transformers` |

Buscados y descartados el 2026-12-08: Ettin (solo inglés), Querit-Reranker (0,4B activos o 4B), Qwen3-Reranker-0.6B,
jina-reranker-v3, mxbai-rerank-v2 y nemotron (de 0,5B en adelante, tipo LLM, lentos en CPU),
gte-multilingual-reranker-base (306M, varios segundos), jina-reranker-v2 (obsoleto, no comercial, flash attention) y
sinequa XS (2023, flojo en español).

### Las dos fases (Mario, 2026-12-08)

1. **Elegir reranker**: troceo 2000/300 con etiquetas, reindexar (13 min) y medir las 5 etapas con la batería y el
   examen final. Antes, una prueba suelta de cada modelo nuevo (en el scratchpad, sin tocar el código): que carga y
   cuánto tarda con 20 trozos en el i7-9750H (AVX2, sin AVX-512).
2. **Elegir troceo**: con el reranker elegido, otros tamaños y solapes (1000/150, 1500/200, 2500/375, 3000/450…), un
   reindexado de 13 min cada uno. Con el mejor troceo se pueden volver a probar otros rerankers.

**Criterio de elección:** gana el reranker que supere al híbrido en Hit@5 y en MRR con **~2 s por búsqueda en CPU como
máximo**. Si quedan a 1 pregunta, el más simple y rápido (el híbrido solo). Desempate: que sus notas separen las
preguntas fuera de tema (el umbral de TRAVEL-021). Las medidas las lanza Mario.

**Referencias leídas:**
- `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/10_corpus.py` (`leer_md`, `leer_pdf`, `partir`,
  `construir`, `texto_indexado`), `11_indice.py` y `12_buscar.py` (el texto indexado es el que leen el denso y BM25;
  `nuevos[:1]` del vigente añadido).
- `Ejercicios/rag-tenerife/rag_tenerife_final.ipynb` (`fragmentar`: `RecursiveCharacterTextSplitter(chunk_size,
  chunk_overlap)` sobre cada página) y `experimentos/chunks.py` (barrido de tamaños y solapes); `experimentos/rerank.py`
  (`rerank`: el reranker lee `page_content`, el mismo texto que se indexa).
- `05_rag_langchain/clases/03-recuper-info-2/Solución ejercicio propuesto.ipynb` (`rerank` con mMiniLM sobre el mismo
  `texto` que BM25 y el denso) y `05_rag_langchain/practica/Recursos /rag_tenerife_final.ipynb` (la carpeta acaba en espacio).
- El código de `rag/` (troceo de TRAVEL-017 y 018, índice y búsqueda de TRAVEL-019, evaluación de TRAVEL-020) y sus
  tests; la línea base de TRAVEL-020.

**Desvíos respecto al patrón de clase:**
- **Las páginas no cortan**: rag-tenerife trocea página a página; aquí el documento entero, y cada trozo guarda su
  rango de páginas para la cita (decidido con Mario el 2026-12-07).
- **La etiqueta del sitio**: en clase, `texto_indexado` lleva título, código, estado, fecha y sección. Aquí la sección
  es el sitio donde empieza el trozo; en las leyes, la ruta Libro · Título · Capítulo · Artículo (propuesta de Mario), y
  en Sanidad, parte · tema.
- **Tamaño y solape como opciones del comando** (`--chunk-size`, `--chunk-overlap`), para el barrido de la fase 2 (en
  rag-tenerife son argumentos de `fragmentar`).
- **Dos rerankers que no son de clase**: hs-rerank-1 y Horizon. **Horizon queda por defecto** (aprobado por Mario el
  2026-12-08, D15): acierta 48 de 51, 2 más que mMiniLM (el de clase) y hs.
- **1500/200 por defecto** (rag-tenerife usa 900/150): elegido midiendo también 2000/300 y el troceo por secciones (D15).
- **El límite de tiempo pasa de ~2 s a ~5 s por búsqueda** (Mario, 2026-12-08, D13): Horizon tarda ~4,5 s en CPU.
- **No es desvío**: que el reranker lea la cabecera. En clase y en rag-tenerife el reranker lee el mismo texto que se
  indexa; el desvío era el de hoy (`text` sin cabecera).

## Alcance

**Dentro**
- El troceo de los Markdown con `RecursiveCharacterTextSplitter` (dependencia nueva `langchain-text-splitters`,
  aprobada por Mario): 2000/300 por defecto, la ficha en cada trozo, la etiqueta del sitio y el rango de páginas.
- Tamaño y solape eligibles al trocear, y guardados con la medida.
- El reranker leyendo la cabecera + el texto; los rerankers `hs` y `horizon`, y sus etapas en la evaluación.
- Fase 1 (elegir reranker) y fase 2 (elegir troceo) con las medidas de Mario.

**Fuera**
- Los Markdown de `rag/markdown/` (la conversión no se toca), los modelos de embeddings y el código del índice (se
  vuelve a ejecutar).
- tabiji: no cambia.
- TRAVEL-021: la tool `search_documents`, el umbral de la nota y las preguntas fuera de tema.
- Juntar secciones (descartado) y acelerar bge con ONNX (fuera para el agente).

## Criterios de aceptación

### Camino feliz

**AC-1 — Un documento corto de `empresa/` queda entero en un trozo**
- **Dado** `atencion_cliente.md`, más corto que el tamaño del trozo (1257 caracteres)
- **Cuando** se trocea con los valores por defecto
- **Entonces** sale un solo trozo con todo su texto, cabecera y `##` incluidos
- **Y** su texto indexado empieza con «título (clave, estado, fecha)», sin sección, porque el trozo empieza antes del
  primer `##`

**AC-2 — Un documento largo se parte en trozos del tamaño por defecto con su solape** (1500/200 desde D15; antes,
2000/300)
- **Dado** `preguntas_frecuentes.md` (7107 caracteres)
- **Cuando** se trocea con los valores por defecto
- **Entonces** salen 6 trozos de 1500 caracteres o menos, cada uno con el final del anterior al principio
- **Y** cada uno lleva en su etiqueta el último `##`/`###` antes de donde empieza

**AC-3 — En los PDF, las páginas no cortan, pero se guardan**
- **Dado** un PDF convertido con las marcas `<!-- página N -->`
- **Cuando** se trocea
- **Entonces** ningún trozo contiene una marca de página (tampoco los comentarios largos de PaddleOCR de Sanidad)
- **Y** cada trozo guarda su primera y su última página, y su cita dice «archivo · sitio · págs. 15–16», o «pág. 15» si
  es una sola

**AC-4 — En las leyes, el sitio es la ruta con sus nombres**
- **Dado** un trozo del RDL que empieza en el artículo 161
- **Cuando** se trocea
- **Entonces** su etiqueta es «Libro cuarto. … · Título II. … · Capítulo IV. … · Artículo 161. …», con los nombres
- **Y** en la Directiva es «Capítulo … · Artículo …», y en los Reglamentos «Artículo 7. Derecho a compensación»

**AC-5 — En Sanidad, el sitio es parte · tema**
- **Dado** un trozo que empieza en la pág. 26, bajo un «## Antes del viaje» repetido
- **Cuando** se trocea
- **Entonces** su etiqueta es «Antes del viaje · Prevención del DENGUE, CHIKUNGUNYA y VIRUS ZIKA»

**AC-6 — El tamaño y el solape se eligen al trocear**
- **Dado** el corpus
- **Cuando** se ejecuta `python -m rag.chunking --chunk-size 1000 --chunk-overlap 150`
- **Entonces** ningún trozo del Markdown pasa de 1000 caracteres
- **Y** sin esas opciones, el troceo es 1500/200 (2000/300 hasta D15)

**AC-7 — Cada medida dice con qué troceo se hizo**
- **Dado** un índice creado a partir de un troceo 1500/200
- **Cuando** se mide con `python -m rag.evaluation`
- **Entonces** el JSON de resultados lleva el tamaño (1500) y el solape (200), además de la huella del índice

**AC-8 — Los rerankers leen la cabecera y el texto**
- **Dado** un candidato cuyo texto no dice «Barcelona» pero su cabecera sí
- **Cuando** se busca con cualquier reranker
- **Entonces** el reranker recibe la cabecera y el texto del candidato: lo mismo que indexan BM25 y el denso

**AC-9 — Dos rerankers nuevos: `hs` y `horizon`**
- **Dado** el índice
- **Cuando** se busca con `rag.search(…, reranker="hs")` o `reranker="horizon"`
- **Entonces** los candidatos salen reordenados por hs-rerank-1 o por Horizon, y el resultado dice qué reranker se usó
- **Y** la evaluación acepta las etapas `hybrid_hs` y `hybrid_horizon` en `--stages`

### Casos límite

**AC-10 — Lo que no es estructura de la ley no entra en la ruta**
- **Dado** el índice del principio del RDL, los considerandos y los anexos de la Directiva, y las disposiciones del
  final del RDL
- **Cuando** se trocean
- **Entonces** el índice no abre ninguna ruta, los considerandos llevan «Considerandos», los anexos «Anexo I · Parte
  A…» (sin capítulo) y las disposiciones ya no llevan la ruta del Libro cuarto

**AC-11 — La limpieza de antes se mantiene, y tabiji no cambia** (regresión)
- **Dado** el corpus
- **Cuando** se trocea
- **Entonces** ningún trozo lleva las cabeceras del DOUE o el BOE, los restos de los HTML ni palabras partidas con guion
  al final de línea
- **Y** los fragmentos de tabiji son los mismos que antes

**AC-12 — La regla «sustituye a» sigue funcionando, y el vigente añadido trae la política** (regresión)
- **Dado** `cancelacion_reembolsos_v1.md`, sustituido por la v2
- **Cuando** una búsqueda devuelve un trozo de la v1
- **Entonces** sus trozos siguen marcados como sustituidos
- **Y** el vigente que se añade es el primer trozo de la v2, con la tabla de penalizaciones, no solo la cabecera

**AC-13 — Una fuente «archivo#página» acierta si la página está dentro del trozo**
- **Dado** un examen con la fuente `rdl_1_2007_consolidado.pdf#88`
- **Cuando** sale un trozo que abarca las págs. 87–88
- **Entonces** cuenta como acierto

### Errores

**AC-14 — Un tamaño o un solape imposibles paran sin escribir**
- **Dado** el corpus
- **Cuando** se ejecuta con un solape mayor o igual que el tamaño (`--chunk-size 1500 --chunk-overlap 2000`) o con un
  tamaño de 0 o menos
- **Entonces** el comando para con un mensaje que dice qué valor está mal
- **Y** `chunks.jsonl` no cambia

### No funcionales

Ninguno nuevo: la medida sigue siendo determinista y sin LLM (AC-12 de TRAVEL-020).

## Definición de hecho

- [x] Cada criterio cubierto por un test automático que pasa (con modelos falsos, como TRAVEL-019 y 020)
- [x] La suite entera del proyecto en verde (`uv run pytest`: 607 tests)
- [x] `uv run ruff check . && uv run ruff format --check . && uv run ty check` en verde
- [x] Prueba suelta de hs-rerank-1 y Horizon (carga y tiempo con 20 trozos en CPU) antes de añadirlos
- [x] **Fase 1**: troceo 2000/300 reindexado y las 5 etapas medidas con la batería y el examen final (lo lanza Mario),
      con su informe `resultados_<fecha>.md`; reranker elegido con Mario con el criterio de arriba. *Informe
      `resultados_2026-12-08_154603.md`; con el límite de ~2 s ninguno ganaba, y se subió a ~5 s (D13)*
- [x] **Fase 2**: los tamaños y solapes acordados con Mario medidos con el reranker elegido, con su informe; troceo
      elegido con Mario. *1500/200 y 2000/300 medidos de nuevo con los cuatro rerankers; elegido 1500/200 + Horizon
      (D15 de `resultados_analisis.md`)*
- [x] El reranker y el troceo elegidos, por defecto en el código; `PROYECTO.md` §4 (tabla de Hit@k y decisión),
      `rag/AGENTS.md`, `rag/src/rag/README.md`, `evaluation/README.md`, fila 8 y estado de `AGENTS.md` y fila de
      `docs/AGENTS.md` actualizados
- [ ] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- La cita lleva el último nivel del sitio, no la ruta entera: `rdl_1_2007_consolidado.pdf · art. 161 · págs. 88–89`.
  La ruta entera va en la etiqueta indexada.
- Sin `--stages` se miden las 5 etapas de este ticket (`hybrid`, `hybrid_minilm`, `hybrid_bge`, `hybrid_hs`,
  `hybrid_horizon`); BM25 y denso siguen con `--stages bm25 dense`. Cambia el «sin `--stages`, las 5» de TRAVEL-020.
  *(Al cerrar, bge también sale de las de por defecto: ~25 s por pregunta. Quedan 4.)*
- Los nombres cortos de los rerankers son `hs` y `horizon` (amplían el tipo `Reranker` de `contracts`).
- Hasta que se elija en la fase 1, el reranker por defecto sigue siendo mMiniLM. *(Resuelto: Horizon, D15.)*
- El examen de TRAVEL-020 no cambia: sus fuentes «archivo#texto» valen para cualquier troceo.
- Los Markdown de `empresa/` se trocean con su cabecera incluida, y la ficha (código, versión, estado, público) sigue
  saliendo de esa cabecera, como ahora.

**Preguntas abiertas**
- Si Horizon (formato `transformers`) no carga con `CrossEncoder`, se pregunta en `tdd` antes de escribir otro cargador.
- Qué tamaños y solapes entran en la fase 2 (cada uno, 13 min de reindexado): se decide con Mario tras la fase 1.
- Si los fallos de la fase 1 son trozos que empiezan en un artículo y siguen en otro (la etiqueta dice el primero), se
  mira entonces; juntar secciones sigue descartado salvo que lo pidan las medidas.
