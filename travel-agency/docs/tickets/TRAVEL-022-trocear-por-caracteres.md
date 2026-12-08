# TRAVEL-022 · Trocear por caracteres (2000/300) y elegir troceo y reranker con Hit@k

> **Borrador** (2026-12-07): recoge el porqué y lo decidido con Mario. Los criterios de aceptación salen con
> `plan-ticket` cuando TRAVEL-020 tenga su línea base. Se hace **antes de TRAVEL-021**.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`) |
| Estado | Borrador, pendiente de `plan-ticket` |
| Creado | 2026-12-07 |
| Etiquetas | rag, fase-8, troceo, reranker, hit@k |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** trocear los Markdown por caracteres (2000 con 300 de solape,
como `fragmentar` de rag-tenerife) en vez de una sección por fragmento, con el título del documento y el sitio donde
empieza cada trozo delante de su texto, medirlo con el examen de TRAVEL-020 y elegir con esas cifras el troceo y el
reranker, **para** que cada pasaje que lee el agente traiga la respuesta entera y que TRAVEL-021 se monte sobre la
búsqueda definitiva.

## Por qué lo hacemos

### 1. Los documentos de `empresa/` son muy pequeños y el troceo por cabeceras los parte en trozos sin contexto

Hoy el troceo es el de clase (`leer_md` de `10_corpus.py`): un fragmento por cada sección `## `, aunque el documento sea
pequeño. Medido sobre el índice de TRAVEL-019:

- Los 26 documentos de `empresa/` miden entre 106 y 356 palabras (unos 700 a 2400 caracteres); solo la FAQ es mayor
  (848 palabras, 4781 caracteres).
- Aun así están partidos en **178 fragmentos de 12 a 80 palabras**. «Idiomas» de `atencion_cliente.md` es una línea.
- `cancelacion_reembolsos.md` (2245 caracteres con su cabecera) está en 7 fragmentos. La respuesta a «¿cuánto me devuelven si cancelo 20
  días antes?» está solo en uno (la tabla de «Cancelación de un paquete»), y las excepciones que la completan (nivel
  oro, cancelaciones sin penalización) están en otros. El LLM lee 5 pasajes: si no sale la tabla, no puede responder,
  aunque salgan otras 4 secciones de la misma política.

### 2. El caso que falla en TRAVEL-019 es justo este

En la muestra del cierre de TRAVEL-019, la híbrida tenía la tabla en su top-20, pero **los dos rerankers la echaron del
top-5**: mMiniLM subió «Cambio de fecha» y «¿Puedo pagar a plazos?»; bge subió «Plazo y forma del reembolso». Con
trozos de una o dos frases, el reranker compara la pregunta con textos que no dicen casi nada; con la política entera
en un trozo, la tabla va siempre con su contexto.

### 3. El vigente añadido solo trae la «Cabecera»

La regla de `12_buscar.py` añade el primer fragmento del documento vigente cuando sale uno sustituido (`nuevos[:1]`).
Con el troceo por cabeceras, ese fragmento es la «Cabecera» (código, versión, «sustituye a»): avisa de la versión pero
no trae la respuesta. Con el documento en un trozo, el vigente añadido trae la política entera. Era un problema apuntado
para TRAVEL-021 que así desaparece.

### 4. Hay que hacerlo antes de TRAVEL-021

TRAVEL-021 monta la tool `search_documents`, el prompt con citas, la abstención y su examen con juez **sobre la búsqueda
tal como esté**. Si el troceo cambia después, cambian las citas («archivo · sección»), cambia lo que trae el vigente
añadido y habría que repetir las medidas del agente. Y el reranker que funciona mejor depende del tamaño de los trozos:
mMiniLM y bge pueden ordenar distinto trozos de 2000 caracteres que secciones de 50 palabras. Por eso **la decisión del
reranker sale de TRAVEL-020 y se toma aquí**, con el troceo.

### 5. Se mide, no se supone

Es el método del ejercicio 3 del tema 7 (cambiar **una** decisión y medir) y del barrido de
`Ejercicios/rag-tenerife/experimentos/chunks.py` (tamaños de 300 a 2500, solapes de 0, 150 y 300). TRAVEL-020 deja la
línea base con el troceo actual; este ticket mide el nuevo con **el mismo examen**. El examen vale para los dos porque
sus fuentes son «archivo#texto», una frase del texto, que no depende del troceo.

## Qué cambia y qué no

```
corpus/  →  python -m rag.conversion  →  markdown/            ← NO se toca (TRAVEL-015 y 016)
markdown/ + tabiji  →  python -m rag.chunking  →  chunks/chunks.jsonl   ← ESTO cambia: cómo se trocea
chunks.jsonl  →  python -m rag.indexing  →  index/            ← el código no cambia; se vuelve a ejecutar (13 min)
```

Los Markdown de `rag/markdown/` siguen igual. Solo cambia el troceo; el índice se rehace con los fragmentos nuevos.

## Lo decidido con Mario (2026-12-07)

### El troceo: 2000/300 en todo

Una sola regla para todos los Markdown, la de clase:

1. **`RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=300)` sobre el texto de cada Markdown** (sin el
   front matter), como `fragmentar` de rag-tenerife y el paso 3 (fragmentar) de `05_rag_langchain`. No se corta por
   títulos `##` ni por páginas: un documento de menos de 2000 caracteres queda entero en un trozo.
2. **Las páginas no cortan, pero se guardan.** Las marcas `<!-- página N -->` se quitan del texto (en Sanidad son
   comentarios largos de PaddleOCR que ensuciarían el vector y el BM25), y cada trozo guarda **las páginas que abarca**
   («págs. 15–16») para la cita.
3. **Cada trozo lleva delante el título del documento y el sitio donde empieza**, como «título · sitio» (la cabecera
   de contexto de clase, `indexed_text`; la versión sin LLM de la Contextual Retrieval de Anthropic). Es lo que leen
   BM25 y el modelo denso, así que un trozo cortado a mitad de artículo o de sección se encuentra igual:
   - **el título del documento** (el `title` del front matter) va siempre, en todos los trozos;
   - **el sitio** es donde empieza el trozo: en los documentos con títulos, el último `##`/`###` antes de su
     principio; en las leyes, la ruta de **Libro · Título · Capítulo · Artículo** con sus nombres (los niveles que
     tenga cada ley, ver abajo).
4. **La ficha se copia en cada trozo** (front matter y cabecera de `empresa/`: título, código, versión, estado,
   público), como ahora. La cita dice el sitio y las páginas: `rdl_1_2007_consolidado.pdf · art. 161 · págs. 88–89`.

Si un trozo empieza al final de un artículo y sigue con el siguiente, su etiqueta dice el primero (donde empieza). Es
lo que se acepta al cortar por caracteres; si al medir los fallos son de este tipo, se verá.

### La etiqueta en las leyes (propuesta de Mario)

Las leyes no tienen títulos `##`, pero sí su propia estructura en líneas de texto:

| Ley | Niveles | Ejemplo de etiqueta |
|---|---|---|
| RDL 1/2007 | Libro · Título · Capítulo · Artículo | Libro cuarto. Viajes combinados y servicios de viaje vinculados · Título II. Viajes combinados · Capítulo IV. Ejecución del viaje combinado · Artículo 161. Responsabilidad por la ejecución del viaje combinado y derecho de resarcimiento. |
| Directiva 2015/2302 | Capítulo · Artículo | Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 12. Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje |
| Reglamentos 261/2004 y 2027/97 | Artículo | Artículo 7. Derecho a compensación |

El RDL lleva también el Libro porque «Título I · Capítulo I» se repite en cada libro. Van los **nombres**, no solo los
números: «Capítulo III» no ayuda a buscar; «Terminación del contrato de viaje combinado», sí.

Un trozo de la Directiva se indexaría así:

```
Directiva (UE) 2015/2302, viajes combinados y servicios de viaje vinculados · Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 12. Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje
1. Los Estados miembros garantizarán que el viajero pueda poner fin al contrato de viaje combinado en cualquier momento antes del inicio del viaje…
```

Simulación de la Directiva (Claude, 2026-12-07, aproximada, sin LangChain; págs. 12–16, trozo · páginas · tamaño ·
etiqueta):

```
39. págs. 12–13  1925 car. · Capítulo II. Obligaciones de información y contenido del contrato de viaje combinado · Artículo 5. Información precontractual
41. pág. 13      1172 car. · Capítulo II. Obligaciones de información y contenido del contrato de viaje combinado · Artículo 7. Contenido del contrato de viaje combinado y documentos que se han de entregar antes del inicio del viaje combinado
46. pág. 15      1127 car. · Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 10. Modificación del precio
47. págs. 15–16  1930 car. · Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 10. Modificación del precio
49. pág. 16      1051 car. · Capítulo III. Modificaciones del contrato de viaje combinado antes del inicio del viaje · Artículo 12. Terminación del contrato de viaje combinado y derecho de desistimiento antes del inicio del viaje
```

Lo que hay que cuidar al leer la estructura (texto sacado de PDF):

- El RDL empieza con un **índice** («TÍTULO I. … . . . .»): no cuenta como estructura.
- «CAPITULO I» sin tilde en una línea del RDL (Libro segundo, Título II).
- El nombre del artículo va en la misma línea en el RDL («Artículo 160.  Resolución…», a veces sigue en la línea de
  abajo: 161, 163) y en la línea de abajo en la Directiva.
- Entre «LIBRO CUARTO» y «TÍTULO I» hay un salto de página con el pie del BOE: la ruta se mantiene a través de las
  marcas de página.
- Antes del Capítulo I de la Directiva están los considerandos (1)–(54): etiqueta «Considerandos».
- En los anexos de la Directiva, el capítulo deja de valer («Anexo I · Parte A…»); la tabla del Anexo III tiene líneas
  «Artículo 2, apartado 1» que no son artículos.
- Las disposiciones del final del RDL («Disposición transitoria primera…») no son del Libro cuarto: la ruta se vacía.

Cuesta unos 150–230 caracteres de cabecera por trozo (~10 % de 2000); bge-m3 admite 8192 tokens, así que no se corta.

### Cómo queda cada tipo de documento

| Documentos | Resultado con 2000/300 |
|---|---|
| `empresa/` (26) | 20 enteros en un trozo; 5 en dos trozos (2006–2245 caracteres); 34 trozos en vez de 178 |
| FAQ (7107 caracteres) | 4 trozos, cada uno con la última pregunta `###` donde empieza |
| Exteriores, Tu Europa, Sanidad | trozos seguidos de 2000/300 con su último `##` y su rango de páginas |
| Las 4 leyes | trozos seguidos de 2000/300 con su ruta y su rango de páginas: Directiva 86 → 84 (simulado) |
| tabiji | no es Markdown: **no cambia**, una estafa o apartado por fragmento |

### Los documentos de `empresa/`

Mismo troceo que el resto (2000/300 sobre el documento entero, cabecera incluida). Medido con el
`RecursiveCharacterTextSplitter` de verdad (el de `05_rag_langchain/.venv`):

| Documento | Caracteres | Trozos |
|---|---|---|
| 20 de los 26 | hasta 2000 | 1 (entero) |
| `salud_seguridad_destino.md` | 2006 | 1840 + 164 |
| `aviso_legal_privacidad.md` | 2008 | 1760 + 246 |
| `condiciones_generales.md` | 2182 | 1986 + 477 |
| `informacion_precontractual.md` | 2222 | 774 + 1446 |
| `cancelacion_reembolsos.md` | 2245 | 1601 + 693 |
| `preguntas_frecuentes.md` | 7107 | 4 de ~1900 |

La etiqueta es la misma que hoy («título (clave, estado, fecha) · sección»), pero la sección es la del sitio donde
empieza el trozo; un trozo que empieza antes del primer `##` (el principio del documento) no lleva sección. La
política de cancelación quedaría así:

```
Viajes Nimbo · Política de cancelación y reembolsos (POL-CAN-2025-02 v2, vigente, 01/03/2025)
# Viajes Nimbo · Política de cancelación y reembolsos
Documento POL-CAN-2025-02 · Versión 2 · …  (cabecera, tabla de «Cancelación de un paquete», solo vuelo, nivel oro y
cancelaciones sin penalización, hasta «En estos casos se devuelve el 100 % de lo pagado.»)
```

```
Viajes Nimbo · Política de cancelación y reembolsos (POL-CAN-2025-02 v2, vigente, 01/03/2025) · Cancelaciones sin penalización para cualquier cliente
En estos casos se devuelve el 100 % de lo pagado.   (los 300 de solape)
## Plazo y forma del reembolso …
## Cómo cancelar …
```

La tabla de penalizaciones va en el primer trozo con todas sus excepciones, y el vigente añadido (`nuevos[:1]`) trae
ese primer trozo: la política, no solo la cabecera. La ficha (código, versión, estado, público) sigue saliendo de la
cabecera, como ahora; la regla «sustituye a» sigue leyendo el texto.

### Después: barrido de tamaños y solapes

Con 2000/300 medido, probar otros tamaños y solapes (p. ej. 1000/150, 1500/200, 3000/450), como
`experimentos/chunks.py` de rag-tenerife. Cada uno es un reindexado de 13 min.

### Cómo se mide

- Con la batería y el examen final de TRAVEL-020 y **todas las fuentes como «archivo#texto»** (también las leyes:
  `reglamento_ce_261_2004.pdf#Derecho a compensación` en vez de `#5`), para que la línea base y cada troceo sean
  comparables: una frase no depende del troceo; una sección o una página, sí.
- Orden: línea base (troceo actual, TRAVEL-020) → 2000/300 → barrido. Cada troceo es un reindexado de 13 min (lo lanza
  Mario).
- Con las cifras, se eligen **juntos** el troceo y el reranker por defecto, entre las cinco etapas de la sección
  siguiente.

### Los rerankers que se prueban (decidido con Mario el 2026-12-08)

La línea base de TRAVEL-020 (`rag/src/rag/evaluation/exams/results/resultados_2026-12-08_074800.md`) dejó tres
cosas claras:

- **Empatan**: híbrido 44, + mMiniLM 44 y + bge 43 de 51 preguntas (MRR 0,698, 0,704 y 0,703).
- **Los rerankers fallan sobre todo porque leen solo el texto**, sin la cabecera: B35 (el texto del timo no dice
  «Barcelona»), F04 y B10 (la tabla de la política antigua no dice «versión anterior»), F05 (el código POL-CAM-01 está
  en la cabecera). Un modelo mejor no lo arregla: la información no está en lo que lee.
- **bge tarda 23,5 s por pregunta en CPU** (la GPU la ocupa el Qwen). Ni con ONNX int8 (2-3× según sentence-transformers)
  bajaría de ~8 s.

BM25 y denso salen como etapas (decisión de Mario del 2026-12-08). Se miden estas cinco:

| Etapa (`--stages`) | Modelo | Por qué |
|---|---|---|
| `hybrid` | — | Sin reranker: la referencia y los 20 candidatos de los demás |
| `hybrid_minilm` | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | El de clase. **Corta a 512 tokens**: con 2000 caracteres más la cabecera puede quedarse sin leer el final del trozo |
| `hybrid_bge` | `BAAI/bge-reranker-v2-m3` | Para comparar calidad. Para el agente está fuera por tiempo |
| `hybrid_hs` | [`hindsight-ai/hs-rerank-1`](https://huggingface.co/hindsight-ai/hs-rerank-1) | Sobre mmBERT-small: 114M parámetros, pero solo ~15M calculan (el resto es la tabla de embeddings). Inglés, español y 6 más; 8192 tokens; MIT; trae ONNX; se carga con sentence-transformers |
| `hybrid_horizon` | [`Horizon-Labs/multilingual-reranker-small`](https://huggingface.co/Horizon-Labs/multilingual-reranker-small) | También sobre mmBERT-small (~141M): 47 idiomas, 8192 tokens, Apache 2.0, ONNX int8. Según sus autores, en español supera a bge (0,861 frente a 0,846 en búsqueda de productos). En formato `transformers`: comprobar que carga con `CrossEncoder` |

**Cómo se comparan:**

- **Todos los rerankers leen la cabecera + el texto** (lo mismo que BM25 y el denso). Antes de cambiarlo, mirar qué les
  dan clase y rag-tenerife (si solo el texto, es un desvío). Para saber cuánto aporta la cabecera, mMiniLM se mide una
  vez con texto solo y otra con cabecera + texto.
- **Antes de medir**, una prueba suelta de cada modelo nuevo (en el scratchpad, sin tocar el código): que carga y cuánto
  tarda con 20 trozos de 2000 caracteres en el i7-9750H (AVX2, sin AVX-512: la variante ONNX es la `avx2`).
- **Límite para el agente: ~2 s por búsqueda en CPU.** Lo que pase de ahí no se elige, aunque acierte más.
- **Criterio**: gana el reranker que supere al híbrido en Hit@5 y en MRR dentro del límite. Si quedan a 1 pregunta, el
  más simple y rápido (el híbrido solo). Desempate: que sus notas separen las preguntas fuera de tema (el umbral de
  TRAVEL-021); las del híbrido son puntos RRF y no sirven para eso.
- **hs-rerank-1 y Horizon no son de clase**: si se elige uno, es un desvío que aprueba Mario. Sus cifras de calidad las
  publican sus autores; lo que decide es el examen.

**Buscados y descartados (2026-12-08):**

| Modelo | Por qué no |
|---|---|
| Ettin rerankers (Hugging Face, mayo de 2026, 17M–1B) | Solo inglés; el corpus es casi todo español |
| Querit-Reranker (junio de 2026) | 0,4B activos o 4B: demasiado para la CPU |
| Qwen3-Reranker-0.6B, jina-reranker-v3, mxbai-rerank-v2, llama-nemotron-rerank-1b | De 0,5B en adelante y casi todos tipo LLM: lentos en CPU (nemotron, además, con licencia de NVIDIA) |
| gte-multilingual-reranker-base | 306M, la mitad que bge: seguiría tardando varios segundos |
| jina-reranker-v2-base-multilingual | Obsoleto según Jina, licencia no comercial y flash attention (pensado para GPU) |
| sinequa/passage-ranker-v1-XS-multilingual | De 2023, flojo en español (MIRACL es 0,416) y sin licencia en la ficha |

### Por qué 2000 caracteres y 300 de solape

- Con 2000 caben enteros 20 de los 26 documentos de `empresa/`, y de los que se parten, el primer trozo lleva casi
  todo (la política de cancelación: 1601 + 693). Con 2500/375 cabrían 25 de 26: es un candidato del barrido.
- 2000 caracteres son, más o menos, el `MAX_PALABRAS = 320` de clase contado en caracteres, y unos 450–500 tokens: dentro
  de los 300–512 que se suelen dar como punto de partida.
- Una «página» de referencia: la página estándar son ~1800 caracteres; nuestros PDF, ~3600 de mediana.
- 300 de solape es un 15 %: la proporción de rag-tenerife (150 de 900) y dentro del 10–20 % habitual (más del 20 %
  resta precisión).

### Descartado

- **Juntar secciones hasta 2000 caracteres** (partir por `##` y juntar las seguidas; propuesta de Claude): Mario la
  descartó el 2026-12-07. No está en clase ni en rag-tenerife, y añade reglas propias (detectar títulos, juntar,
  colas pequeñas). Solo se volvería a mirar si al medir los fallos son trozos que mezclan dos secciones o dos artículos.

## Lo que dice la web (buscado el 2026-12-07)

- No hay un tamaño universal: se elige midiendo; punto de partida habitual, 300–512 tokens
  ([LangChain](https://docs.langchain.com/oss/python/langchain/chunking),
  [Firecrawl](https://www.firecrawl.dev/blog/best-chunking-strategies-rag-2025)).
- Solape del 10–20 %; más del 20 % resta precisión
  ([BEE-30057](https://alivedise.github.io/backend-engineering-essentials/ai-backend-patterns/chunking-strategies-for-rag-systems)).
- Markdown: partir por títulos y limitar el tamaño con `RecursiveCharacterTextSplitter` dentro de cada parte
  ([MarkdownHeaderTextSplitter](https://docs.langchain.com/oss/python/integrations/splitters/markdown_header_metadata_splitter)).
- 36 estrategias, 1080 configuraciones: lo mejor, agrupar párrafos seguidos; lo peor, el tamaño fijo por caracteres
  ([arXiv 2603.06976](https://arxiv.org/html/2603.06976)). Nosotros usamos el recursivo (párrafo → línea → palabra),
  no el tamaño fijo, y lo medimos.
- Páginas, resultados en los dos sentidos: por página ganó en NVIDIA con documentos paginados
  ([NVIDIA](https://developer.nvidia.com/blog/finding-the-best-chunking-strategy-for-accurate-ai-responses/)); el
  recursivo de 512 ganó en [RAGit](https://arxiv.org/pdf/2610.24659); según Chroma, el recursivo sencillo da casi toda
  la mejora ([Splunk](https://www.splunk.com/en_us/blog/artificial-intelligence/chunking-techniques.html)).
- Poner contexto delante de cada trozo reduce los fallos de búsqueda un 35–49 %
  ([Anthropic, Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval)).

## Cifras de partida (`empresa/`, medidas con `RecursiveCharacterTextSplitter` el 2026-12-07)

Sobre el texto de cada Markdown sin el front matter (cabecera y `##` incluidos). Una primera estimación de este borrador
contaba solo el texto de las secciones y daba cifras más optimistas (25 de 26 con 2000); estas son las buenas.

| Tamaño / solape | Docs de `empresa/` enteros | Trozos de `empresa/` | FAQ |
|---|---|---|---|
| Actual (por cabeceras) | 0 de 26 | 178 | 45 |
| 900 / 150 (rag-tenerife) | 1 de 26 | 79 | 10 |
| 1000 / 150 | 1 de 26 | 67 | 8 |
| 1500 / 200 | 8 de 26 | 48 | 6 |
| 1800 / 300 | 15 de 26 | 40 | 5 |
| **2000 / 300** | **20 de 26** | **34** | **4** |
| 2500 / 375 | 25 de 26 | 29 | 4 |

## Alcance (a concretar con `plan-ticket`)

**Dentro**
- El troceo nuevo de los Markdown con 2000/300: la ficha, la cabecera de contexto (título del documento y sitio donde
  empieza, con la ruta en las leyes) y el rango de páginas.
- Reindexar (13 min, lo lanza Mario) y medir con la batería y el examen final de TRAVEL-020 frente a la línea base;
  después, el barrido de tamaños y solapes.
- Medir las cinco etapas (`hybrid`, `hybrid_minilm`, `hybrid_bge`, `hybrid_hs`, `hybrid_horizon`), con los rerankers
  leyendo la cabecera + el texto, y decidir con Mario el troceo y el reranker por defecto con las cifras.

**Fuera**
- Los Markdown de `rag/markdown/` (la conversión no se toca), tabiji y los modelos de embeddings.
- La tool del agente (TRAVEL-021).

## Dependencias y preguntas abiertas

- Dependencia nueva: `langchain-text-splitters` (`uv add --package travel-rag langchain-text-splitters`), a confirmar.
- **Títulos repetidos de Sanidad**: el OCR repite «## Antes del viaje» como cabecera de cada página, y en la simulación
  algunos trozos toman ese título como sitio en vez del tema real. ¿Ignorar los títulos que se repiten página a
  página, o tomar el primero que no se repite?
- **El reranker no lee la cabecera**: hoy recibe `text` ([search.py](../../rag/src/rag/retrieval/search.py), `rerank`),
  no `indexed_text`. **Medido en TRAVEL-020**: es la causa de 4 de los 5 fallos que meten los rerankers (B35, F04, F05,
  B10). Mirar qué le dan clase y rag-tenerife antes de cambiarlo (sería un desvío si no lo hacen).
- **Dos rerankers nuevos** (`hs-rerank-1`, `Horizon-Labs/multilingual-reranker-small`): añadirlos a `MODELS` de
  `rerank.py` y a las etapas de la evaluación. Si alguno no carga con `CrossEncoder`, se pregunta antes de escribir otro
  cargador.
- La etiqueta de las leyes (Libro · Título · Capítulo · Artículo) no está en clase ni en rag-tenerife: es un desvío,
  propuesto por Mario, que se lista en el ticket.
- Qué tamaños y solapes entran en el barrido (cada uno es un reindexado de 13 min).
