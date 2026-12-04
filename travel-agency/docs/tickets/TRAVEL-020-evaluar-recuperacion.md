# TRAVEL-020 · Evaluar la recuperación del RAG (Hit@k por etapa)

> **Nombres en el código, en inglés.** Solo los comentarios, la documentación y el texto que lee el modelo van en
> castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`rag/`, `evaluation/`) |
| Estado | **Borrador: solo la idea principal** (2026-12-04). Se planifica con `plan-ticket` al llegar |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, evaluación |

## Idea principal

Medir si `rag.search()` encuentra el pasaje correcto antes de dárselo al agente (`PROYECTO.md` §9, nivel «RAG»):

- Un examen de preguntas con su documento y página o sección esperados (leyes, Sanidad, HTML, `empresa/`, tabiji),
  con casos difíciles: códigos legales («artículo 7 del 261/2004»), versión derogada, pregunta sin respuesta en el
  corpus (abstención).
- **Hit@k y MRR por etapa**: BM25, denso, híbrido (RRF) e híbrido + reranker, como la tabla de la solución del
  tema 5 (sesión 3) y el Hit@k por página de `Ejercicios/rag-tenerife/`.
- Lo común de medir sale del paquete `evaluation/` (TRAVEL-012), como pide la guía de evaluación §8.1.
- Con las cifras se ajustan los presupuestos de TRAVEL-019 (top-k, candidatos al reranker) y el tamaño de los
  fragmentos de TRAVEL-017 (320 palabras).

## Para decidir al llegar

- Cuántas preguntas, cuáles en batería y cuáles en examen final reservado.
- Qué se considera acierto en un documento sin páginas (sección) y en un fragmento partido en «(2)».

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; tema 5 `03-recuper-info-2/Solución ejercicio propuesto.ipynb`
(`evaluate_ranker`, Hit@3, MRR@3), `06-Const-evaluacion/`; `Ejercicios/rag-tenerife/`; tema 9 S1;
`docs/guia-evaluacion-estrategias-agente.md` §8.1; `evaluation/` (TRAVEL-012).
