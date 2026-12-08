# TRAVEL-022 · Plan de medidas: qué probar, con qué comandos y qué hacer según salga

> Para Mario. El código de TRAVEL-022 está hecho y **sin commit**. Este plan dice qué lanzar, en qué orden, qué
> mirar en cada salida y qué decidir: quedarte con algo, probar otra cosa o volver atrás. Los comandos van en
> **bloques**: cada bloque se pega entero en la terminal. Todos se lanzan desde `/home/mario/ebis/travel-agency`, y
> los índices de cada troceo se guardan en `~/travel022-indices/`.

## Dónde vamos

| Paso | Estado |
|---|---|
| Preparar (tests en verde, copia de la línea base en `~/travel022-indices/`) | ✅ 2026-12-08 |
| Trocear e indexar 2000/300 (754 fragmentos, 829 s) | ✅ 2026-12-08, en `~/travel022-indices/index_2000_300` |
| Medida intermedia: **troceo viejo + reranker leyendo la cabecera** | ✅ 2026-12-08, sin querer: la copia a `rag/index/` no se hizo (ver abajo) |
| Fase 1: medir 2000/300 (con el límite de ~2 s, que después pasó a ~5 s) | ✅ 2026-12-08, informe `rag/src/rag/evaluation/exams/results/resultados_2026-12-08_154603.md`. Ningún reranker cabe en 2 s y gana: hs 46 a 2,1 s, mMiniLM 42; bge y Horizon, fuera por tiempo |
| Fase 2: 1500/200 | ✅ 2026-12-08: hs 46 a 1,69 s, mMiniLM 44, híbrido 42. Todas las medidas y decisiones, en `rag/src/rag/evaluation/exams/results/resultados_analisis.md` |
| El límite pasa a ~5 s: Horizon vuelve. 2000/300 y 1500/200 medidos otra vez con híbrido, mMiniLM, hs y Horizon | ✅ 2026-12-08: Horizon 48 con 1500/200 (4,5 s) y con el troceo viejo (5,05 s), 47 con 2000/300; las etapas repetidas dan los mismos puestos. `resultados_analisis.md` empezado de nuevo con estas medidas |
| Fase 2: decidir troceo y reranker | ✅ 2026-12-08: **1500/200 + Horizon** (D15 de `resultados_analisis.md`) |
| Cerrar el ticket (valores por defecto, informe, commits) | pendiente |

### La medida intermedia (índice viejo, código nuevo)

Se midió con el índice de TRAVEL-020 (968 fragmentos) porque faltó copiar el nuevo a `rag/index/`. Los JSON lo
dicen con `"chunking": null` (`battery_2026-12-08_145938.json` y `final_test_2026-12-08_150730.json`). Sirve
igualmente: aísla **un solo cambio**, que el reranker lea la cabecera.

| Etapa | Línea base (sin cabecera) | Con cabecera, troceo viejo | MRR (51) | ms por pregunta |
|---|---|---|---|---|
| híbrido | 44 | 44 | 0,698 | 90 |
| + mMiniLM | 44 | **46** | 0,791 | 1800 |
| + bge | 43 | **46** | 0,812 | 23 600 |
| + hs-rerank-1 | — | **46** | 0,796 | 1850-1980 |
| + Horizon | — | **48** | 0,804 | **4800-5150** |

- Leer la cabecera funciona: los rerankers suben de 43-44 a 46-48. Arregla B17, B30 y F11 y sube B35.
- **Horizon queda fuera para el agente**: tarda más del doble del límite de 2 s.
- **hs-rerank-1 va justo en el límite** con fragmentos cortos; con trozos de 2000 caracteres puede pasarse.
- Siguen fallando en todas las etapas B15, B23 y F06, y F04 en todas salvo Horizon.

## 0. Qué decides y con qué lo comparas

Hay **tres cosas que puedes cambiar**. Cada una se prueba sin tocar las otras:

| Qué | Opciones | Qué hay que rehacer para probarla | Tiempo |
|---|---|---|---|
| **El reranker** | ninguno (híbrido solo), mMiniLM, bge, hs-rerank-1, Horizon | Nada: solo medir con otro `--stages` | 2-30 min |
| **El troceo** (tamaño/solape) | 2000/300 (ahora), 1500/200, 2500/375, 1000/150, 3000/450 | Trocear + indexar + medir | ~15 min por troceo + medida |
| **Las etiquetas de las leyes** (`markdown_laws.py`) | con ellas (ahora) o sin ellas (solo el título de la ley) | Me lo pides (cambio una línea), trocear + indexar + medir | ~20 min |

El orden es el del ticket: **fase 1 = elegir el reranker con 2000/300; fase 2 = elegir el troceo con ese reranker**.
Las etiquetas de las leyes son un experimento opcional (apartado 5).

### Qué ha cambiado respecto a la línea base

| Antes (TRAVEL-020) | Ahora (TRAVEL-022) |
|---|---|
| Un fragmento por sección `##`/`###` y por página de PDF, partido a 320 palabras: **968 fragmentos** | Trozos de **2000 caracteres con 300 de solape** (`RecursiveCharacterTextSplitter`, como rag-tenerife): **540 + 214 de tabiji = 754** |
| `empresa/`: 178 fragmentos; la política de cancelación, en 7 | `empresa/`: 34 trozos; 20 de 26 documentos caben enteros; la política, en 2 |
| Cabecera: «título · sección» o «título · pág. N» | Cabecera: «título · sitio donde empieza el trozo» (en las leyes, «Libro … · Título … · Capítulo … · Artículo 161. …»; en Sanidad, «parte · tema») |
| El reranker leía solo el texto | **El reranker lee cabecera + texto**, como BM25 y el denso |
| Rerankers: mMiniLM y bge | Además **hs** (hs-rerank-1) y **horizon** (Horizon), ya en tu caché de Hugging Face |
| Etapas por defecto: BM25, denso, híbrido, + mMiniLM, + bge | Por defecto: **híbrido, + mMiniLM, + bge, + hs, + horizon** |
| El JSON de resultados no decía el troceo | Lleva `"chunking": {"chunk_size": 2000, "chunk_overlap": 300}` (`null` con un índice viejo) |

### La línea base (`rag/src/rag/evaluation/exams/results/resultados_2026-12-08_074800.md`)

| Etapa | Batería (37) | Final (14) | **Juntos (51)** | MRR | s/pregunta |
|---|---|---|---|---|---|
| híbrido | 32 | 12 | **44** | 0,698 | 0,09 |
| híbrido + mMiniLM | 33 | 11 | **44** | 0,704 | 1,8 |
| híbrido + bge | 31 | 12 | **43** | 0,703 | 23,5 |

**Cómo leer la tabla que sale de cada medida:**

```
etapa                 aciertos     MRR  Hit@20      ms  fallos
```

- `aciertos`: preguntas con la fuente buena entre los 5 primeros (Hit@5).
- `MRR`: 1 si sale la primera, 0,5 si sale segunda…; premia que salga arriba.
- `Hit@20`: la fuente está entre los 20 candidatos que recibe el reranker. Si falla aquí, el reranker no puede
  arreglarlo: es cosa del troceo o de la búsqueda.
- `ms`: lo que tarda cada pregunta.
- `fallos`: los ids de las preguntas que fallaron.

**Regla para decidir en todo el plan:** cuenta las dos medidas juntas (51 preguntas). Una diferencia de **1 pregunta
es ruido**; de **2 o más**, es una mejora de verdad. Si empatan, gana lo más simple y lo más rápido.

## 1. Cómo funcionan los índices (léelo una vez)

La evaluación **siempre lee `rag/index/`**. Cada troceo se prepara una vez en su carpeta de `~/travel022-indices/`
(`index_2000_300`, `index_1500_200`…) y, para medirlo, se copia a `rag/index/`. Cambiar de troceo es copiar una
carpeta (segundos), no reindexar (13-15 min).

**Por qué fuera del repo:** `.gitignore` ignora `rag/index/` y `rag/chunks/`, pero no otras carpetas dentro de `rag/`.
Una copia ahí saldría en `git status` y podría acabar en un commit.

**La comprobación que va siempre antes de medir:** `cat rag/index/info.json` y mira `"chunks"`. Cada troceo tiene
su número: si no es el que esperas, estás midiendo otro índice.

| Índice | `"chunks"` |
|---|---|
| Línea base (`index_travel020`) | 968 |
| 2000/300 | 754 |
| Los demás | Lo dice el bloque de trocear al terminar («… fragmentos + tabiji: 214 fragmentos»): súmalos |

**La comprobación después de medir:** el JSON de cada medida dice con qué troceo se hizo.

```bash
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

Debe salir el troceo que querías medir dos veces (una por examen). `null` = índice viejo.

## 2. Fase 1: elegir el reranker (con 2000/300)

El troceo 2000/300 ya está preparado en `~/travel022-indices/index_2000_300`.

**Bloque 1: poner el índice 2000/300 y comprobarlo (segundos)**

```bash
cd /home/mario/ebis/travel-agency
rm -rf rag/index && cp -r ~/travel022-indices/index_2000_300 rag/index
cat rag/index/info.json
```

Debe decir `"chunks": 754`. Si dice 968, no se copió: repite el bloque.

**Bloque 2: la medida completa (25-30 min; bge es casi todo el tiempo)**

```bash
uv run python -m rag.evaluation
uv run python -m rag.evaluation --exam final_test
```

Mide las 5 etapas por defecto. bge se mide aquí **una vez** con el troceo nuevo, como referencia de calidad; en las
demás medidas del plan ya no hace falta.

**Bloque 3: comprobar con qué troceo se midió (segundos)**

```bash
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

Debe salir `{"chunk_size":2000,"chunk_overlap":300}` dos veces.

**Qué mirar**, sumando los dos exámenes (51 preguntas) y comparando con la línea base y con la medida intermedia:

1. **Aciertos y MRR de cada etapa.** ¿Alguna pasa de 44 por 2 o más? ¿Y de la medida intermedia (46)?
2. **Los `ms`.** Con trozos más largos los rerankers tardan más: ¿siguen mMiniLM y hs por debajo de 2000?
3. **Las de las leyes** (B15 «artículo 7», B17 «artículo 160», B21 «excede del 8 %», B23 «excepciones del 103»,
   F06 «overbooking»): ¿salen ahora en alguna etapa? Las etiquetas de las leyes iban a por ellas.
4. **Las de la cabecera** (B35, B10, F04, F05): ¿las suben los rerankers?
5. **Hit@20 del híbrido.** Si baja respecto a la línea base (35 + 13), el problema está en el troceo, no en el
   reranker.

### Decidir el reranker

| Lo que sale | Qué hacer | Siguiente paso |
|---|---|---|
| **Un reranker de ≤ 2 s gana al híbrido por 2 o más** (aciertos), y no baja en MRR | **Ese es el elegido.** Si ganan dos, el de más aciertos; si empatan, el más rápido | Fase 2 |
| **Todos quedan a 1 del híbrido** (arriba o abajo) | **El híbrido solo**: igual de bueno, más simple y 20 veces más rápido | Fase 2. Apunta que TRAVEL-021 necesitará otra nota para el umbral (sin reranker no hay nota de 0 a 1) |
| **Gana uno que tarda > 2 s** (bge, Horizon) | No vale para el agente. Elige el mejor de los que tardan ≤ 2 s según las dos filas de arriba | Fase 2 |
| **mMiniLM y hs pasan de 2 s** con trozos de 2000 | Ningún reranker cabe en el límite con este troceo | Fase 2 con trozos más pequeños (1500/200): los rerankers leen menos y tardan menos |
| **mMiniLM queda por debajo de hs** y falla en trozos largos | Es su corte a 512 tokens: con la pregunta y la cabecera delante, no llega a leer el final de un trozo de 2000 | Elige hs. Si en la fase 2 gana un troceo de 1000-1500, mira otra vez mMiniLM (la fase 2 ya lo mide) |
| **Todo empeora** (el híbrido baja 2 o más: 42 o menos) | Mira qué preguntas caen y su Hit@20. Si son trozos que mezclan dos temas, la fase 2 con 1500/200 o 1000/150 lo arregla | Si sospechas un fallo de etiquetas o de limpieza, pásamelo. Si no, fase 2 |
| **B15, B23 o F06 siguen sin salir** en ninguna etapa | Es lo esperado: la pregunta usa palabras distintas a las de la ley y las etiquetas no bastan | Nada en este ticket; se apunta. Puedes probar el apartado 5 |

**Pásame** la salida del bloque 2. Escribo el informe `resultados_<fecha>.md` con tres columnas (línea base,
cabecera con el troceo viejo y 2000/300) y lo apunto en el ticket.

## 3. Fase 2: elegir el troceo

Cada troceo es un bloque: trocear, indexar (13-15 min), ponerlo en `rag/index/` y medir. Se miden el híbrido y los
dos rerankers que pueden caber en 2 s (mMiniLM y hs), así se ve también si el reranker elegido sigue siendo el
mejor con otro tamaño. bge y Horizon ya no: tardan demasiado para el agente.

| Orden | Troceo | Por qué probarlo |
|---|---|---|
| 1 | **1500/200** | Trozos más precisos y rerankers más rápidos; en `empresa/`, 48 trozos y 8 de 26 documentos enteros |
| 2 | **2500/375** | 25 de 26 documentos de `empresa/` enteros; trozos de ley más largos, con más contexto |
| 3 | **1000/150** | Lo más parecido a rag-tenerife (900/150); unos 1150 trozos. Solo si 1500 gana a 2000 |
| 4 | 3000/450 | Solo si 2500 gana a 2000 |

**1500/200 (~20 min)**

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.chunking --chunk-size 1500 --chunk-overlap 200 --out ~/travel022-indices/chunks_1500_200.jsonl
uv run python -m rag.indexing --chunks ~/travel022-indices/chunks_1500_200.jsonl --out ~/travel022-indices/index_1500_200
rm -rf rag/index && cp -r ~/travel022-indices/index_1500_200 rag/index
cat rag/index/info.json
uv run python -m rag.evaluation --stages hybrid hybrid_minilm hybrid_hs
uv run python -m rag.evaluation --exam final_test --stages hybrid hybrid_minilm hybrid_hs
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

**2500/375 (~20 min)**

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.chunking --chunk-size 2500 --chunk-overlap 375 --out ~/travel022-indices/chunks_2500_375.jsonl
uv run python -m rag.indexing --chunks ~/travel022-indices/chunks_2500_375.jsonl --out ~/travel022-indices/index_2500_375
rm -rf rag/index && cp -r ~/travel022-indices/index_2500_375 rag/index
cat rag/index/info.json
uv run python -m rag.evaluation --stages hybrid hybrid_minilm hybrid_hs
uv run python -m rag.evaluation --exam final_test --stages hybrid hybrid_minilm hybrid_hs
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

**1000/150 (~25 min; solo si 1500 gana a 2000)**

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.chunking --chunk-size 1000 --chunk-overlap 150 --out ~/travel022-indices/chunks_1000_150.jsonl
uv run python -m rag.indexing --chunks ~/travel022-indices/chunks_1000_150.jsonl --out ~/travel022-indices/index_1000_150
rm -rf rag/index && cp -r ~/travel022-indices/index_1000_150 rag/index
cat rag/index/info.json
uv run python -m rag.evaluation --stages hybrid hybrid_minilm hybrid_hs
uv run python -m rag.evaluation --exam final_test --stages hybrid hybrid_minilm hybrid_hs
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

**3000/450 (~20 min; solo si 2500 gana a 2000)**

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.chunking --chunk-size 3000 --chunk-overlap 450 --out ~/travel022-indices/chunks_3000_450.jsonl
uv run python -m rag.indexing --chunks ~/travel022-indices/chunks_3000_450.jsonl --out ~/travel022-indices/index_3000_450
rm -rf rag/index && cp -r ~/travel022-indices/index_3000_450 rag/index
cat rag/index/info.json
uv run python -m rag.evaluation --stages hybrid hybrid_minilm hybrid_hs
uv run python -m rag.evaluation --exam final_test --stages hybrid hybrid_minilm hybrid_hs
ls -t rag/src/rag/evaluation/exams/results/*.json | head -2 | xargs -I{} jq -c '.chunking' {}
```

En cada bloque, el primer comando dice cuántos fragmentos salen: el `"chunks"` de `info.json` tiene que ser esa
suma, y la última línea tiene que mostrar el troceo del bloque dos veces.

**Cómo decidir:**

| Lo que sale | Qué hacer |
|---|---|
| Un troceo gana a 2000/300 por 2 o más | **Ese.** Si es 2500, prueba también 3000/450; si es 1500, prueba 1000/150 |
| Todos quedan a 1 de 2000/300 | **2000/300**: caben bien en el contexto del Qwen y la mayoría de `empresa/` va entera |
| Uno sube en aciertos pero baja en MRR (o al revés) | Mira qué preguntas cambian. Si las que gana son de `empresa/` (lo que usa más el agente), pesa más eso |
| Con el troceo ganador cambia el reranker que va mejor (mMiniLM frente a hs) | Quédate con el que gane con ese troceo: el reranker se elige para el troceo que se queda |
| Un troceo más pequeño hace que los rerankers bajen de 2 s cuando con 2000 no cabían | Cuenta como ventaja de ese troceo, aunque empate en aciertos |

## 4. Cuándo volver a probar algo

| Si… | Vuelve a medir |
|---|---|
| **Cambias el Markdown** (`rag/markdown/`) o la conversión | El troceo elegido entero: su bloque de la fase 2 (o el de 2000/300 del apartado 2, con el trocear e indexar delante) |
| **Cambias el examen** (preguntas o fuentes) | La línea base y el troceo elegido, con el mismo examen, para comparar |
| **Me pides cambiar las etiquetas** o la limpieza | El troceo elegido, después de trocear e indexar |
| Una pregunta que antes iba y ahora no te parece **rara** | Solo esa pregunta (bloque de abajo) |

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.evaluation --questions B07 --stages hybrid hybrid_minilm hybrid_hs
```

(cambia `B07` por la pregunta; para las F, añade `--exam final_test`).

Cambiar solo el reranker **no** obliga a reindexar: el índice es el mismo para todos.

## 5. Experimento opcional: ¿sirven las etiquetas de las leyes?

`markdown_laws.py` es lo único hecho a medida (unas 100 líneas: Libro · Título · Capítulo · Artículo). Si las
preguntas de las leyes (B15, B17, B21, B23, F06) **no mejoran** frente a la línea base, quizá no merece la pena
mantenerlo.

Cómo probarlo: **pídemelo**. Cambio una línea para que las leyes lleven solo el título del documento. Luego lanzas
este bloque (~20 min):

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.chunking --chunk-size 2000 --chunk-overlap 300 --out ~/travel022-indices/chunks_2000_300_sin_leyes.jsonl
uv run python -m rag.indexing --chunks ~/travel022-indices/chunks_2000_300_sin_leyes.jsonl --out ~/travel022-indices/index_2000_300_sin_leyes
rm -rf rag/index && cp -r ~/travel022-indices/index_2000_300_sin_leyes rag/index
cat rag/index/info.json
uv run python -m rag.evaluation --questions B15 B17 B21 B23 --stages hybrid hybrid_minilm hybrid_hs
uv run python -m rag.evaluation --exam final_test --questions F06 --stages hybrid hybrid_minilm hybrid_hs
```

(Si el troceo elegido no es 2000/300, cambia los números y los nombres de las carpetas).

| Lo que sale | Qué hacer |
|---|---|
| Sin etiquetas, igual o mejor | Quito `markdown_laws.py`: menos código a medida |
| Con etiquetas, 2 o más preguntas mejor | Se queda |
| Con etiquetas, 1 mejor | Tu decisión. Yo lo quitaría: una pregunta es ruido |

## 6. Volver atrás

**Solo el índice** (seguir con el código nuevo, pero buscar en la línea base o en otro troceo):

```bash
cd /home/mario/ebis/travel-agency
rm -rf rag/index && cp -r ~/travel022-indices/index_travel020 rag/index
cat rag/index/info.json
```

(debe decir 968; para otro troceo, cambia `index_travel020` por su carpeta).

Ojo: con el código nuevo, el reranker lee cabecera + texto también en el índice viejo (es la medida intermedia de
arriba). Para la línea base **exacta** de TRAVEL-020 hay que volver también al código (siguiente bloque).

**Todo** (el código de TRAVEL-022 y los datos):

```bash
cd /home/mario/ebis/travel-agency
git restore contracts rag uv.lock
rm rag/src/rag/chunking/markdown_card.py rag/src/rag/chunking/markdown_cleaning.py rag/src/rag/chunking/markdown_laws.py
uv sync
rm -rf rag/index && cp -r ~/travel022-indices/index_travel020 rag/index
cp ~/travel022-indices/chunks_travel020.jsonl rag/chunks/chunks.jsonl
uv run pytest rag/tests -q
```

`git restore` deshace los cambios en los archivos que ya existían, pero no borra los archivos nuevos (por eso el
`rm`) ni este plan. `uv sync` quita langchain-text-splitters.

**Solo una parte** (por ejemplo, quedarte con los rerankers nuevos pero no con el troceo, o al revés): dímelo y lo
separo. Los cambios están en sitios distintos:

- el troceo, en `rag/src/rag/chunking/`;
- los rerankers, en `retrieval/rerank.py` y `evaluation/measure.py`;
- que el reranker lea la cabecera, en `retrieval/search.py`;
- el contrato, en `contracts/src/contracts/rag.py`.

## 7. Cuando acabes

1. **Deja puesto el troceo elegido** en las dos carpetas que lee el proyecto (el ejemplo es 2000/300: cambia los
   cuatro `2000_300` por el elegido):

   ```bash
   cd /home/mario/ebis/travel-agency
   rm -rf rag/index && cp -r ~/travel022-indices/index_2000_300 rag/index
   cp ~/travel022-indices/chunks_2000_300.jsonl rag/chunks/chunks.jsonl
   cat rag/index/info.json
   ```

2. **Dime el reranker y el troceo elegidos** (y si quitamos las etiquetas de las leyes). Yo:
   1. pongo los valores elegidos por defecto en el código (`CHUNK_SIZE`/`CHUNK_OVERLAP` y el reranker por defecto
      de `rag.search()`);
   2. escribo el informe final y actualizo el ticket, `PROYECTO.md` §4 y los `AGENTS.md`;
   3. te lo enseño para revisarlo y, con tu OK, hago los commits.

3. Cuando todo esté en commit, puedes borrar `~/travel022-indices` (o guardar solo `index_travel020`, por si
   TRAVEL-021 necesita la línea base).

## Resumen en una pantalla

```
✅ Preparar        tests · copia de la línea base · 2000/300 troceado e indexado
✅ Intermedia      troceo viejo + cabecera: rerankers 46-48 de 51
✅ Fase 1          2000/300: hs 46, Horizon 47
✅ Fase 2          1500/200: hs 46, Horizon 48 a 4,5 s
✅ Límite ~5 s     Horizon vuelve (antes, ~2 s); 2000/300 y 1500/200 medidos otra vez con Horizon
✅ Decidido       1500/200 + Horizon (D15)
   Opcional        etiquetar todos los artículos del trozo (solo ayudaría a F06)
   Al acabar       dejar el elegido en rag/index y rag/chunks → defaults, informe, commits
```
