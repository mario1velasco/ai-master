# EBIS Agents · material de los Ejercicios 4 y 5 (Tema 11 · Sesión 3)

Panel web para lanzar agentes del Claude Agent SDK sobre **tu** repositorio y despachar sus issues de GitHub.

```bash
uv sync                                          # una vez
./scripts/ebis_agents.sh real ~/mi-proyecto      # agentes reales con tu sesión de Claude Code · http://localhost:8000
./scripts/ebis_agents.sh mock ~/mi-proyecto      # simulación, sin modelo ni coste (issues de ejemplo)
./scripts/ebis_agents.sh limpiar ~/mi-proyecto   # borra el worktree .claude/worktrees/ebis-agents
```

| Carpeta | Qué contiene |
|---|---|
| `scripts/ebis_agents.sh` | Crea el worktree `.claude/worktrees/ebis-agents` en tu repositorio y arranca el panel sobre él |
| `sdk/` | `ebis_agents.py` y las páginas del panel |
| `reglas/` | El quality gate (`scripts/gate.sh`, ruff y basedpyright estrictos) que se añade al despachar una issue |
| `para_tu_repo/` | Lo que copias en tu repositorio (Ejercicio 4): `CLAUDE.md`, la skill `/plan` y `plan/TODO.md` |
| `mock/` | Lo que «escriben» los agentes en modo simulación |

Requisitos: WSL/Linux/macOS, `git`, `uv`, Claude Code con la sesión iniciada (`/login`, sin `ANTHROPIC_API_KEY` en el entorno) y, para las issues, `gh` con sesión (`gh auth login`).
