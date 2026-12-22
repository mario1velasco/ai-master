#!/usr/bin/env bash
# Ejemplos 2 y 3 · EBIS Agents sobre un worktree del repositorio (rama worktree-ebis-agents): el repositorio no se toca.
#   ./scripts/ebis_agents.sh mock                 sin modelo: agentes, cuentas e issues simulados
#   ./scripts/ebis_agents.sh real                 agentes reales sobre ../ebis-repo; issues de GitHub con gh
#   ./scripts/ebis_agents.sh real ~/otro/repo     lo mismo sobre otro repositorio git (el que elijas)
#   ./scripts/ebis_agents.sh limpiar [carpeta]    borra el worktree y la rama (también lo hace reset.sh)
# Argumentos extra se pasan a sdk/ebis_agents.py (p. ej. ./scripts/ebis_agents.sh mock --concurrencia 2).
# Después, abrir http://localhost:8000
set -uo pipefail
cd "$(dirname "$0")/.."
modo="${1:-mock}"; shift 2>/dev/null
REPO=../ebis-repo
if [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; then REPO="$1"; shift; fi     # 2.º argumento sin guion = carpeta del repositorio
REPO="${REPO/#\~/$HOME}"; ARG="$REPO"
[ -d "$REPO" ] || { echo "No existe $REPO. Para el de pruebas: ./scripts/preparar_repo.sh"; exit 1; }
REPO=$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null) || { echo "$ARG no es un repositorio git"; exit 1; }
WT="$REPO/.claude/worktrees/ebis-agents"

limpiar() {
  if [ -e "$WT" ]; then git -C "$REPO" worktree remove --force .claude/worktrees/ebis-agents; fi
  git -C "$REPO" branch -q -D worktree-ebis-agents 2>/dev/null
  git -C "$REPO" worktree prune
}

preparar() {
  base=$(git -C "$REPO" symbolic-ref --short HEAD)
  ex=$(git -C "$REPO" rev-parse --git-path info/exclude); [[ "$ex" = /* ]] || ex="$REPO/$ex"
  grep -qx '.claude/worktrees/' "$ex" 2>/dev/null || echo '.claude/worktrees/' >> "$ex"   # que los worktrees no salgan en git status
  [ -d "$WT" ] || git -C "$REPO" worktree add -q .claude/worktrees/ebis-agents -b worktree-ebis-agents "$base"
  echo "Repositorio: $REPO (rama $base)"
  echo "Worktree:    $WT (rama worktree-ebis-agents)"
}

case "$modo" in
  mock)    preparar; exec uv run sdk/ebis_agents.py --mock --repo "$WT" "$@" ;;
  real)
    [ -n "${ANTHROPIC_API_KEY:-}" ] && echo "Aviso: ANTHROPIC_API_KEY está definida; los agentes se cobrarán por API, no a tu suscripción."
    preparar; exec uv run sdk/ebis_agents.py --repo "$WT" "$@" ;;
  limpiar) limpiar; echo "Worktree ebis-agents borrado"; git -C "$REPO" worktree list ;;
  *) echo "Uso: $0 mock|real|limpiar [carpeta del repositorio] [opciones]"; exit 1 ;;
esac
