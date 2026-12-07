# TRAVEL-022 · Trocear juntando secciones hasta 2000 caracteres y elegir troceo y reranker con Hit@k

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

**Como** responsable del RAG de Viajes Nimbo, **quiero** trocear los Markdown juntando secciones seguidas hasta 2000
caracteres (y por caracteres con solape donde no hay títulos o una sección no cabe), sin cortar por página, medirlo con el
examen de TRAVEL-020 y elegir con esas cifras el troceo y el reranker, **para** que cada pasaje que lee el agente traiga
la respuesta entera y que TRAVEL-021 se monte sobre la búsqueda definitiva.

## Por qué lo hacemos

### 1. Los documentos de `empresa/` son muy pequeños y el troceo por cabeceras los parte en trozos sin contexto

Hoy el troceo es el de clase (`leer_md` de `10_corpus.py`): un fragmento por cada sección `## `, aunque el documento sea
pequeño. Medido sobre el índice de TRAVEL-019:

- Los 26 documentos de `empresa/` miden entre 106 y 356 palabras (unos 700 a 2400 caracteres); solo la FAQ es mayor
  (848 palabras, 4781 caracteres).
- Aun así están partidos en **178 fragmentos de 12 a 80 palabras**. «Idiomas» de `atencion_cliente.md` es una línea.
- `cancelacion_reembolsos.md` (1984 caracteres) está en 7 fragmentos. La respuesta a «¿cuánto me devuelven si cancelo 20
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
sus fuentes no dependen del troceo: «archivo#página» en los PDF y «archivo#texto» en el resto.

## Qué cambia y qué no

```
corpus/  →  python -m rag.conversion  →  markdown/            ← NO se toca (TRAVEL-015 y 016)
markdown/ + tabiji  →  python -m rag.chunking  →  chunks/chunks.jsonl   ← ESTO cambia: cómo se trocea
chunks.jsonl  →  python -m rag.indexing  →  index/            ← el código no cambia; se vuelve a ejecutar (13 min)
```

Los Markdown de `rag/markdown/` siguen igual. Solo cambia el troceo; el índice se rehace con los fragmentos nuevos.

## Lo decidido con Mario (2026-12-07)

### Variante principal: juntar secciones hasta 2000 caracteres

Una sola regla para todos los Markdown (Claude la propuso; Mario la eligió como principal):

1. **Partir por los títulos** (`##` y `###`), como ahora.
2. **Juntar secciones seguidas** mientras quepan en **2000 caracteres** (lo que mejor sale en el estudio de 36
   estrategias: agrupar párrafos seguidos).
3. **Si una sección sola pasa de 2000**, partirla con `RecursiveCharacterTextSplitter(chunk_size=2000,
   chunk_overlap=300)` (como `fragmentar` de rag-tenerife y lo que recomienda LangChain dentro de cada sección).
4. **Las páginas no cortan.** Las marcas `<!-- página N -->` se quitan del texto (en Sanidad son comentarios largos de
   PaddleOCR que ensuciarían el vector y el BM25), pero cada trozo guarda **las páginas que abarca** («págs. 4–5»)
   para la cita.
5. **«título · sección» delante del texto indexado** (la cabecera de contexto de clase; la versión sin LLM de la
   Contextual Retrieval de Anthropic) y **la ficha copiada en cada trozo** (front matter y cabecera de `empresa/`:
   código, versión, estado, público), como ahora.

Cómo queda cada tipo de documento:

| Documentos | Títulos | Resultado |
|---|---|---|
| `empresa/` (26) | sí | cada documento entero en un trozo (25 de 26 caben en 2000) |
| FAQ | 8 categorías `##`, 45 preguntas `###` | por categorías, con sus preguntas enteras |
| Exteriores, Tu Europa | sí | por apartados (Seguridad, Sanidad…), juntos si caben |
| Sanidad | 79 `##` (muchos repetidos por página) | por tema: 48 → ~34 trozos (simulado) |
| **Las 4 leyes** | **ninguno** («Artículo 7» es una línea normal) | trozos seguidos de 2000/300 con su rango de páginas: Directiva 86 → 84 (simulado) |
| tabiji | no es Markdown | **no cambia**: una estafa o apartado por fragmento |

Ejemplos de la simulación (Claude, 2026-12-07, aproximada, sin LangChain):
- Sanidad: «Vacunación contra la FIEBRE AMARILLA», págs. 10–12, 1786 caracteres, en **un** trozo (hoy repartida en
  tres fragmentos de página, mezclada con lo que haya en cada una). «Prevención del PALUDISMO», 2326 caracteres: no
  cabe y se parte en dos con solape.
- Directiva: trozos de ~1900 caracteres, p. ej. «págs. 15–16 · Artículo 10».

### Variante de Mario a medir

**2000/300 en todo, ignorando páginas y títulos** (`RecursiveCharacterTextSplitter` sobre el Markdown entero). En
`empresa/` y en las leyes da lo mismo que la principal; la diferencia está en la FAQ, Exteriores y Sanidad, donde los
títulos marcan dónde empieza y acaba cada idea.

### Después: barrido de tamaños y solapes

Con la variante que gane, probar otros tamaños y solapes (p. ej. 1000/150, 1500/200, 3000/450), como
`experimentos/chunks.py` de rag-tenerife.

### Cómo se mide

- Con la batería y el examen final de TRAVEL-020 y **todas las fuentes como «archivo#texto»** (también las leyes:
  `reglamento_ce_261_2004.pdf#Derecho a compensación` en vez de `#5`), para que la línea base y cada variante sean
  comparables: una frase no depende del troceo; una sección o una página, sí.
- Orden: línea base (troceo actual, TRAVEL-020) → variante principal → variante de Mario → tamaños. Cada variante es
  un reindexado de 13 min (lo lanza Mario).
- Con las cifras, se eligen **juntos** el troceo y el reranker por defecto (`minilm`, `bge` o `none`).

### Por qué 2000 caracteres y 300 de solape

- Con 2000 caben enteros 25 de los 26 documentos de `empresa/` (con 1800 se partirían la política de cancelación,
  1984; la información precontractual, 1939, y las condiciones generales, 1841). Solo se parte la FAQ.
- 2000 caracteres son, más o menos, el `MAX_PALABRAS = 320` de clase contado en caracteres, y unos 450–500 tokens: dentro
  de los 300–512 que se suelen dar como punto de partida.
- Una «página» de referencia: la página estándar son ~1800 caracteres; nuestros PDF, ~3600 de mediana.
- 300 de solape es un 15 %: la proporción de rag-tenerife (150 de 900) y dentro del 10–20 % habitual (más del 20 %
  resta precisión). Solo actúa cuando algo no cabe en un trozo.

## Lo que dice la web (buscado el 2026-12-07)

- No hay un tamaño universal: se elige midiendo; punto de partida habitual, 300–512 tokens
  ([LangChain](https://docs.langchain.com/oss/python/langchain/chunking),
  [Firecrawl](https://www.firecrawl.dev/blog/best-chunking-strategies-rag-2025)).
- Solape del 10–20 %; más del 20 % resta precisión
  ([BEE-30057](https://alivedise.github.io/backend-engineering-essentials/ai-backend-patterns/chunking-strategies-for-rag-systems)).
- Markdown: partir por títulos y limitar el tamaño con `RecursiveCharacterTextSplitter` dentro de cada parte
  ([MarkdownHeaderTextSplitter](https://docs.langchain.com/oss/python/integrations/splitters/markdown_header_metadata_splitter)).
- 36 estrategias, 1080 configuraciones: lo mejor, agrupar párrafos seguidos; lo peor, el tamaño fijo por caracteres
  ([arXiv 2603.06976](https://arxiv.org/html/2603.06976)).
- Páginas, resultados en los dos sentidos: por página ganó en NVIDIA con documentos paginados
  ([NVIDIA](https://developer.nvidia.com/blog/finding-the-best-chunking-strategy-for-accurate-ai-responses/)); el
  recursivo de 512 ganó en [RAGit](https://arxiv.org/pdf/2610.24659); según Chroma, el recursivo sencillo da casi toda
  la mejora ([Splunk](https://www.splunk.com/en_us/blog/artificial-intelligence/chunking-techniques.html)).
- Poner contexto delante de cada trozo reduce los fallos de búsqueda un 35–49 %
  ([Anthropic, Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval)).

## Cifras de partida (estimadas sobre el índice de TRAVEL-019)

| Tamaño / solape | Docs de `empresa/` enteros | Fragmentos de `empresa/` | Fragmentos HTML | FAQ |
|---|---|---|---|---|
| Actual (por cabeceras) | 0 de 26 | 178 | 154 | 45 |
| 900 / 150 (rag-tenerife) | 2 de 26 | 62 | 295 | 7 |
| 1500 / 200 | 15 de 26 | 39 | 174 | 4 |
| 1800 / 300 | 22 de 26 | 31 | 150 | 3 |
| **2000 / 300** | **25 de 26** | ~28 | ~135 | 3 |

## Alcance (a concretar con `plan-ticket`)

**Dentro**
- El troceo nuevo de los Markdown (variante principal y variante de Mario), con la ficha, la cabecera de contexto y
  el rango de páginas.
- Reindexar (13 min por variante, lo lanza Mario) y medir con la batería y el examen final de TRAVEL-020 frente a la
  línea base; después, el barrido de tamaños y solapes.
- Decidir con Mario el troceo y el reranker por defecto (`minilm`, `bge` o `none`) con las cifras.

**Fuera**
- Los Markdown de `rag/markdown/` (la conversión no se toca), tabiji y los modelos de embeddings.
- La tool del agente (TRAVEL-021).

## Dependencias y preguntas abiertas

- Dependencia nueva: `langchain-text-splitters` (`uv add --package travel-rag langchain-text-splitters`), a confirmar.
- **Títulos repetidos de Sanidad**: el OCR repite «## Antes del viaje» como cabecera de cada página, y en la simulación
  algunos trozos toman ese título como sección en vez del tema real. ¿Ignorar los títulos que se repiten página a
  página, o tomar como sección el primero que no se repite?
- **«Artículo N» como sección en las leyes** (propuesta de Claude, no está en clase ni en rag-tenerife): las leyes no
  tienen títulos `##`; la sección sería el último «Artículo N» antes del principio del trozo (y quizá su capítulo, p. ej.
  «Capítulo V · Artículo 17», que está justo encima en el Markdown). La cita quedaría
  «directiva_ue_2015_2302.pdf · págs. 16–17 · Artículo 12» en vez de «· pág. 16». Los trozos de antes del articulado
  (los considerandos, págs. 1–12 en la Directiva) irían como «Considerandos».
- Cómo se cita un trozo que empieza a mitad de sección (¿el último `##` o «parte N»?).
- Qué tamaños y solapes entran en el barrido (cada uno es un reindexado de 13 min).
