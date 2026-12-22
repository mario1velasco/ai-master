#!/usr/bin/env bash
# Quality gate sobre los ficheros que ha tocado una tarea.
# Uso: scripts/gate.sh [--tests <rutas de pytest>] <ficheros...>
#   .py   -> ruff format, ruff check --fix y basedpyright estrictos
#   .json -> que sea JSON válido
#   --tests -> pytest de esas rutas
# Tipo de fichero no soportado o ningún fichero: falla. Al final imprime GATE: PASS.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

TESTS=()
FILES=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --tests) shift; while [[ $# -gt 0 && "$1" == tests/* ]]; do TESTS+=("$1"); FILES+=("$1"); shift; done ;;
    *) FILES+=("$1"); shift ;;
  esac
done

fail() { echo "GATE: FAIL ($1)"; exit 1; }
[[ ${#FILES[@]} -gt 0 ]] || fail "ningún fichero"

# sin duplicados (un test puede venir en --tests y en la lista de ficheros)
mapfile -t FILES < <(printf '%s\n' "${FILES[@]}" | awk '!visto[$0]++')

PY=()
for f in "${FILES[@]}"; do
  [[ -f "$f" ]] || fail "no existe $f"
  case "$f" in
    *.py) PY+=("$f") ;;
    *.json) python3 -m json.tool "$f" >/dev/null || fail "JSON no válido: $f" ;;
    *.md|*.toml) ;;  # documentación y configuración: sin comprobación propia
    *) fail "tipo no soportado: $f" ;;
  esac
done

if [[ ${#PY[@]} -gt 0 ]]; then
  uv run --quiet --with ruff ruff format --config ruff.strict.toml "${PY[@]}"
  uv run --quiet --with ruff ruff check --fix --config ruff.strict.toml "${PY[@]}" || fail "ruff"
  uv run --quiet --with basedpyright basedpyright -p pyrightconfig.strict.json "${PY[@]}" || fail "basedpyright"
fi

if [[ ${#TESTS[@]} -gt 0 ]]; then
  uv run --quiet pytest -q -m "not live" "${TESTS[@]}" || fail "pytest"
fi

echo "GATE: PASS"
