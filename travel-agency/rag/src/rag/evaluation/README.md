# Evaluación de la búsqueda del RAG

Sirve para saber **si la búsqueda encuentra el documento que responde la pregunta** y en qué puesto lo pone. Se le
hace un examen: una lista de preguntas de cliente, cada una con el documento (o la página) donde está la respuesta.

No hay LLM ni juez: no se mira si la respuesta es buena, solo si la búsqueda trae el pasaje correcto. Por eso es
rápida y sale siempre igual (TRAVEL-020, como la parte de recuperación de `14_evaluar_rag.py` del tema 7).

## El recorrido de una medida

```
examen (JSON)
   │  load_exam: ¿está bien escrito?  (ids únicos, fuentes que existen en el índice)
   ▼
para cada pregunta, las etapas (por defecto, el híbrido, + mMiniLM, + hs y + Horizon)
   │  rag.search(): como la hará el agente (solo lo que puede ver el cliente, sin añadir vigentes)
   │  rank_of: ¿en qué puesto sale la fuente esperada?
   ▼
informe en pantalla  +  archivo en exams/results/
```

## 1. El examen

Cada pregunta lleva su id, su categoría, la pregunta y **dónde está la respuesta** (`sources`):

```json
{"id": "R03", "category": "leyes",
 "question": "¿Qué compensación tengo si el vuelo llega 4 horas tarde?",
 "sources": ["reglamento_ce_261_2004.pdf#5"]}
```

Una fuente se escribe como en clase:

- **«archivo»** (`cancelacion_reembolsos.md`): vale cualquier parte del archivo;
- **«archivo#página»** (`reglamento_ce_261_2004.pdf#5`): solo esa página.

Si hay varias fuentes, basta con que salga una.

Las categorías son los tipos de documento: leyes, Sanidad, seguridad, `empresa/`, tabiji, códigos legales y
versiones.

Hay dos exámenes:

- la **batería** (`battery`), para ajustar la búsqueda;
- el **final** (`final_test`), que se guarda y solo se pasa al final, para medir sin trampa.

## 2. Las etapas

La misma pregunta se busca de varias maneras, de la más sencilla a la más completa:

| Etapa (`--stages`) | Qué hace | Por defecto |
|---|---|---|
| **BM25** (`bm25`) | busca por palabras | no (desde TRAVEL-022) |
| **denso** (`dense`) | busca por significado (bge-m3) | no (desde TRAVEL-022) |
| **híbrido** (`hybrid`) | junta las dos listas (RRF) | sí |
| **híbrido + mMiniLM** (`hybrid_minilm`) | el híbrido, y un reranker pequeño (el de clase) reordena sus 20 primeros | sí |
| **híbrido + bge** (`hybrid_bge`) | el híbrido, y un reranker grande reordena sus 20 primeros | no (desde TRAVEL-022: ~25 s por pregunta) |
| **híbrido + hs-rerank-1** (`hybrid_hs`) | el híbrido, y hs-rerank-1 (mmBERT-small, TRAVEL-022) reordena sus 20 primeros | sí |
| **híbrido + Horizon** (`hybrid_horizon`) | el híbrido, y Horizon (mmBERT-small, TRAVEL-022) reordena sus 20 primeros; **el de `rag.search()` por defecto** | sí |

Así se ve en qué etapa se pierde una respuesta y se decide qué reranker queda por defecto (en TRAVEL-022, Horizon:
[`exams/results/resultados_analisis.md`](exams/results/resultados_analisis.md), D15). Los rerankers leen la
cabecera de cada pasaje (título y sitio) además de su texto, como BM25 y el denso (TRAVEL-022). BM25 y denso salieron
de las etapas por defecto tras la línea base de TRAVEL-020, y bge en TRAVEL-022; se miden con `--stages`.

## 3. Cómo se sabe si acierta

La búsqueda devuelve los pasajes ordenados del mejor al peor. Se mira **en qué puesto sale el primero que es de la
fuente esperada**:

```
1º  directiva_ue_2015_2302.pdf · pág. 9
2º  reglamento_ce_261_2004.pdf · pág. 4
3º  reglamento_ce_261_2004.pdf · pág. 5   ← la fuente esperada: puesto 3
```

- **Acierta** si sale entre los **5 primeros**, que son los que leerá el LLM.
- **Falla** si no sale entre los 5.

## 4. Las métricas

### Aciertos (Hit@5)

Cuántas preguntas tienen la fuente esperada entre los 5 primeros. Por ejemplo, 17/24.

### MRR

Son las iniciales de *Mean Reciprocal Rank*, «media del inverso del puesto». Así se llama en clase
(`EXPLICACION_tema_2.md` §11.4 del tema 7). Mide **lo arriba** que sale la fuente esperada, no solo si sale.

Cada pregunta puntúa 1 / su puesto, o 0 si no sale entre los 5:

| Puesto | 1º | 2º | 3º | 4º | 5º | no sale |
|---|---|---|---|---|---|---|
| Puntos | 1 | 0,5 | 0,33 | 0,25 | 0,2 | 0 |

El MRR es la media de esos puntos. Por ejemplo, con tres preguntas que salen 1.ª, 3.ª y fuera de los 5:

```
MRR = (1 + 1/3 + 0) / 3 = 0,444
```

- **MRR = 1:** siempre sale la primera.
- **MRR = 0,5:** de media, sale hacia el 2º puesto.

Sirve para comparar dos etapas que aciertan las mismas preguntas: es mejor la que pone la fuente más arriba.

### Hit@20

Cuántas preguntas tienen la fuente esperada entre los **20 primeros**. El reranker solo reordena esos 20, así que
ayuda a ver dónde está el problema:

- **está en los 20 pero no en los 5:** la búsqueda la encontró y el reranker no la subió;
- **ni siquiera está en los 20:** el problema es de la búsqueda.

Las dos etapas con reranker tienen el mismo Hit@20 que el híbrido, porque reordenan sus mismos 20 candidatos.

### ms por pregunta

Lo que tarda cada búsqueda, de media. Los modelos se cargan antes de empezar a contar.

## 5. El informe en pantalla

Las cifras de este ejemplo son inventadas:

```
$ uv run python -m rag.evaluation
🧪 Examen «battery»: 24 preguntas × 5 etapas · índice 3f9a1c2e (968 fragmentos) · público cliente, sin añadir vigentes
   Cargando modelos (bge-m3, mMiniLM, bge-reranker-v2-m3)…

  R01  BM25 1º · denso 2º · híbrido 1º · híbrido + mMiniLM 1º · híbrido + bge 1º
  R02  BM25 — · denso 4º · híbrido 3º · híbrido + mMiniLM 2º · híbrido + bge 1º
  R03  BM25 7º · denso 1º · híbrido 2º · híbrido + mMiniLM — · híbrido + bge 3º
  …

¿Está la fuente esperada entre los 5 primeros? (24 preguntas)

etapa                aciertos    MRR  Hit@20      ms  fallos
BM25                   17/24   0.611   21/24      12  R02 R04 R09 R13 R18 R21 R23
denso                  19/24   0.674   23/24      95  R04 R13 R18 R21 R23
híbrido                21/24   0.722   23/24     101  R04 R18 R23
híbrido + mMiniLM      19/24   0.701   23/24    1650  R03 R04 R11 R18 R23
híbrido + bge          22/24   0.806   23/24   15700  R04 R18

Fallan en varias etapas:
  R04  en las 5                         → ni la búsqueda la encuentra: revisar el examen, el troceo o el índice
  R05  híbrido + mMiniLM, híbrido + bge → la búsqueda la encuentra; los rerankers la bajan
  R11  BM25, denso

   Por categoría · BM25:
   · leyes       3/4 aciertos
   · sanidad     2/3 aciertos
   …
```

- **Una línea por pregunta**, mientras mide: el puesto de la fuente esperada en cada etapa («—», no salió). Con bge
  la batería tarda unos 8 minutos, y así se ve que avanza.
- **La tabla**: una fila por etapa, con los aciertos, el MRR, el Hit@20, los ms y los ids que fallan.
- **Fallan en varias etapas**: las preguntas que fallan en más de una etapa, con una nota que sale de sus puestos:

  | Nota | Cuándo sale |
  |---|---|
  | ni la búsqueda la encuentra | no está entre los 20 del híbrido: el problema está antes del reranker |
  | la búsqueda la encuentra; los rerankers la bajan | el híbrido la pone entre los 5 y los dos rerankers la sacan |
  | está en los 20 del híbrido; ningún reranker la sube | el híbrido la tiene del 6.º al 20.º y ningún reranker la mete en los 5 |

  En cualquier otro caso sale sin nota.
- **Por categoría**: los aciertos de cada tipo de documento, en cada etapa.

## 6. El archivo de resultados

Cada medida se guarda en un JSON nuevo en `exams/results/`, con el examen y la fecha en el nombre
(`battery_2026-12-07_103512.json`). Nunca pisa uno anterior.

```json
{
 "date": "07/12/2026 10:35",
 "exam": "battery",
 "index_fingerprint": "3f9a1c2e…",
 "chunking": {"chunk_size": 2000, "chunk_overlap": 300},
 "audience": "cliente",
 "k": 5,
 "stages": {
  "bm25": {"label": "BM25", "hits_at_5": 25, "total": 37, "mrr": 0.495, "hits_at_20": 33, "ms_per_question": 2,
           "failures": ["B01", "B07", "B15", "…"]},
  "dense": {"label": "denso", "hits_at_5": 33, "total": 37, "mrr": 0.726, "hits_at_20": 34, "ms_per_question": 100,
            "failures": ["B15", "B17", "B21", "B23"]},
  …
 },
 "questions": [
  {"id": "B35", "category": "tabiji",
   "question": "En Barcelona un desconocido me dice que me ha caído una caca de pájaro en la chaqueta, ¿es un timo?",
   "sources": ["tabiji_scams.parquet#Barcelona › Bird Poop Distraction Robbery"],
   "by_stage": {
    "dense": {"position": 1, "hit": true, "answers": [
      {"passage": "tabiji_scams.parquet · Barcelona › Bird Poop Distraction Robbery", "expected": true,
       "score": 0.7123, "text": "Bird Poop Distraction Robbery You are walking down a quiet side street when…"},
      …4 más]},
    "hybrid_minilm": {"position": null, "hit": false, "answers": [
      {"passage": "tabiji_scams.parquet · Madrid › Bird Poop Distraction Pickpocket", "expected": false,
       "score": 6.2041, "text": "Bird Poop Distraction Pickpocket You are walking across Puerta del Sol when…"},
      …4 más]},
    …
   }},
  …
 ]
}
```

**Lo general de la medida**

| Propiedad | Qué es |
|---|---|
| `date` | cuándo se midió |
| `exam` | `battery` o `final_test` |
| `index_fingerprint` | la huella del índice: si cambia, las medidas no son comparables |
| `chunking` | con qué tamaño y solape se troceó el índice medido (TRAVEL-022); null en un índice de antes |
| `audience` | se busca solo entre lo que puede ver el cliente |
| `k` | cuántos pasajes cuentan para acertar (5) |

**Cada etapa (`stages`)**: el resumen. La clave es la etapa, como la llama el código (`bm25`, `dense`, `hybrid`,
`hybrid_minilm`, `hybrid_bge`).

| Propiedad | Qué es |
|---|---|
| `label` | su nombre en la tabla de pantalla |
| `hits_at_5` | preguntas con la fuente esperada entre los 5 primeros |
| `total` | preguntas del examen |
| `mrr` | lo arriba que sale, de 0 a 1 |
| `hits_at_20` | preguntas con la fuente esperada entre los 20 primeros |
| `ms_per_question` | lo que tarda cada búsqueda, de media |
| `failures` | los ids de las preguntas que fallan en esta etapa (la fuente esperada no sale entre los 5 primeros) |

**Cada pregunta (`questions`)**: el detalle, todo junto.

| Propiedad | Qué es |
|---|---|
| `id`, `category`, `question`, `sources` | lo que dice el examen |
| `by_stage` | lo que pasó en cada etapa, con la etapa como clave |
| `by_stage.<etapa>.position` | el puesto del primer pasaje de una fuente esperada. Sin reranker se mira hasta el 20; con reranker solo salen 5. `null`: no salió |
| `by_stage.<etapa>.hit` | si acierta: `position` entre 1 y 5 |
| `by_stage.<etapa>.answers` | los 5 primeros pasajes que dio la etapa (menos si salieron menos: BM25 solo trae los que comparten alguna palabra con la pregunta) |
| `answers[].passage` | la cita del pasaje |
| `answers[].expected` | si es de una fuente esperada |
| `answers[].score` | la nota con la que salió. Cada etapa tiene su escala: BM25 sin tope, el denso de 0 a 1 (coseno), el híbrido puntos RRF (dependen solo del puesto), los rerankers su propia nota |
| `answers[].text` | los primeros 200 caracteres del texto, para ver de qué habla |

**Para entender un fallo:** en `stages`, `failures` dice qué preguntas fallan en cada etapa. Busca la pregunta en
`questions`: en `by_stage` ves en qué puesto salió en cada etapa y qué respondió cada una, con el texto, para juzgar si
la respuesta «equivocada» tiene sentido (a veces responde igual y lo que hay que cambiar es el examen).

## Cómo se usa

Todos los comandos se lanzan desde `travel-agency/`, con el índice ya creado. Si no lo está:

```bash
cd /home/mario/ebis/travel-agency
uv run python -m rag.indexing                 # crea el índice (~13 min); necesita rag/chunks/chunks.jsonl
```

### Opciones

| Opción | Qué hace | Por defecto |
|---|---|---|
| `--exam battery` / `--exam final_test` | qué examen se mide | `battery` |
| `--questions R03 R07 …` | solo esas preguntas (sus ids) | todas |
| `--stages bm25 dense hybrid hybrid_minilm hybrid_bge hybrid_hs hybrid_horizon` | solo esas etapas (una o varias) | el híbrido, + mMiniLM, + hs y + Horizon |
| `--view` | enseña el examen y para: no busca, no carga modelos, no guarda nada (necesita el índice: con sus fichas comprueba las fuentes del examen) | — |

Todas se pueden juntar entre sí.

### Medir

```bash
cd /home/mario/ebis/travel-agency

# La batería entera, las 4 etapas por defecto (~6 min)
uv run python -m rag.evaluation

# El examen final reservado, las 4 etapas por defecto (solo al final, para medir sin trampa)
uv run python -m rag.evaluation --exam final_test

# Solo algunas preguntas de la batería, las 4 etapas por defecto (revisar un caso sin esperar)
uv run python -m rag.evaluation --questions R03 R07

# Solo algunas preguntas del examen final
uv run python -m rag.evaluation --exam final_test --questions F01 F02
```

### Medir solo algunas etapas

```bash
cd /home/mario/ebis/travel-agency

# Solo la etapa elegida (con el reranker ya decidido), toda la batería
uv run python -m rag.evaluation --stages hybrid_horizon

# La etapa elegida más el híbrido, para tener también su Hit@20 y las notas de «Fallan en varias etapas»
uv run python -m rag.evaluation --stages hybrid hybrid_horizon

# Solo las etapas sin reranker (rápido: unos segundos toda la batería)
uv run python -m rag.evaluation --stages bm25 dense hybrid

# Comparar los rerankers con su híbrido (bge solo si se pide: ~25 s por pregunta)
uv run python -m rag.evaluation --stages hybrid hybrid_minilm hybrid_hs hybrid_horizon hybrid_bge

# La etapa elegida y solo las preguntas que estás arreglando
uv run python -m rag.evaluation --stages hybrid_horizon --questions R05 R11

# La etapa elegida en el examen final
uv run python -m rag.evaluation --exam final_test --stages hybrid_horizon

# Todo junto: examen final, una etapa y dos preguntas
uv run python -m rag.evaluation --exam final_test --stages hybrid hybrid_bge --questions F01 F02
```

### Ver el examen sin medir

```bash
cd /home/mario/ebis/travel-agency

# La batería: cada pregunta con su id, su categoría y sus fuentes esperadas
uv run python -m rag.evaluation --view

# El examen final
uv run python -m rag.evaluation --exam final_test --view

# Solo algunas preguntas
uv run python -m rag.evaluation --view --questions R03 R07
uv run python -m rag.evaluation --exam final_test --view --questions F01
```

Con `--view`, `--stages` no cambia nada: no se busca en ninguna etapa.

### Ver los resultados guardados

```bash
cd /home/mario/ebis/travel-agency

# Las medidas guardadas, la última al final
ls -tr rag/src/rag/evaluation/exams/results/

# Las preguntas que fallan en cada etapa (la última medida)
jq '.stages | map_values(.failures)' "$(ls -t rag/src/rag/evaluation/exams/results/*.json | head -1)"

# El puesto de una pregunta en cada etapa
jq '.questions[] | select(.id == "B35") | .by_stage | map_values(.position)' "$(ls -t rag/src/rag/evaluation/exams/results/*.json | head -1)"

# Todo lo que pasó con una pregunta en una etapa: puesto, si acierta y las 5 respuestas con su texto
jq '.questions[] | select(.id == "B35") | .by_stage.hybrid_minilm' "$(ls -t rag/src/rag/evaluation/exams/results/*.json | head -1)"
```

### Si algo falla

```bash
cd /home/mario/ebis/travel-agency

# «[ERROR] index_missing»: no hay índice; créalo
uv run python -m rag.indexing

# «[ERROR] examen battery: R05: la fuente … no está en el índice» o «R05: id repetido»: corrige el examen
# (exams/battery.json o exams/final_test.json) y míralo antes de medir
uv run python -m rag.evaluation --view

# Ver un caso a mano: el ranking de una pregunta, con el puesto en cada rama (TRAVEL-019)
uv run python -m rag.retrieval "¿Cuánto me devuelven si cancelo el viaje 20 días antes?" --audience cliente
uv run python -m rag.retrieval "¿Cuánto me devuelven si cancelo el viaje 20 días antes?" --audience cliente --reranker bge
```

Con `--stages`, si no se mide `hybrid`, el Hit@20 de las etapas con reranker sale «—»: sale de los 20 del híbrido.

**No se repite ninguna pregunta.** En text2sql y en el agente cada pregunta se hace 3 veces porque el LLM puede
contestar distinto cada vez. La búsqueda no tiene LLM: con el mismo índice y la misma pregunta da siempre los mismos
pasajes en el mismo orden (solo cambian los ms). Las repeticiones vuelven en TRAVEL-021, cuando el agente redacte con
lo que encuentra el RAG.

## Qué hay en cada archivo

| Archivo | Qué hace |
|---|---|
| `__main__.py` | el comando: lee las opciones, mide, enseña el informe y guarda el JSON |
| `exam.py` | carga el examen, comprueba que está bien escrito y lo enseña (`--view`) |
| `evaluate.py` | dice en qué puesto sale la fuente esperada (`coincide` y `posicion` de clase) |
| `measure.py` | busca en cada etapa y calcula las métricas (`evaluar_recuperacion` de clase) |
| `exams/` | la batería, el examen final y, en `results/`, las medidas guardadas |
