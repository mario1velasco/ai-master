# Análisis de la búsqueda del RAG: todas las medidas y decisiones (TRAVEL-020 → TRAVEL-022)

> **Documento vivo.** Recoge las medidas del examen de la búsqueda y lo que se ha decidido con cada una. Con cada
> medida nueva:
> - se añade una fila en la [sección 3](#3-las-medidas);
> - se añaden sus filas a las tablas de la [sección 5](#5-resultados) y sus columnas a la de la
>   [sección 6](#6-pregunta-a-pregunta);
> - se revisan las secciones 2, 7, 8 y 9;
> - cada decisión que se tome entra en la [sección 1](#1-decisiones).
>
> Empezado de nuevo el 08-12, cuando Horizon volvió a la elección (D13). Los informes de cada medida
> (`resultados_<fecha>.md`) se quedan como están: son la foto de ese momento, con su propia numeración. Este es el
> resumen de todos.
>
> Rutas relativas a `travel-agency/rag/src/rag/evaluation/exams/`. Los JSON están en `results/`; los índices de cada
> troceo, en `~/travel022-indices/` (fuera del repo).

## Índice

1. [Decisiones](#1-decisiones)
2. [Dónde vamos](#2-dónde-vamos)
3. [Las medidas](#3-las-medidas)
4. [Cómo leer los números](#4-cómo-leer-los-números)
5. [Resultados](#5-resultados)
6. [Pregunta a pregunta](#6-pregunta-a-pregunta)
7. [Lo que falla y por qué](#7-lo-que-falla-y-por-qué)
8. [Las notas de los rerankers (umbral de TRAVEL-021)](#8-las-notas-de-los-rerankers-umbral-de-travel-021)
9. [Qué toca ahora](#9-qué-toca-ahora)

---

## 1. Decisiones

En orden. «Medida» es la que la motivó o la confirmó (sección 3). «07-12» es la primera medida, que no entra en las
tablas (sección 3).

| # | Fecha | Decisión | Por qué | Medida |
|---|---|---|---|---|
| D1 | 07-12 | **Medir cinco etapas**: BM25, denso, híbrido (RRF), híbrido + mMiniLM e híbrido + bge, con la batería (37) y el examen final reservado (14) | Como `14_evaluar_rag.py` de clase: cada etapa añade una pieza | 07-12 |
| D2 | 07-12 | **Descartado juntar secciones hasta 2000 caracteres** | No está en clase ni en rag-tenerife. Solo se vuelve a mirar si los fallos son trozos que mezclan dos secciones | — |
| D3 | 08-12 | **B21 con las fuentes ampliadas** (`#excede del 8 % del precio` en la Directiva y `#excede del ocho por ciento del precio` en el RDL). El examen queda **definitivo** | Los formularios de los anexos responden igual que los artículos: era un fallo del examen, no de la búsqueda | 07-12 → M1 |
| D4 | 08-12 | **El JSON guarda lo que respondió cada etapa**: puesto, acierto y los 5 pasajes con su cita, si es esperado, su nota y el principio de su texto | Para ver si la respuesta tiene sentido y tener las notas para el umbral de TRAVEL-021 | M1 |
| D5 | 08-12 | **Fuera BM25 y denso** como etapas que se miden (siguen con `--stages bm25 dense`) | Se queda el híbrido, que los junta. Ojo: el denso fue el mejor el 07-12 (45 de 51) | 07-12 |
| D6 | 08-12 | **bge fuera para el agente** (se mide solo como referencia de calidad) | 13 veces más lento que mMiniLM (23-25 s por pregunta) y no acierta más que los rápidos | M1, M2 |
| D7 | 08-12 | **El reranker lee cabecera + texto**, como BM25 y el denso (y como en clase y rag-tenerife) | En M1 los rerankers perdían B35, F05, B10 y F04 porque su texto no dice lo que dice su cabecera | M1 |
| D8 | 08-12 | **Probar dos rerankers pequeños para la CPU: hs-rerank-1 y Horizon**. Descartados sin medir: Ettin (solo inglés), Querit, Qwen3-Reranker, jina v2 y v3, mxbai v2, nemotron, gte-multilingual y sinequa XS | Multilingües, 8192 tokens y pensados para CPU. Los descartados son lentos (de 0,5B en adelante), viejos o flojos en español | M2 |
| D9 | 08-12 | **Trocear por caracteres** con `RecursiveCharacterTextSplitter` (como rag-tenerife), **2000/300 de partida**. Cada trozo lleva en la cabecera el título y el sitio donde empieza: en las leyes, la ruta Libro · Título · Capítulo · Artículo; en Sanidad, parte · tema; en lo demás, los títulos. Las páginas no cortan, pero cada trozo guarda la primera y la última | Trozos de tamaño parecido, la mayoría de `empresa/` en un trozo, y las etiquetas van a por los artículos de ley pedidos por número (B15, B17, B23, F06) | M3 |
| D10 | 08-12 | **Dos fases**: primero el reranker y luego el troceo. Criterio: gana el que supere al otro **por 2 preguntas o más** sin bajar en MRR; con 1 de diferencia, lo más simple y rápido. El límite de tiempo era **~2 s por pregunta** (cambiado en D13) | Una pregunta de 51 es ruido | — |
| D11 | 08-12 | **Lo hecho a medida, aparte**: las etiquetas de las leyes en `markdown_laws.py`; `markdown.py` repartido en `markdown_card.py` (la ficha), `markdown_cleaning.py` (la limpieza) y `markdown.py` (el troceo) | Para poder quitar lo de las leyes si las medidas no lo justifican. No cambia ni un trozo | — |
| D12 | 08-12 | **La cabecera en el reranker se queda** | Con el mismo índice, +2 a +3 aciertos por reranker y ninguno perdido | M1 → M2 |
| D13 | 08-12 | **El límite pasa a ~5 s por pregunta: Horizon vuelve a la elección** (Mario) | Horizon es el que más acierta (48 con el troceo viejo) y 5 s por búsqueda se aceptan para el agente | M2 |
| D14 | 08-12 | **Medir otra vez 2000/300 y 1500/200 con híbrido, mMiniLM, hs y Horizon**. bge no: tarda 25 s | Para comparar los cuatro rerankers en los tres troceos. Las etapas que ya se habían medido dan **los mismos puestos** que la primera vez: el examen se puede repetir | M3, M4 |
| D15 | 08-12 | **Elegido: troceo 1500/200 + Horizon** (Mario). Resuelve P1 | Horizon gana por 2 a los demás; con el troceo viejo empata en aciertos, pero 1500/200 es más rápido (4,53 s frente a 5,05 s) y acierta B15 | M4 |

### Decisiones pendientes

| # | Qué hay que decidir | Lo que dicen las medidas | Recomendación |
|---|---|---|---|
| P2 | ¿**Etiquetar todos los artículos** que toca el trozo, no solo donde empieza? | Con Horizon y 1500/200, B15 ya acierta; de los fallos por la etiqueta solo queda F06 (sección 7.3) | Opcional: no cambia la elección de P1 |
| P3 | B03: ¿añadir como fuente la FAQ «En `business`, dos maletas facturadas de 32 kg»? | Ese trozo responde a la pregunta y cuenta como no esperado (sección 7.7). B03 acierta igual en todas las etapas: solo cambia el MRR | No tocar: el examen está cerrado (D3) y no cambia ninguna decisión |
| P4 | ¿Probar 1000/150 o 2500/375? | 1500/200 y 2000/300 empatan con Horizon (48 y 47) | No |

---

## 2. Dónde vamos

**Estado (08-12, tras M4):** medidos los tres troceos (viejo, 2000/300 y 1500/200) con los cuatro rerankers que
caben en ~5 s. **Elegido: 1500/200 + Horizon (D15).**

**Los candidatos** (51 preguntas, ordenados por aciertos y tiempo):

| Candidato | Medida | Aciertos | MRR | 1º puesto | s/pregunta | Lo que tiene a favor | Lo que tiene en contra |
|---|---|---|---|---|---|---|---|
| **1500/200 + Horizon** | M4 | **48** | 0,796 | 35 | **4,53** | El que menos falla con el más rápido de los Horizon; acierta B15 (artículo pedido por número); sus 3 fallos son B23, B24 (dudosa) y F06 | Código de troceo nuevo; Horizon no es de clase |
| Troceo viejo + cabecera + **Horizon** | M2 | **48** | **0,803** | **37** | 5,05 | El mejor MRR; sin código de troceo nuevo | Justo en el límite; falla B15 |
| 2000/300 + Horizon | M3 | 47 | 0,750 | 32 | 5,61 | — | Pasa de 5 s; peor MRR |
| Troceo viejo + cabecera + hs | M2 | 46 | 0,796 | 37 | 1,94 | 2,5 veces más rápido que Horizon | 2 aciertos menos |
| 1500/200 + hs | M4 | 46 | 0,763 | 34 | 1,76 | El más rápido de los rerankers | 2 aciertos menos |
| Troceo viejo + cabecera + mMiniLM | M2 | 46 | 0,791 | 37 | 1,80 | El de clase | 2 aciertos menos; con trozos largos cae (sección 7.4) |
| Híbrido solo | M1 | 44 | 0,698 | 30 | 0,08 | Decenas de veces más rápido | Sin nota para el umbral de TRAVEL-021 |

**Lectura:**

- **Horizon gana por 2 a todos los demás** (48 frente a 46) en el troceo viejo y en 1500/200. Con la regla de D10,
  es una mejora de verdad.
- **Entre los dos Horizon de 48 hay empate**: el mismo número de aciertos y un MRR casi igual (0,803 y 0,796).
  Fallan cosas distintas: el viejo falla B15 y 1500/200 falla B24, que es dudosa (sección 7.7).
- **El troceo no suma aciertos por sí solo.** Lo que más ha aportado es la cabecera en el reranker (M1 → M2) y, después,
  Horizon.
- **mMiniLM depende del troceo**: 46 con el viejo, 42 con 2000/300 y 44 con 1500/200. hs se queda en 46 en los tres.

**Recomendación: 1500/200 + Horizon.**

1. Con empate, D10 pide lo más rápido: 4,53 s frente a 5,05 s, y el viejo está justo en el límite.
2. Acierta B15, una pregunta de las que hará el agente («¿qué dice el artículo 7?»). El fallo que tiene de más, B24,
   es dudoso: los 5 pasajes que da son de vacunas de la guía de Sanidad.
3. El troceo nuevo ya está hecho y probado (TRAVEL-022).

Lo que se pierde: lo de clase. El troceo viejo es el de TRAVEL-017, y mMiniLM es el reranker de clase. Si prefieres
quedarte más cerca de clase, la alternativa es **troceo viejo + Horizon**, con los mismos aciertos.

---

## 3. Las medidas

| Medida | Cuándo | Qué cambia | Índice (huella, trozos) | El reranker lee | Etapas | JSON (`results/`) | Informe |
|---|---|---|---|---|---|---|---|
| **M1** | 08-12 07:48 | Línea base: B21 corregido (D3), JSON con las respuestas (D4) | `2e049a47a96eeddb`, 968 (secciones y páginas, TRAVEL-017) | el texto | híbrido, + mMiniLM, + bge | `battery_2026-12-08_074222`, `final_test_2026-12-08_074800` | `resultados_2026-12-08_074800.md` |
| **M2** | 08-12 15:07 | **Solo la cabecera en el reranker** (D7), con el mismo índice: faltó copiar el nuevo | el mismo | cabecera + texto | híbrido, + mMiniLM, + bge, + hs, + Horizon | `battery_2026-12-08_145938`, `final_test_2026-12-08_150730` (`"chunking": null`) | `resultados_2026-12-08_154603.md` |
| **M3** | 08-12 18:45 | **Troceo 2000/300** con etiquetas (D9) | `09283195c181b413`, 754 (540 + 214 de tabiji) | cabecera + texto | híbrido, + mMiniLM, + hs, + Horizon | `battery_2026-12-08_184249`, `final_test_2026-12-08_184527` | este documento |
| **M4** | 08-12 18:52 | **Troceo 1500/200** | `0c0a1813be873f30`, 944 (730 + 214) | cabecera + texto | híbrido, + mMiniLM, + hs, + Horizon | `battery_2026-12-08_185043`, `final_test_2026-12-08_185256` | este documento |

**Medidas que no entran en las tablas:**

| Cuándo | Qué fue | JSON (`results/`) | Por qué no entra |
|---|---|---|---|
| 07-12 19:31 | Primera línea base, con B21 con la fuente vieja y las cinco etapas de D1 | `battery_2026-12-07_192526`, `final_test_2026-12-07_193113` | Da 1 acierto menos en cada etapa por B21. Es la única con BM25 y denso: 35 y **45** de 51 |
| 08-12 14:39 | Prueba de 4 preguntas para ver que cargan hs y Horizon | `battery_2026-12-08_143841`, `final_test_2026-12-08_143912` | 4 preguntas |
| 08-12 15:46 | 2000/300 con las cinco etapas | `battery_2026-12-08_153718`, `final_test_2026-12-08_154603` | M3 la repite con los mismos puestos. Es la única con **bge en 2000/300: 48 de 51 a 25,4 s** (fallos B15, B24 y F06) |
| 08-12 16:27 | 1500/200 con híbrido, mMiniLM y hs | `battery_2026-12-08_162605`, `final_test_2026-12-08_162709` | M4 la repite con los mismos puestos y añade Horizon |

---

## 4. Cómo leer los números

- **Hit@5 (aciertos):** la fuente esperada está entre los 5 pasajes que recibiría el agente.
- **MRR:** lo arriba que sale (1/puesto, 0 si no está en los 5), de media. 1 = siempre la primera.
- **1º puesto:** en cuántas preguntas sale primera.
- **Hit@20:** está entre los 20 candidatos que reordena el reranker. Es igual en todas las etapas de una medida
  (los rerankers reordenan los 20 del híbrido) y solo lo cambia el troceo. Si una pregunta falla aquí, ningún
  reranker la arregla.
- **s/pregunta:** media de lo que tarda cada búsqueda en CPU (i7-9750H). El límite para el agente es **~5 s** (D13).
  Varía un poco entre medidas (hs: 2,09 s y 2,17 s en las dos de 2000/300).

**Regla para decidir (D10):** se suman la batería y el examen final (51 preguntas). **1 pregunta de diferencia es
ruido; 2 o más es una mejora de verdad.** Con empate, lo más simple y rápido.

**Las notas** (los JSON y la sección 8) solo sirven para ordenar los pasajes de una misma pregunta; cada etapa usa
una escala:

| Etapa | Qué es la nota | Escala |
|---|---|---|
| Híbrido | La fusión RRF: 1/(60 + puesto) en BM25 más lo mismo en el denso | De 0 a 2/61 ≈ 0,0328. Solo dice en qué puesto quedó en cada rama |
| mMiniLM | La salida del modelo sin pasar a probabilidad | Sin tope: positiva, «parece que responde»; negativa, «parece que no». −0,6 equivale a un 35 % |
| bge, hs y Horizon | Una probabilidad | De 0 a 1 |

---

## 5. Resultados

### 5.1 Todas las medidas (51 preguntas)

| Medida | Etapa | Hit@5 (51) | MRR | 1º puesto | Hit@20 | s/pregunta | Fallos |
|---|---|---|---|---|---|---|---|
| M1 | híbrido | 44 | 0,698 | 30 | 48 | 0,08 | B15 B17 B23 B24 B30 F06 F11 |
| M1 | + mMiniLM | 44 | 0,704 | 31 | 48 | 1,76 | B01 B15 B23 B35 F04 F05 F06 |
| M1 | + bge | 43 | 0,703 | 31 | 48 | 22,8 | B01 B10 B15 B23 B24 B35 F04 F06 |
| M2 | híbrido | 44 | 0,698 | 30 | 48 | 0,09 | B15 B17 B23 B24 B30 F06 F11 |
| M2 | + mMiniLM | 46 | 0,791 | 37 | 48 | 1,80 | B01 B15 B23 F04 F06 |
| M2 | + bge | 46 | 0,812 | 38 | 48 | 23,6 | B01 B15 B23 F04 F06 |
| M2 | + hs-rerank-1 | 46 | 0,796 | 37 | 48 | 1,94 | B15 B23 B24 F04 F06 |
| M2 | + Horizon | 48 | 0,803 | 37 | 48 | 5,05 | B15 B23 F06 |
| M3 | híbrido | 44 | 0,621 | 24 | 49 | 0,08 | B15 B17 B23 B30 F06 F07 F11 |
| M3 | + mMiniLM | 42 | 0,675 | 29 | 49 | 1,85 | B06 B07 B15 B19 B23 B24 B32 F04 F06 |
| M3 | + hs-rerank-1 | 46 | 0,766 | 35 | 49 | 2,17 | B15 B23 B24 F04 F06 |
| M3 | + Horizon | 47 | 0,750 | 32 | 49 | 5,61 | B15 B23 B24 F06 |
| M4 | híbrido | 42 | 0,694 | 31 | 49 | 0,08 | B15 B17 B20 B23 B30 B31 F06 F07 F11 |
| M4 | + mMiniLM | 44 | 0,713 | 31 | 49 | 1,79 | B06 B07 B15 B23 B24 F04 F06 |
| M4 | + hs-rerank-1 | 46 | 0,763 | 34 | 49 | 1,76 | B20 B23 B24 F04 F06 |
| M4 | + Horizon | 48 | 0,796 | 35 | 49 | 4,53 | B23 B24 F06 |

**Lo que se ve:**

- **El híbrido** está entre 42 y 44 en todas las medidas. El troceo le cambia el MRR: 0,698 con el viejo, 0,621 con
  2000/300 y 0,694 con 1500/200.
- **La cabecera** (M1 → M2) sube a todos los rerankers sin cambiar nada más.
- **Horizon es el que más acierta en los tres troceos** (48, 47 y 48), y el único que acierta F04 (la política
  antigua) en todos.
- **Cuanto más cortos los trozos, más rápidos los rerankers**: Horizon tarda 5,61 s con 2000/300 y 4,53 s con
  1500/200; hs, 2,17 s y 1,76 s.
- **Hit@20** pasa de 48 a 49 con el troceo nuevo: entra B23 (M3) o B15 (M4).

### 5.2 Por examen

| Medida | Etapa | Batería (37) | MRR batería | Final (14) | MRR final |
|---|---|---|---|---|---|
| M1 | híbrido | 32 | 0,687 | 12 | 0,726 |
| M1 | + mMiniLM | 33 | 0,700 | 11 | 0,714 |
| M1 | + bge | 31 | 0,676 | 12 | 0,774 |
| M2 | híbrido | 32 | 0,687 | 12 | 0,726 |
| M2 | + mMiniLM | 34 | 0,766 | 12 | 0,857 |
| M2 | + bge | 34 | 0,808 | 12 | 0,821 |
| M2 | + hs-rerank-1 | 34 | 0,800 | 12 | 0,786 |
| M2 | + Horizon | 35 | 0,790 | 13 | 0,839 |
| M3 | híbrido | 33 | 0,594 | 11 | 0,693 |
| M3 | + mMiniLM | 30 | 0,637 | 12 | 0,774 |
| M3 | + hs-rerank-1 | 34 | 0,732 | 12 | 0,857 |
| M3 | + Horizon | 34 | 0,701 | 13 | 0,881 |
| M4 | híbrido | 31 | 0,681 | 11 | 0,729 |
| M4 | + mMiniLM | 32 | 0,690 | 12 | 0,774 |
| M4 | + hs-rerank-1 | 34 | 0,741 | 12 | 0,821 |
| M4 | + Horizon | 35 | 0,791 | 13 | 0,810 |

El examen final cuenta lo mismo que la batería: las diferencias entre etapas son de 1 o 2 preguntas en cada uno.
Horizon es el mejor o empata en los dos.

### 5.3 Por categoría (Hit@5, los dos exámenes juntos)

| Medida | Etapa | empresa (12) | versiones (5) | codigos (5) | leyes (9) | sanidad (6) | seguridad (8) | tabiji (6) |
|---|---|---|---|---|---|---|---|---|
| M1 | híbrido | 12 | 5 | 3 | 7 | 5 | 6 | 6 |
| M1 | + mMiniLM | 11 | 4 | 3 | 7 | 6 | 8 | 5 |
| M1 | + bge | 11 | 3 | 4 | 7 | 5 | 8 | 5 |
| M2 | híbrido | 12 | 5 | 3 | 7 | 5 | 6 | 6 |
| M2 | + mMiniLM | 11 | 4 | 4 | 7 | 6 | 8 | 6 |
| M2 | + bge | 11 | 4 | 4 | 7 | 6 | 8 | 6 |
| M2 | + hs-rerank-1 | 12 | 4 | 4 | 7 | 5 | 8 | 6 |
| M2 | + Horizon | 12 | 5 | 4 | 7 | 6 | 8 | 6 |
| M3 | híbrido | 12 | 5 | 3 | 6 | 6 | 6 | 6 |
| M3 | + mMiniLM | 10 | 4 | 4 | 6 | 5 | 7 | 6 |
| M3 | + hs-rerank-1 | 12 | 4 | 4 | 7 | 5 | 8 | 6 |
| M3 | + Horizon | 12 | 5 | 4 | 7 | 5 | 8 | 6 |
| M4 | híbrido | 12 | 5 | 3 | 5 | 6 | 5 | 6 |
| M4 | + mMiniLM | 10 | 4 | 4 | 7 | 5 | 8 | 6 |
| M4 | + hs-rerank-1 | 12 | 4 | 5 | 6 | 5 | 8 | 6 |
| M4 | + Horizon | 12 | 5 | 5 | 7 | 5 | 8 | 6 |

**Lo que se ve:**

- **empresa:** mMiniLM pierde B06 y B07 en cuanto los trozos son largos (M3 y M4). Los demás no fallan ninguna desde
  M2.
- **versiones:** F04 (la política antigua) solo la aciertan Horizon (en los tres troceos) y bge con 2000/300.
- **codigos:** B15 solo sale con 1500/200, con hs y con Horizon (sección 7.3).
- **leyes:** 7 de 9 con Horizon en los tres troceos. Fallan B23 y F06 (sección 7.8).
- **sanidad:** con el troceo nuevo, todos los rerankers fallan B24, que es dudosa (sección 7.7).
- **seguridad:** los documentos de EASA en inglés (B30, F11) los falla el híbrido en todas las medidas y los
  arreglan todos los rerankers.
- **tabiji:** desde M2 (con la cabecera) ya no se confunde Barcelona con Madrid.

---

## 6. Pregunta a pregunta

Puesto de la primera fuente esperada. ❌ = fuera de los 5: en el híbrido se ve el puesto hasta el 20, y «—» es fuera
de los 20; en los rerankers solo se guardan 5. En **negrita**, las preguntas que fallan en alguna columna. M2 híbrido
es igual que M1 híbrido (el mismo índice); los puestos de bge están en los JSON.

| Id | Cat. | Pregunta | M1 híbr. | M2 mMiniLM | M2 hs | M2 Horizon | M3 híbr. | M3 mMiniLM | M3 hs | M3 Horizon | M4 híbr. | M4 mMiniLM | M4 hs | M4 Horizon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **B01** | empresa | ¿Cuánto me devuelven si cancelo el viaje 20 días antes de salir? | 1º | ❌ — | 3º | 5º | 5º | 2º | 3º | 3º | 3º | 1º | 2º | 2º |
| B02 | empresa | Se me ha perdido la maleta en el aeropuerto, ¿qué hago antes de irme de allí? | 1º | 1º | 1º | 1º | 1º | 2º | 2º | 1º | 1º | 1º | 1º | 1º |
| B03 | empresa | ¿Cuántas maletas puedo facturar si viajo en business y cuánto pueden pesar? | 2º | 2º | 2º | 2º | 2º | 2º | 2º | 2º | 1º | 2º | 1º | 1º |
| B04 | empresa | ¿Puedo pagar el paquete en tres veces? | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 1º | 2º | 1º | 1º |
| B05 | empresa | ¿Puede viajar mi perro conmigo en la cabina del avión? | 1º | 1º | 1º | 1º | 1º | 3º | 1º | 1º | 1º | 1º | 1º | 1º |
| **B06** | empresa | Estoy embarazada de 30 semanas, ¿puedo volar? | 1º | 2º | 1º | 1º | 1º | ❌ — | 1º | 1º | 1º | ❌ — | 1º | 1º |
| **B07** | empresa | Un volcán ha cerrado el aeropuerto y no puedo volver del viaje combinado, ¿quién me paga el hotel? | 1º | 1º | 1º | 1º | 3º | ❌ — | 3º | 1º | 1º | ❌ — | 4º | 1º |
| B08 | empresa | Me ha llegado un correo de Viajes Nimbo que me pide el código de seguridad de la tarjeta, ¿es normal? | 1º | 1º | 1º | 1º | 1º | 4º | 1º | 5º | 1º | 1º | 1º | 1º |
| B09 | empresa | ¿Los paquetes a Lisboa en julio incluyen el traslado del aeropuerto al hotel? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| B10 | versiones | Cancelé un paquete en enero de 2025 con 40 días de antelación, ¿qué penalización tenía? | 2º | 1º | 2º | 3º | 2º | 1º | 1º | 1º | 1º | 1º | 2º | 1º |
| B11 | versiones | ¿En cuántos días me devolvéis el dinero si cancelo? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| B12 | versiones | Con la política de cancelación anterior, ¿cuánto cobrabais de gestión al cancelar un solo vuelo? | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 3º | 1º | 1º | 2º |
| B13 | versiones | ¿Desde cuándo está en vigor la política de cancelación actual y a qué documento sustituye? | 2º | 1º | 1º | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 1º |
| B14 | codigos | ¿Qué cubre el VIA-SEG-01 si cancelo el viaje por una enfermedad grave? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| **B15** | codigos | ¿Qué dice el artículo 7 del Reglamento (CE) 261/2004? | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ 20º | ❌ — | 4º | 5º |
| B16 | codigos | ¿Qué asistencia da el Reglamento (CE) 1107/2006 a las personas con movilidad reducida? | 1º | 1º | 1º | 1º | 4º | 3º | 2º | 2º | 2º | 2º | 1º | 1º |
| **B17** | codigos | ¿Qué regula el artículo 160 del Real Decreto Legislativo 1/2007? | ❌ 17º | 1º | 1º | 1º | ❌ 17º | 1º | 2º | 1º | ❌ 13º | 2º | 2º | 1º |
| B18 | leyes | Mi vuelo de Madrid a Nueva York llegó con 5 horas de retraso, ¿cuánto me tienen que pagar? | 3º | 3º | 2º | 2º | 2º | 1º | 3º | 2º | 2º | 3º | 2º | 2º |
| **B19** | leyes | ¿Qué me tiene que dar la aerolínea mientras espero un vuelo con mucho retraso? | 1º | 1º | 1º | 1º | 1º | ❌ — | 4º | 2º | 2º | 3º | 4º | 3º |
| **B20** | leyes | Si cancelo un viaje combinado por un huracán en el destino, ¿en cuántos días me devuelven el dinero? | 4º | 4º | 5º | 5º | 4º | 2º | 4º | 4º | ❌ 7º | 5º | ❌ — | 2º |
| B21 | leyes | Después de contratar el viaje combinado me suben el precio, ¿pueden hacerlo? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 2º | 1º |
| B22 | leyes | Mi maleta llegó rota, ¿qué plazo tengo para reclamar a la aerolínea? | 2º | 3º | 3º | 3º | 4º | 3º | 3º | 3º | 2º | 2º | 3º | 2º |
| **B23** | leyes | Reservé por internet un hotel para unas fechas concretas, ¿tengo 14 días para echarme atrás? | ❌ — | ❌ — | ❌ — | ❌ — | ❌ 18º | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — |
| **B24** | sanidad | ¿Qué vacunas necesito antes de viajar? | ❌ 6º | 4º | ❌ — | 3º | 4º | ❌ — | ❌ — | ❌ — | 3º | ❌ — | ❌ — | ❌ — |
| B25 | sanidad | ¿Cuánto tiempo protege la vacuna de la fiebre amarilla? | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| B26 | sanidad | Tengo diarrea durante el viaje, ¿qué hago para no deshidratarme? | 2º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| B27 | sanidad | ¿Qué repelente de mosquitos debo usar? | 1º | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 2º | 1º | 1º |
| B28 | seguridad | ¿Cuánto líquido puedo llevar en el equipaje de mano? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 2º | 2º |
| B29 | seguridad | ¿Puedo meter el cigarrillo electrónico en la maleta facturada? | 3º | 2º | 1º | 2º | 2º | 1º | 1º | 2º | 2º | 3º | 1º | 2º |
| **B30** | seguridad | ¿Puedo llevar mi patinete eléctrico tipo hoverboard en el avión? | ❌ 14º | 3º | 1º | 1º | ❌ 16º | 2º | 1º | 1º | ❌ 16º | 1º | 1º | 1º |
| **B31** | seguridad | ¿Dónde hay que tener más cuidado con los carteristas en Lisboa? | 4º | 1º | 4º | 3º | 4º | 1º | 4º | 3º | ❌ 6º | 1º | 3º | 4º |
| **B32** | seguridad | ¿Puedo tomarme una cerveza en la calle en Estados Unidos? | 1º | 1º | 1º | 1º | 2º | ❌ — | 1º | 2º | 1º | 1º | 1º | 1º |
| B33 | seguridad | ¿Me vale el DNI para viajar a Londres? | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 2º | 1º | 1º | 1º | 1º |
| B34 | tabiji | ¿Cuánto debería costar el taxi del aeropuerto de Fiumicino al centro de Roma? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| B35 | tabiji | En Barcelona un desconocido me dice que me ha caído una caca de pájaro en la chaqueta, ¿es un timo? | 4º | 3º | 1º | 1º | 5º | 3º | 1º | 1º | 5º | 3º | 1º | 1º |
| B36 | tabiji | ¿A qué número llamo si necesito a la policía en Alemania? | 2º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 2º | 1º | 1º | 1º |
| B37 | tabiji | En Oporto me ofrecen un tour en tuk-tuk por la ciudad, ¿me pueden timar? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| F01 | empresa | Soy cliente oro y quiero cancelar mi viaje, que sale pasado mañana, ¿me cobráis algo? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 2º | 1º | 1º |
| F02 | empresa | ¿En qué idiomas me podéis atender? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 3º | 1º | 1º |
| F03 | empresa | Si Viajes Nimbo quiebra y solo había comprado un vuelo, ¿me cubre la garantía? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| **F04** | versiones | En noviembre de 2024 cancelé un paquete 10 días antes de salir, ¿cuánto perdí? | 3º | ❌ — | ❌ — | 4º | 5º | ❌ — | ❌ — | 3º | 5º | ❌ — | ❌ — | 3º |
| F05 | codigos | Según POL-CAM-01, ¿puedo cambiar el nombre del viajero en un paquete? | 2º | 1º | 2º | 2º | 1º | 2º | 1º | 1º | 1º | 1º | 1º | 2º |
| **F06** | leyes | Me han dejado en tierra por overbooking, ¿qué dice la ley? | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — | ❌ — |
| **F07** | leyes | ¿Cuánto tiempo tengo para reclamar por un viaje combinado que salió mal? | 3º | 1º | 1º | 1º | ❌ 11º | 1º | 1º | 1º | ❌ 13º | 1º | 1º | 2º |
| F08 | leyes | ¿Qué anticipo da la aerolínea a la familia si un pasajero muere en un accidente? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| F09 | sanidad | ¿Qué tengo que llevar en el botiquín de viaje? | 1º | 1º | 1º | 1º | 1º | 3º | 1º | 1º | 1º | 1º | 1º | 1º |
| F10 | sanidad | Si ya tengo la tarjeta sanitaria europea, ¿estoy obligado a tener seguro de viaje? | 1º | 1º | 1º | 1º | 2º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| **F11** | seguridad | ¿Puedo usar la silla de coche del bebé dentro del avión? | ❌ 17º | 1º | 2º | 1º | ❌ 18º | 1º | 1º | 1º | ❌ 17º | 1º | 2º | 1º |
| F12 | seguridad | En Italia, ¿hay que validar el billete del autobús? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| F13 | tabiji | ¿Cuánto cuesta de verdad la entrada a la librería Lello de Oporto? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |
| F14 | tabiji | En Battery Park me quieren vender entradas para la Estatua de la Libertad, ¿me fío? | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º | 1º |

---

## 7. Lo que falla y por qué

Agrupado por la causa. Entre paréntesis, las medidas en las que pasa.

### 7.1 El reranker no veía la cabecera (M1) → arreglado con D7

| Id | Qué pasaba | Desde M2 |
|---|---|---|
| B35 timo en Barcelona | El texto no dice «Barcelona» y el de Madrid dice «Puerta del Sol»: los rerankers ponían Madrid | Acierta con todos (hs y Horizon, 1º) |
| F05 POL-CAM-01 | El pasaje bueno no dice el código en su texto; otro sí | Acierta con todos |
| B10 política antigua (bge) | La tabla no dice «versión anterior» | Acierta con todos |
| F04 política antigua | Igual | Sigue fallando con mMiniLM y hs: la tabla no dice «2024» ni «anterior» en su texto. **Horizon la acierta en los tres troceos** (4º en M2, 3º en M3 y M4) |

### 7.2 Hay que hacer una cuenta (B01)

«¿Cuánto me devuelven si cancelo 20 días antes?»: «20 días» no está escrito; hay que ver que 20 cae en «de 30 a
15 días». mMiniLM y bge fallaban con el troceo viejo (M1 y M2). hs y Horizon la aciertan en todos los troceos, y con
2000/300 y 1500/200 la aciertan todos: la tabla entera va en un trozo con su encabezado.

### 7.3 La etiqueta es la del sitio donde empieza el trozo (B15, F06, B19)

La etiqueta de un trozo es la del sitio donde **empieza**. Si un artículo empieza a mitad de un trozo, ese trozo
lleva el nombre del artículo anterior, y el principio del artículo bueno queda «escondido».

| Id | El principio del artículo bueno está en el trozo… | Qué hacen los rerankers |
|---|---|---|
| B15 «¿qué dice el artículo 7 del Reglamento 261?» | «art. 6 · págs. 4–5» (M3) o «art. 5 · págs. 4–5» (M4) | Ponen 1º el trozo «art. 7 · pág. 5», con nota 0,998: es la continuación del artículo (los apartados 2 y 3), sin las cuantías. **En M4 aciertan hs (4º) y Horizon (5º)**, con el trozo «art. 5» |
| F06 overbooking | «art. 3 · págs. 3–4»: el art. 4 «Denegación de embarque» empieza a mitad del trozo | Nadie lo encuentra en ninguna medida. Además, «overbooking» no está en ningún documento |
| B19 «¿qué me dan mientras espero?» | «art. 8 · pág. 5»: dentro está el art. 9, «Derecho a atención» (M3) | Aciertan igual, con el documento de la empresa; solo mMiniLM falla en M3 |

El arreglo posible (P2) es que la etiqueta diga **todos los artículos que toca el trozo**: «Artículo 6. Retraso ·
Artículo 7. Derecho a compensación». Con Horizon y 1500/200, solo ayudaría a F06.

### 7.4 mMiniLM con trozos largos (B06, B07, B19, B32, B24)

| Id | M2 (viejo) | M3 (2000) | M4 (1500) |
|---|---|---|---|
| B06 embarazada de 30 semanas | 2º | ❌ | ❌ |
| B07 volcán, ¿quién paga el hotel? | 1º | ❌ | ❌ |
| B19 retraso, ¿qué me dan? | 1º | ❌ | 3º |
| B32 cerveza en la calle en EE. UU. | 1º | ❌ | 1º |
| B24 ¿qué vacunas necesito? | 4º | ❌ | ❌ |

No es el corte a 512 tokens: en M3, la respuesta estaba entre el token 223 y el 359. mMiniLM se entrenó con pasajes
cortos (MS MARCO). Cuando el trozo trae el documento entero, o varios temas, pone 1º algo que no tiene que ver, con
nota negativa: en B06, un timo de taxis en Málaga (−2,44). hs y Horizon leen hasta 8192 tokens y no fallan estas
preguntas, salvo B24 (7.7).

### 7.5 El híbrido con documentos en inglés (B30, F11)

«Patinete tipo hoverboard» frente a «hoverboards» y «silla de coche del bebé» frente a «child seats» (EASA, en
inglés). BM25 no los casa y el RRF castiga lo que solo encuentra el denso: el híbrido los deja en los puestos 14-18
en todas las medidas. **Todos los rerankers los suben a 1º-3º.**

### 7.6 El híbrido con trozos más grandes (MRR, F07, B20, B31)

- **M3:** el híbrido acierta lo mismo (44), pero el MRR baja de 0,698 a 0,621. Un trozo de 2000 caracteres junta
  varias secciones (B01 recibe primero un trozo de la FAQ con varias preguntas seguidas), y la respuesta compite con
  más texto que no es suyo.
- **M4:** el MRR vuelve a 0,694, pero el híbrido pierde B20 (7º), B31 (6º) y F07 (13º): se quedan justo fuera de
  los 5. Horizon las recupera las tres (2º, 4º y 2º).

### 7.7 Fallos dudosos (B24, B20, B03)

- **B24 «¿Qué vacunas necesito antes de viajar?»**
  - Fuentes esperadas: `salud_seguridad_destino.md` («no se exige ninguna vacuna») y la guía de Sanidad («visita lo
    antes posible un Centro de Vacunación Internacional»).
  - Con el troceo nuevo, todos los rerankers ponen arriba las secciones de vacunas de la guía de Sanidad. Horizon en
    M4 da 5 pasajes de la guía («Preparando el viaje», fiebre amarilla, cólera…), con notas de 0,94 a 0,99, que
    responden a la pregunta.
  - Se dejó así en TRAVEL-020 porque la pregunta es muy general. Es el único fallo de 1500/200 + Horizon que no tiene
    el troceo viejo + Horizon.
- **B20 «Si cancelo un viaje combinado por un huracán, ¿en cuántos días me devuelven el dinero?»**
  - Fuentes esperadas: la Directiva y el RDL («en un plazo no superior a catorce días»).
  - hs falla en M4: pone 1º la información precontractual y 2º la política de cancelación de la agencia, que responde
    «7 días» (la agencia devuelve antes de lo que pide la ley).
  - Horizon en M4 también pone 1º la política de la agencia (0,994), pero 2º el art. 160 del RDL (0,966): acierta.
- **B03 «¿Cuántas maletas puedo facturar si viajo en business?»**
  - Fuente esperada: `equipaje.md` («2 maletas de 32 kg por tramo»).
  - El trozo de la FAQ «Cancelaciones y cambios › ¿Puedo cambiar de destino?» también lo responde: más abajo, en su
    parte de equipaje, dice «En `business`, dos maletas facturadas de 32 kg». Cuenta como no esperado.
  - No cambia ningún acierto: B03 acierta en todas las etapas. Con mMiniLM en M4 ese trozo sale 1º (nota 1,33) y la
    fuente esperada 2º, así que solo baja el MRR. Ver P3.

### 7.8 Lo que no encuentra nadie (B23, F06)

- **B23 «¿Tengo 14 días para echarme atrás?»** (hotel por internet)
  - La respuesta es la letra l) de las excepciones al desistimiento (art. 103 del RDL).
  - Solo salió con bge en 2000/300 (4º, en la medida de las 15:46).
  - Con 2000/300 entra en los 20 candidatos (híbrido 18º); con 1500/200 y el troceo viejo, no.
  - Lo que sale arriba son textos sobre desistimiento, reembolsos o plazos. Horizon les da notas bajas (0,21-0,43):
    «sabe» que ninguno responde.
- **F06 overbooking:** nadie la encuentra en ninguna medida (7.3).

---

## 8. Las notas de los rerankers (umbral de TRAVEL-021)

El umbral de TRAVEL-021 («si la mejor nota no llega, no se le pasan pasajes al agente») iría sobre la **nota del
primer pasaje**. F06 es la única pregunta sin documento que la responda: el umbral tendría que cortarla sin cortar
aciertos.

| Medida | Reranker | Nota del 1º al acertar (mediana) | Acierto con la nota más baja | F06 | La más baja de todas |
|---|---|---|---|---|---|
| M1 | mMiniLM | 3,03 | −3,25 (B07) | −4,28 | F06 |
| M1 | bge | 0,931 | 0,085 (F11) | 0,0035 | F06 |
| M2 | mMiniLM | 3,98 | −2,95 (B07) | −4,11 | F06 |
| M2 | bge | 0,976 | 0,0098 (B35) | 0,0041 | F06 |
| M2 | hs | 0,993 | 0,0086 (B35) | 0,103 | **B35, que acierta** |
| M2 | Horizon | 0,986 | 0,143 (B35) | 0,180 | **B35, que acierta** |
| M3 | mMiniLM | 3,09 | −1,20 (B02) | −4,20 | F06 |
| M3 | hs | 0,972 | 0,0086 (B35) | 0,118 | **B35, que acierta** |
| M3 | Horizon | 0,947 | 0,143 (B35) | 0,202 | **B35, que acierta** |
| M4 | mMiniLM | 3,37 | −2,24 (B32) | −5,07 | F06 |
| M4 | hs | 0,981 | 0,0086 (B35) | 0,128 | **B35, que acierta** |
| M4 | Horizon | 0,979 | 0,143 (B35) | 0,273 | **B35, que acierta** |

**Lo que dice:**

- **mMiniLM y bge separan F06 en todas las medidas**: es siempre la nota más baja, con margen (con mMiniLM, entre
  1,0 y 3,0 puntos por debajo del acierto más bajo).
- **hs y Horizon, no.** B35 (el timo de Barcelona, un pasaje de tabiji en inglés) acierta 1º con la nota más baja de
  todas: 0,143 con Horizon, por debajo de F06 (0,18-0,27). Un umbral que cortara F06 cortaría B35. Es el mismo
  pasaje en todos los troceos (los de tabiji no cambian), por eso su nota no se mueve.
- **Con Horizon, este es el problema que tendrá TRAVEL-021.** El umbral tendrá que mirar algo más que la nota del
  primero (por ejemplo, la del híbrido o la distancia del denso), o aceptar que corte algún acierto en inglés. Hay
  que verlo con las preguntas fuera de tema de TRAVEL-021.
- **B23 sale con nota baja con Horizon (0,43 en M4)**: ahí un umbral sí ayudaría, porque ninguno de sus pasajes
  responde.
- **Los fallos con nota alta** (B15 en M2-M3, B24, B20 con hs, de 0,99 en adelante) son pasajes del tema correcto,
  que el umbral no debe tocar.

---

## 9. Qué toca ahora

1. ✅ **Elegido 1500/200 + Horizon** (D15).
2. ✅ **Cerrar TRAVEL-022** (08-12; faltan los commits):
   - poner 1500/200 por defecto (`CHUNK_SIZE` y `CHUNK_OVERLAP` de `rag/src/rag/chunking/common.py`) y Horizon como
     reranker por defecto de `rag.search()`;
   - dejar en `rag/index/` el índice de 1500/200 (es el que hay ahora);
   - actualizar el ticket, `PROYECTO.md` §4 y los `AGENTS.md`;
   - los commits, con tu OK.
3. **P2 (opcional):** etiquetar todos los artículos del trozo y medir 1500/200 otra vez. Solo podría arreglar F06.

Para volver a medir cualquier troceo guardado, basta con copiar su carpeta de `~/travel022-indices/` a `rag/index/`
y comprobar `"chunks"` en `rag/index/info.json`:

| Troceo | Carpeta | `"chunks"` |
|---|---|---|
| Viejo (TRAVEL-017/020) | `index_travel020` | 968 |
| 2000/300 | `index_2000_300` | 754 |
| 1500/200 | `index_1500_200` | 944 |
