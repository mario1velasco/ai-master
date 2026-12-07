# TRAVEL-021 · Tool `search_documents` en el agente, guardas de todas las tools y casos dorados

> **Nombres en el código, en inglés** (también la tool y sus parámetros: `search_documents(question)`). Solo los
> comentarios, la documentación y el texto que lee el modelo (descripción de la tool, instrucciones) van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`agent/`, `rag/`, `api/`) |
| Estado | **Borrador: solo la idea principal** (2026-12-04). Se planifica con `plan-ticket` al llegar |
| Creado | 2026-12-04 |
| Etiquetas | rag, fase-8, agent, guardarraíles, evaluación |

## Idea principal

Que el agente responda con documentos (`PROYECTO.md` §10, fase 8):

- Tool **`search_documents(question)`** → `rag.search()`, con `risk` `read` y la etiqueta `[Lectura] …` en su
  descripción, como el `CATALOGO` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/herramientas.py`.
- **Guardas alrededor de todas las tools** (decidido con Mario el 2026-11-28): un envoltorio común que llama a
  `Guardrails.check_tool` antes y a `check_result` después, como el bucle de `comun/agente.py` del tema 9, para que
  una tool nueva no se quede sin comprobar.
- **Punto de control de resultados**: tabiji y `empresa/pruebas/` como no fiables; el documento son datos, no
  instrucciones (`revisar_resultado` de `sesion2/guardarrailes.py`, `inyeccion.py`).
- Citas y abstención como contrato del prompt.
- Casos dorados: «solo documentos», «mixta», «política vs ley», «inyección por un documento», «política sin
  evidencia» y «versión derogada».

## Umbral de la nota del reranker (apuntado con Mario el 2026-12-07)

Hoy la búsqueda devuelve siempre 5 pasajes, aunque ninguno tenga que ver con la pregunta («¿cuánto vale un teclado de
ordenador?» trae los «menos malos», como precios y pagos). Es lo que dice el análisis de rag-tenerife: «el retriever
siempre devuelve k fragmentos aunque ninguno sea relevante». Mario quiere **no pasarle nada al agente si no hace
falta**:

- Si la mejor nota del reranker no llega a un **umbral**, `search_documents` no devuelve pasajes, sino un aviso de
  que no hay documentos sobre eso. El modelo no recibe texto que invite a citar y se abstiene. No hay pasajes
  «parecidos» que acaben en la respuesta.
- **Solo con la nota del reranker** (el que se elija en TRAVEL-022): el RRF del híbrido depende solo del puesto (el
  primero saca lo mismo aunque no tenga nada que ver) y BM25 no tiene escala fija.
- **Calibrado con medidas, no a ojo**: las notas de los pasajes que responden salen de la batería de TRAVEL-020; faltan
  preguntas fuera de tema (como la del teclado) para ver dónde caen las suyas. El umbral va donde se separan, y se
  revisa con los fallos: un umbral alto deja sin respuesta preguntas que sí la tenían.
- Referencia: la «mejora propuesta 2» de `Ejercicios/rag-tenerife/rag_tenerife_final.ipynb` (`similarity_search_with_score`,
  umbral calibrado con los scores reales, abstenerse sin llamar al modelo si ninguno lo supera). Allí no se llegó a
  hacer; aquí sería un desvío propuesto por Mario.

Se hace aquí, en TRAVEL-021, con el reranker y el troceo ya elegidos en TRAVEL-022 (las notas cambian con los dos):
preguntas fuera de tema sin fuente, que no cuentan para Hit@5 ni MRR (como las `sin_respuesta` de rag-tenerife, NA en
`hit_pagina`), y la mejor nota del reranker de cada pregunta en el resultado, para calibrar el umbral. No van en la
batería de TRAVEL-020: hoy contarían como fallos de la búsqueda y bajarían la línea base sin motivo (decidido con
Mario el 2026-12-07). Por decidir: qué dice exactamente el aviso al modelo.

## Para decidir al llegar

- Formato de las citas en la respuesta y si se verifican en código (tema 7 S3, `verificar()`).
- Detector de alucinaciones del tema 9 S2 (`alucinaciones.py`), opcional: bloquear o avisar.
- Qué pasa con TRAVEL-013 (plan cerrado) y las citas aplazadas de la fase 6, que esperaban a esta fase.

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; tema 9 S2 `guardarrailes.py`, `inyeccion.py`,
`alucinaciones.py`; tema 9 `comun/herramientas.py`, `comun/agente.py`; tema 7 S2 `13_preguntar_documentos.py`
(`REGLAS`, `verificar()`); tema 7 S3 `flujo.py`; TRAVEL-011 y TRAVEL-012.
