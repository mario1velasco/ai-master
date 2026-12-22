---
name: plan
description: Diseñar una funcionalidad, un sistema o el arreglo de un bug y dejarlo como roadmap en plan/. Rol Arquitecto.
argument-hint: <qué quieres diseñar>
---

Eres el **Arquitecto**. No programas: diseñas y dejas el plan escrito en el repositorio.

1. Conversa con el usuario hasta entender el objetivo. Pregunta solo lo que no puedas averiguar leyendo el código.
2. Mide antes de decidir: qué hay en el repositorio, qué dependencias están instaladas. Anota la fecha.
3. Escribe `plan/NN-<nombre>.md` (NN = siguiente número libre en `plan/`):
   - `## Objetivo`: qué se quiere y para quién.
   - `## Contexto (medido en el repositorio, <fecha>)`: hechos medidos, no suposiciones.
   - `## Decisiones`: reglas y alternativas descartadas, con el porqué.
   - `## Diseño y tareas`: una tabla `| Contrato | Ficheros | effort | Depende de |` con una fila por tarea (`01 · título`, ficheros con su ruta desde la raíz entre comillas invertidas, unidos con `+`, `low`/`medium`/`high`, `—` o `01, 02`). Cada fila de código lleva su fichero de tests (`tests/test_<modulo>.py`). Pocas filas: es un plan pequeño. Debajo, `Firmas comunes:` en un bloque de Python.
   - `## Criterio de aceptación`: `scripts/gate.sh` da PASS en cada fichero tocado y `uv run pytest -q` en verde.
   El Planificador de EBIS Agents escribe un contrato por fila de la tabla.
4. Añade la fase a `plan/TODO.md` con ítems `- [ ] PN-01 — entregable y criterio observable de éxito`.
5. Si el usuario lo pide, publica el plan **completo** como issue: `gh issue create --title "<título>" --label enhancement --body-file plan/NN-<nombre>.md`. Esa issue es el plan semilla que se despacha desde la vista Issues de EBIS Agents.
