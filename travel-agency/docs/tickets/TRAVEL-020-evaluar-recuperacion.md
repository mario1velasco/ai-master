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

## Casos ya conocidos (de la muestra del cierre de TRAVEL-019, 2026-12-06)

- **«¿Cuánto me devuelven si cancelo el viaje 20 días antes de salir?»**, con la política vigente
  (`cancelacion_reembolsos.md`, POL-CAN-2025-02). Pasajes buenos: `cancelacion_reembolsos.md · Cancelación de un
  paquete` (la tabla de penalizaciones por días) y la FAQ `preguntas_frecuentes.md · Cancelaciones y cambios › ¿Cuánto
  me cuesta cancelar un paquete?`. La híbrida los tiene en su top-20 (FAQ 1ª, tabla 9ª, «Plazo y forma del reembolso»
  4ª), pero **los dos rerankers los echan del top-5**: mMiniLM sube «Cambio de fecha» (14º → 1º) y «¿Puedo pagar a
  plazos?» (16º → 2º), con todas las notas bajas o negativas; bge-reranker-v2-m3 lo hace mejor (sube «Plazo y forma
  del reembolso» y la información precontractual) pero también deja fuera la tabla y la FAQ. Hipótesis: la respuesta
  está en una tabla Markdown. Sale además la v1 sustituida (por significado, 2ª y 3ª), con su aviso.
- **El vigente añadido es su «Cabecera»**: la regla de `12_buscar.py` añade el primer fragmento del documento
  vigente (`nuevos[:1]`), que avisa de la versión pero no trae la sección que responde. Medir si conviene añadir la
  sección equivalente (sería un desvío de clase).
- Bien en la muestra (sirven de casos fáciles): vacunas → guía de Sanidad (págs. 12, 8, 5) y `salud_seguridad_destino.md
  · Vacunas`; retraso de 4 h → `reglamento_ce_261_2004.pdf · pág. 5` (artículo 7); excepciones comerciales →
  `manual_agente.md` sin filtro y fuera con `audience="cliente"`; taxis en Roma → estafas de Roma de tabiji, no fiables.

## Para decidir al llegar

- Cuántas preguntas, cuáles en batería y cuáles en examen final reservado.
- Qué se considera acierto en un documento sin páginas (sección) y en un fragmento partido en «(2)».

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; tema 5 `03-recuper-info-2/Solución ejercicio propuesto.ipynb`
(`evaluate_ranker`, Hit@3, MRR@3), `06-Const-evaluacion/`; `Ejercicios/rag-tenerife/`; tema 9 S1;
`docs/guia-evaluacion-estrategias-agente.md` §8.1; `evaluation/` (TRAVEL-012).
