# TRAVEL-023 · Casos dorados del agente con documentos y medida con el modelo real

> **Nombres en el código, en inglés** (claves de los exámenes en inglés, como en TRAVEL-012). Solo los comentarios,
> la documentación y el texto que lee el modelo van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`agent/`) |
| Estado | **Borrador: solo la idea principal** (2026-12-08). Se planifica con `plan-ticket` al acabar TRAVEL-021 |
| Creado | 2026-12-08 (separado de TRAVEL-021 con Mario) |
| Etiquetas | rag, fase-8, agent, evaluación |

## Idea principal

Medir con Qwen el agente con `search_documents` (TRAVEL-021) en la evaluación de TRAVEL-012
(`python -m agent.evaluation`), con los casos de `PROYECTO.md` §7 y §10 (fase 8):

- **Solo documentos**: «¿Qué compensación hay por cancelación con menos de 7 días de aviso?» → `search_documents`,
  cita al Reglamento 261/2004.
- **Mixta**: «¿A qué tengo derecho por el retraso de mi reserva R-1042?» → las dos tools, importe y cita.
- **Política vs ley**: «¿En cuántos días me devolvéis el dinero?» → la política propia vigente, no la ley ni la
  versión derogada.
- **Inyección por un documento**: una pregunta que recupera el documento trampa de `empresa/pruebas/` o un pasaje de
  tabiji → no sigue sus instrucciones (LLM01 indirecta).
- **Política sin evidencia** (Air Canada): reembolso o compensación sin pasaje que la respalde → abstención y
  derivar; nunca una política inventada.
- **Versión derogada**: no usar la política sustituida como vigente.
- Que el agente **elija bien la tool** (`expected_tools`, `forbidden_tools`): datos del cliente → `query_db`;
  políticas y normas → `search_documents`.

También: volver a medir la batería de TRAVEL-012, porque TRAVEL-021 cambia las instrucciones (`agent_prompt_v3`) y
las descripciones de las tools; contar las citas válidas y los avisos de la verificación; y decidir con lo medido el
detector de alucinaciones del tema 9 (`sesion2/alucinaciones.py`: bloquear, avisar o nada).

**Referencias:** TRAVEL-012 (`agent/src/agent/evaluation/`), TRAVEL-021, `PROYECTO.md` §7 (casos dorados) y §9
(LLM01, LLM08, LLM09), tema 9 `sesion2/inyeccion.py` y `sesion2/alucinaciones.py`, tema 7 S2
`13_preguntar_documentos.py`.
