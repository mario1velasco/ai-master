# Mi proyecto · reglas para los agentes

Proyecto Python de prácticas (Tema 11 · Sesión 3). Lo gestiona `uv`. Código e identificadores en español; el chat, en español.

## Estructura
- `src/<paquete>/`: el código (paquete creado con `uv init --package`).
- `tests/`: `pytest`, un fichero por módulo (`tests/test_<modulo>.py`).
- `plan/`: roadmap (`TODO.md`) y diseño de cada fase (`NN-*.md`). Lo escribe el Arquitecto con `/plan`.
- `.workflow/`: contratos y estado de la wave en curso. No se versiona.

## Principios
- KISS y una responsabilidad por función. Todo tipado.
- Errores explícitos: nada de `except` vacíos ni valores mágicos.
- Nunca silenciar una herramienta: ni `noqa`, ni `type: ignore`, ni tests debilitados.

## Git
- Una rama por issue: `feat/issue-N` desde `main` (la crea EBIS Agents).
- Conventional Commits en inglés (`feat(facturas): ...`), uno por tarea.
- Nunca reescribir historia ni commitear secretos.

## Quality gate
- `scripts/gate.sh [--tests <rutas>] <ficheros>`: ruff, basedpyright estricto y pytest. Tiene que terminar en `GATE: PASS`.
- EBIS Agents añade `scripts/gate.sh` y su configuración la primera vez que despacha una issue.
- Tests de todo el proyecto: `uv run pytest -q`.

## Roles
| Rol | Hace | No hace |
|---|---|---|
| Arquitecto (`/plan`) | Diseña y escribe el plan en `plan/NN-*.md` | No programa |
| Planificador | Un contrato por fila de la tabla «Diseño y tareas» | No escribe código de aplicación |
| Worker | Exactamente un contrato | No toca otros ficheros ni hace commit |
