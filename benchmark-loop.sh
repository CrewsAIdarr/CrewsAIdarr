#!/usr/bin/bash
# D-L1: the old script sourced .env (arbitrary shell code) and used unquoted
# expansions. This version imports only simple KEY=VALUE lines from .env,
# never executes it, and quotes every expansion.
set -euo pipefail

if [[ -f .env ]]; then
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      ''|'#'*) continue ;;
      *=*) ;;
      *) continue ;;
    esac
    key="${line%%=*}"
    value="${line#*=}"
    case "$key" in
      ''|*[!A-Za-z0-9_]*) continue ;;
    esac
    # Strip one layer of surrounding quotes, if present.
    case "$value" in
      \"*\") value="${value#\"}"; value="${value%\"}" ;;
      \'*\') value="${value#\'}"; value="${value%\'}";;
    esac
    export "$key=$value"
  done < .env
fi

[[ -f formats.list ]] || { echo "formats.list not found" >&2; exit 1; }
[[ -f models.list ]] || { echo "models.list not found (generate it with build-models.list.sh)" >&2; exit 1; }
mapfile -t EDIT_FORMATS < <(shuf formats.list)
mapfile -t MODELS < <(shuf models.list)

for format in "${EDIT_FORMATS[@]}"; do
  for model in "${MODELS[@]}"; do
  ./benchmark/benchmark.py "${model}-${format}" \
    --new \
    --model "ollama_chat/${model}" \
    --edit-format "${format}" \
    --threads 1 \
    --exercises-dir polyglot-benchmark
  done
done
