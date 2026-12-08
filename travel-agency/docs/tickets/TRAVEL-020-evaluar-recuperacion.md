# TRAVEL-020 · Evaluar la recuperación del RAG con Hit@k por etapa

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos y opciones
> (`python -m rag.evaluation --exam battery|final_test --view --questions`), y también los campos del examen (`id`,
> `category`, `question`, `sources`). Solo los comentarios, la documentación y el texto de las preguntas van en
> castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`) |
| Estado | **Hecho** (2026-12-08): código, examen y línea base medida; el reranker se elige en TRAVEL-022 |
| Creado | 2026-12-06 |
| Etiquetas | rag, fase-8, evaluación, hit@k, reranker |

## Historia de usuario

**Como** responsable del RAG de Viajes Nimbo, **quiero** medir con un examen si `rag.search()` encuentra el documento
correcto en cada etapa (BM25, denso, híbrido y los dos rerankers), **para** saber qué etapa falla y tener una línea base
con la que decidir, en TRAVEL-022, el troceo y el reranker antes de darle la búsqueda al agente (TRAVEL-021).

## Contexto

TRAVEL-019 dejó el índice real (968 fragmentos) y `rag.search()` con tres modos (`dense`, `lexical`, `hybrid`) y tres
rerankers (`minilm` por defecto, `bge`, `none`). Hoy no hay ninguna medida de si encuentra lo que debe: solo una
muestra de 5 preguntas revisada a mano, que ya encontró un caso que falla (abajo). `PROYECTO.md` §9 pide para el RAG el
«Hit@k por etapa», sin LLM y por tanto sin pass^k ni repeticiones.

**Casos ya conocidos** (de la muestra del cierre de TRAVEL-019, 2026-12-06):
- **«¿Cuánto me devuelven si cancelo el viaje 20 días antes de salir?»**, con la política vigente
  (`cancelacion_reembolsos.md`, POL-CAN-2025-02). Pasajes buenos: `cancelacion_reembolsos.md · Cancelación de un
  paquete` (la tabla de penalizaciones por días) y la FAQ `preguntas_frecuentes.md · Cancelaciones y cambios › ¿Cuánto
  me cuesta cancelar un paquete?`. La híbrida los tiene en su top-20 (FAQ 1ª, tabla 9ª, «Plazo y forma del reembolso»
  4ª), pero **los dos rerankers los echan del top-5**: mMiniLM sube «Cambio de fecha» (14º → 1º) y «¿Puedo pagar a
  plazos?» (16º → 2º), con todas las notas bajas o negativas; bge-reranker-v2-m3 lo hace mejor (sube «Plazo y forma
  del reembolso» y la información precontractual) pero también deja fuera la tabla y la FAQ. Hipótesis: la respuesta
  está en una tabla Markdown. Sale además la v1 sustituida (por significado, 2ª y 3ª), con su aviso.
- **El vigente añadido es su «Cabecera»**: la regla de `12_buscar.py` añade el primer fragmento del documento
  vigente (`nuevos[:1]`), que avisa de la versión pero no trae la sección que responde. Aquí no se mide (se busca sin
  añadir vigentes, como clase); queda apuntado para TRAVEL-021.
- Bien en la muestra (casos fáciles): vacunas → guía de Sanidad (págs. 12, 8, 5) y `salud_seguridad_destino.md ·
  Vacunas`; retraso de 4 h → `reglamento_ce_261_2004.pdf · pág. 5` (artículo 7); taxis en Roma → estafas de Roma de
  tabiji.

**Referencias leídas:**
- `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py` (`--parte recuperacion`:
  `coincide`, `posicion`, `evaluar_recuperacion`, la tabla de aciertos, MRR, ms y fallos; `--guardar`) y su examen
  `examen/examen_rag.json` (`id`, `tipo`, `pregunta`, `fuentes` como «archivo» o «archivo#página»). **Es la
  referencia principal.**
- Tema 5, `05_rag_langchain/clases/03-recuper-info-2/Solución ejercicio propuesto.ipynb`: `evaluate_ranker` (Hit@k y
  MRR@k con un relevante por pregunta) y la tabla de una fila por buscador.
- `Ejercicios/rag-tenerife/`: `preguntas.csv` (`tipo` `respondible` / `sin_respuesta`) y `hit_pagina` (NA en las
  preguntas sin respuesta).
- `docs/guia-evaluacion-estrategias-agente.md` §8.1 (qué se reutiliza y qué es propio de cada pieza) y el paquete
  común `evaluation/` (TRAVEL-012): de él solo sirven `print_breakdown` y `pct`; el resto mide LLM (pass^k, tokens,
  coste).
- Las evaluaciones de `text2sql/src/text2sql/evaluation/` y `agent/src/agent/evaluation/` (`exam.py` con `load_exam`
  y `view`, `__main__.py` con `--exam`, `--view`, `--questions` y el JSON de resultados).
- `PROYECTO.md` §9 (nivel «RAG»: Hit@k, sin pass^k) y §10 (fase 8: «Hit@k por etapa»).

**Desvíos respecto al patrón de clase:**
- **Etapas con reranker** en vez de comparar modelos de embeddings (solo hay uno, bge-m3): BM25, denso, híbrido,
  híbrido + mMiniLM e híbrido + bge.
- **Hit@20 además de Hit@5 y MRR**: dice si el reranker tenía la respuesta entre sus 20 candidatos (el caso de la
  cancelación).
- **Batería + examen final reservado**, como text2sql y el agente, en vez de un solo examen.
- **Busca como el agente**: `audience="cliente"` (clase no tiene filtro de público). Sin añadir vigentes, como clase.
- **`--stages`** (decidido con Mario el 2026-12-07): clase mide siempre todos los modelos y modos; aquí, con el
  reranker ya elegido, se puede medir solo su etapa al mejorar el troceo o el examen. No se repite ninguna búsqueda: la
  búsqueda es determinista (AC-12), así que no hay `--repetitions` como en text2sql.
- **«archivo#texto»** (decidido con Mario el 2026-12-07): clase solo tiene «archivo» y «archivo#página». En los
  documentos sin páginas, «archivo» es demasiado grueso: `cancelacion_reembolsos.md` tiene 7 secciones y la respuesta
  sobre la penalización solo está en una (en TRAVEL-019 bge sacó «Plazo y forma del reembolso» y dejó fuera la tabla:
  por archivo sería un acierto); la FAQ tiene 45 y `tabiji_scams.parquet` junta 19 ciudades. Se descartó
  «archivo#sección» porque deja de valer si cambia el troceo (TRAVEL-022): una frase del texto vale con cualquier
  troceo. Es la idea de los `hechos` de clase aplicada al pasaje.
- **Sin preguntas «imposibles»**: la abstención se mide con el LLM en TRAVEL-021.
- **Desglose por categoría** (`print_breakdown` del paquete `evaluation/`), como text2sql y el agente.
- **Cada pregunta con todo lo que salió, junto** (decidido con Mario el 2026-12-08, tras la línea base; sustituye a
  los `{id, found}` del 2026-12-07): en `stages`, una entrada por etapa con su nombre como clave, sus métricas y
  `failures` con solo los ids, como los `fallos` de clase. En cada pregunta, `by_stage`: por etapa, `position` (el
  puesto de la fuente esperada, las `posiciones` de clase), `hit` y `answers`, los 5 pasajes que salieron, cada uno
  con `passage` (la cita), `expected` (si es de una fuente esperada), `score` (la nota con la que salió en esa etapa:
  BM25, coseno, RRF o reranker; servirá para el umbral de TRAVEL-021) y `text` (los primeros 200 caracteres). Así se
  juzga si una respuesta «equivocada» responde igual (como B21) sin volver a buscar.
- **«Fallan en varias etapas» con su nota** (decidido con Mario el 2026-12-07): clase no lo tiene. Sale de los
  mismos puestos (sin buscar más) y separa los fallos de la búsqueda de los del reranker, para decidir el reranker.
- **Organización del proyecto**: `python -m rag.evaluation` con `--exam`, `--view` y `--questions`, y los resultados en
  `rag/src/rag/evaluation/exams/results/` (como el agente, decidido con Mario el 2026-12-06). `PROYECTO.md` §9 dice
  `rag/eval/`: se corrige.

## Alcance

**Dentro**
- El comando `python -m rag.evaluation` (carpeta `rag/src/rag/evaluation/`, como las de text2sql y el agente).
- La batería (~24 preguntas) y el examen final reservado (~10), redactados por Claude leyendo el corpus y revisados por
  Mario: leyes, Sanidad, seguridad (HTML), `empresa/`, tabiji, códigos legales y versiones, con el caso de la
  cancelación.
- La **línea base**: la medida con el índice real y el troceo actual (la lanza Mario: con bge, ~8 min).

**Fuera**
- Preguntas sin respuesta y abstención (TRAVEL-021, con el LLM y el juez).
- Juez y respuesta redactada: aquí no hay LLM.
- Cambiar los presupuestos (top-50 por rama, 20 al reranker, k = 5) o el tamaño de los fragmentos: si las cifras lo
  piden, se apunta y va en otro ticket.
- Arreglar el caso de la cancelación o la regla del vigente añadido: se miden o se apuntan, no se arreglan aquí.
- Comparar modelos de embeddings.
- **Decidir el reranker por defecto y cambiar el troceo**: van juntos en TRAVEL-022, que se hace antes de TRAVEL-021
  (decidido con Mario el 2026-12-07). El reranker que funciona mejor depende del tamaño de los trozos, y el agente
  (TRAVEL-021) debe montarse sobre la búsqueda ya elegida, no sobre una que va a cambiar.

## Criterios de aceptación

### Camino feliz

**AC-1 — La batería da una tabla con las 5 etapas**
- **Dado** el índice creado y la batería
- **Cuando** ejecuto `python -m rag.evaluation`
- **Entonces** sale una tabla con una fila por etapa (BM25, denso, híbrido, híbrido + mMiniLM, híbrido + bge), como la
  de `14_evaluar_rag.py`, con sus aciertos en los 5 primeros (n/total), MRR, Hit@20, ms por pregunta y los ids que
  fallan
- **Y** debajo, «Fallan en varias etapas»: cada pregunta que falla en más de una etapa, con esas etapas («en las 5» si
  son todas) y una nota según sus puestos:
  - no está entre los 20 del híbrido → «ni la búsqueda la encuentra: revisar el examen, el troceo o el índice»;
  - el híbrido la pone entre los 5 y los dos rerankers la sacan → «la búsqueda la encuentra; los rerankers la bajan»;
  - el híbrido la pone del 6.º al 20.º y ningún reranker la sube → «está en los 20 del híbrido; ningún reranker la
    sube»;
  - cualquier otro caso, sin nota

**AC-2 — Acierto por archivo, por página o por texto**
- **Dado** una pregunta con la fuente esperada `cancelacion_reembolsos.md`, otra con `reglamento_ce_261_2004.pdf#5` y
  otra con `cancelacion_reembolsos.md#De 30 a 15 días`
- **Cuando** se corrigen
- **Entonces** cualquier sección de `cancelacion_reembolsos.md` cuenta como acierto
- **Y** del reglamento solo cuenta la página 5: la 4 no
- **Y** con «archivo#texto» solo cuenta un pasaje de ese archivo cuya cita o cuyo texto contiene esa frase (sin
  distinguir tildes, mayúsculas ni saltos de línea): la tabla de penalizaciones sí, «Plazo y forma del reembolso» no

**AC-3 — Las métricas salen con las cuentas de clase**
- **Dado** tres preguntas cuya primera fuente esperada sale 1.ª, 3.ª y fuera de los 5 primeros (12.ª entre los 20) en
  una etapa
- **Cuando** se mide esa etapa
- **Entonces** Hit@5 = 2/3, MRR = (1 + 1/3 + 0) / 3 = 0,444 y Hit@20 = 3/3
- **Y** en las etapas con reranker, Hit@20 es el del híbrido (sus 20 candidatos son los mismos)

**AC-4 — Desglose por categoría**
- **Dado** preguntas de varias categorías (leyes, Sanidad, seguridad, `empresa/`, tabiji, códigos legales, versiones)
- **Cuando** termina la medida
- **Entonces** sale, para cada etapa, cuántas preguntas de cada categoría aciertan en los 5 primeros

**AC-5 — Los resultados se guardan sin pisar otros**
- **Dado** una medida terminada
- **Cuando** se guarda
- **Entonces** queda un JSON nuevo en `rag/src/rag/evaluation/exams/results/` con la fecha, el examen, la huella del
  índice y, por etapa, sus métricas y los ids de las preguntas que fallan
- **Y** cada pregunta lleva, en cada etapa, el puesto de su fuente esperada, si acierta y los 5 pasajes que salieron,
  cada uno con su cita, si es de una fuente esperada, su nota y los primeros 200 caracteres de su texto
- **Y** ningún JSON anterior cambia

### Casos límite

**AC-6 — Busca como el agente: solo lo del cliente y sin añadidos**
- **Dado** una pregunta cuya fuente esperada es la política vigente (`cancelacion_reembolsos.md`)
- **Cuando** la búsqueda devuelve la v1 sustituida (`cancelacion_reembolsos_v1.md`)
- **Entonces** la v1 no cuenta como acierto, y el vigente que añadiría la regla del sustituido no aparece
- **Y** ningún pasaje de `empresa/interno/` sale en ninguna etapa

**AC-7 — El examen final se mide aparte**
- **Dado** la batería y el examen final
- **Cuando** ejecuto `python -m rag.evaluation --exam final_test`
- **Entonces** se miden las preguntas del examen final, no las de la batería, y el JSON lo dice

**AC-8 — `--view` enseña el examen sin buscar**
- **Dado** la batería
- **Cuando** ejecuto `python -m rag.evaluation --view`
- **Entonces** salen las preguntas con su id, su categoría y sus fuentes esperadas
- **Y** no se carga ningún modelo ni se escribe ningún resultado

**AC-9 — `--questions` mide solo algunas**
- **Dado** la batería
- **Cuando** ejecuto `python -m rag.evaluation --questions R03 R07`
- **Entonces** se miden solo esas dos preguntas, en las 5 etapas

**AC-13 — `--stages` mide solo algunas etapas**
- **Dado** la batería y un reranker ya elegido
- **Cuando** ejecuto `python -m rag.evaluation --stages hybrid_bge` (se puede juntar con `--questions` y `--exam`)
- **Entonces** solo se busca con esa etapa, y solo ella sale en la tabla y en el JSON
- **Y** si no se mide `hybrid`, el Hit@20 de una etapa con reranker sale «—» (en el JSON, null): sale de los 20 del
  híbrido, que no se han buscado
- **Y** sin `--stages` se miden las 5

### Errores

**AC-10 — Sin índice, para y dice cómo crearlo**
- **Dado** que no hay índice
- **Cuando** ejecuto `python -m rag.evaluation`
- **Entonces** sale `[ERROR] index_missing: …` con el comando `python -m rag.indexing`, sin traza, y el comando acaba
  con código 1
- **Y** no se guarda ningún resultado

**AC-11 — Un examen mal escrito para antes de buscar**
- **Dado** un examen con una fuente esperada que no está en el índice (p. ej. `reglamento_ce_261_2004.pdf#99`, un
  archivo mal escrito o un «archivo#texto» cuyo texto no está en ningún fragmento de ese archivo) o con un id repetido
- **Cuando** ejecuto `python -m rag.evaluation`
- **Entonces** para con un mensaje que nombra la pregunta y la fuente (o el id repetido)
- **Y** no se busca nada ni se guarda ningún resultado

### No funcionales

**AC-12 — La medida es determinista y no usa LLM**
- **Dado** el mismo índice y el mismo examen
- **Cuando** se mide dos veces
- **Entonces** el puesto de cada pregunta en cada etapa es idéntico (solo cambian los ms)
- **Y** no se llama a ningún LLM ni se repite ninguna pregunta

## Definición de hecho

- [x] Cada criterio cubierto por un test automático que pasa (con modelos falsos, como TRAVEL-019)
- [x] La suite entera del proyecto en verde (`uv run pytest`)
- [x] `uv run ruff check . && uv run ruff format --check . && uv run ty check` en verde
- [x] Batería (37) y examen final (14) redactados y **revisados por Mario**: cada pregunta con su categoría y su
      fuente esperada «archivo#texto», las 7 categorías con al menos 4 preguntas en la batería, y el caso de la
      cancelación dentro (B01). Tras la línea base, B21 con las fuentes ampliadas (2026-12-08)
- [x] Medida real de la batería y del examen final (la lanza Mario), guardada en `exams/results/`: las 5 etapas el
      2026-12-07 (`battery_2026-12-07_192526.json`, `final_test_2026-12-07_193113.json`, informe
      `resultados_2026-12-07_193113.md`) y, con el examen definitivo, las tres del híbrido el 2026-12-08
      (`battery_2026-12-08_074222.json`, `final_test_2026-12-08_074800.json`, informe `resultados_2026-12-08_074800.md`)
- [ ] ~~Reranker por defecto decidido con Mario con las cifras~~ → pasa a TRAVEL-022, junto con el troceo (decidido
      con Mario el 2026-12-07)
- [x] `rag/AGENTS.md`, `rag/src/rag/README.md`, `PROYECTO.md` §4 (la tabla de Hit@k y la decisión) y §9 (`rag/eval/`
      → `rag/src/rag/evaluation/`), fila 8 y línea de estado de `AGENTS.md` y fila de `docs/AGENTS.md` actualizados
      (la tabla de Hit@k de `PROYECTO.md` §4, el 2026-12-08)

**Estado del cierre (2026-12-07):** el código está hecho: 13 criterios con 17 tests (`rag/tests/test_rag_evaluation.py`),
la suite entera en verde (586) y `simplify` aplicado (sin cambiar la salida). Faltan, con Mario: la batería y el examen
final, la medida real y el reranker por defecto. Apuntado para después: `--questions` con ids que no existen deja 0
preguntas y divide entre cero; `results_path` está igual que en el agente (al paquete común si se repite otra vez).
- [x] Commits sin atribución a la IA

**Cierre (2026-12-08):** el ticket queda hecho. La línea base, con el troceo actual (índice `2e049a47a96eeddb`):

| Etapa | Batería (37) | Examen final (14) | Juntos (51) | MRR juntos | Hit@20 juntos | s/pregunta |
|---|---|---|---|---|---|---|
| BM25 (07-12) | 25 | 10 | 35 | 0,535 | 45 | 0,002 |
| denso (07-12) | 33 | 12 | 45 | 0,739 | 47 | 0,1 |
| híbrido | 32 | 12 | 44 | 0,698 | 48 | 0,09 |
| híbrido + mMiniLM | 33 | 11 | 44 | 0,704 | 48 | 1,8 |
| híbrido + bge | 31 | 12 | 43 | 0,703 | 48 | 23,5 |

Las tres del híbrido son del 08-12, con B21 corregido; BM25 y denso, del 07-12 (con B21 fallando en las dos).
Lo que se lleva TRAVEL-022:

- **Los rerankers no ganan al híbrido** y fallan sobre todo porque leen el texto sin la cabecera (B35, F04, F05, B10).
- **bge tarda 23,5 s por pregunta en CPU**: fuera para el agente. BM25 y denso salen como etapas (Mario, 2026-12-08).
- **B15, B23 y F06 no salen en ninguna etapa**: artículos por número, el comienzo del artículo en otra página y
  palabras distintas a las de la ley. Van a por ellos las etiquetas de 2000/300.
- **Las notas de los rerankers no separan aciertos de fallos** en las preguntas del tema; F06, sin documento que la
  responda, saca la más baja. El umbral de TRAVEL-021 necesita preguntas fuera de tema.
- En TRAVEL-022 se prueban el híbrido, + mMiniLM, + bge, + hs-rerank-1 y + Horizon (decidido con Mario el 2026-12-08).

Siguen apuntados para después: `--questions` con ids que no existen divide entre cero; `results_path` está igual que en
el agente (al paquete común si se repite otra vez).

## Supuestos y preguntas abiertas

**Supuestos**
- El examen usa los nombres de campo de clase en inglés: `id`, `category` (el `tipo` de clase), `question` y
  `sources` (lista de «archivo», «archivo#página» o «archivo#texto»; basta una para acertar, como `posicion` de clase).
  El examen usa **«archivo#texto» en todas las fuentes**, también en las leyes (decidido con Mario el 2026-12-07): así la
  línea base y las variantes de troceo de TRAVEL-022 se miden con el mismo examen.
- Una fuente esperada es el nombre del archivo tal como sale en el índice (como en clase); si dos archivos se llamaran
  igual, se decide en `tdd`.
- El JSON del examen va a git aunque alguna fuente sea de AESA o Exteriores: solo lleva el nombre del archivo y la
  pregunta, no su texto.
- Cada búsqueda de la medida escribe su span `rag.search` en `logs/rag/`, como cualquier búsqueda (~170 por ejecución
  de la batería).
- La medida con bge tarda ~16 s por pregunta (TRAVEL-019): ~8 min la batería entera. `--questions` sirve para no
  esperar al revisar un caso.

**Preguntas abiertas**
- Si guardar el JSON de resultados con su fecha acaba igual en text2sql, el agente y el RAG, se sube al paquete común
  `evaluation/` (guía §8.1): se decide en `tdd`, al verlo escrito.
