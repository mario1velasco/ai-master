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

## Para decidir al llegar

- Formato de las citas en la respuesta y si se verifican en código (tema 7 S3, `verificar()`).
- Detector de alucinaciones del tema 9 S2 (`alucinaciones.py`), opcional: bloquear o avisar.
- Qué pasa con TRAVEL-013 (plan cerrado) y las citas aplazadas de la fase 6, que esperaban a esta fase.

**Referencias:** fila 8 de `travel-agency/AGENTS.md`; tema 9 S2 `guardarrailes.py`, `inyeccion.py`,
`alucinaciones.py`; tema 9 `comun/herramientas.py`, `comun/agente.py`; tema 7 S2 `13_preguntar_documentos.py`
(`REGLAS`, `verificar()`); tema 7 S3 `flujo.py`; TRAVEL-011 y TRAVEL-012.
