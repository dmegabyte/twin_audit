#!/usr/bin/env bash

# Shell completion for `tw`.
# Source after `scripts/tw-path.sh`.

_tw_commands="audit batch blocks branches conditions diff explain excel export-table graph help information-blocks mermaid nlu nlu-map requests setup sheets smoke summary trace variables vars version"

_tw_root_values() {
  local workflow="$1"
  [ -n "${workflow}" ] || return 0
  [ -f "${workflow}" ] || return 0
  python3 - "$workflow" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
try:
    data = json.loads(path.read_text(encoding="utf-8"))
except Exception:
    raise SystemExit(0)

nodes = data.get("nodes", {})
if isinstance(nodes, list):
    iterable = []
    for node in nodes:
        props = node.get("properties", {})
        node_id = props.get("id", {}).get("properties", {}).get("value")
        if node_id:
            iterable.append((node_id, node))
else:
    iterable = nodes.items()

for node_id, node in iterable:
    props = node.get("properties", {}) if isinstance(node, dict) else {}
    marker = props.get("marker")
    if isinstance(marker, dict):
        marker = marker.get("properties", {}).get("value")
    print(node_id)
    if isinstance(marker, str) and marker:
        print(marker)
PY
}

_tw_find_workflow() {
  local i candidate
  for ((i=1; i<COMP_CWORD; i++)); do
    candidate="${COMP_WORDS[i]}"
    case "${candidate}" in
      -*)
        continue
        ;;
      *)
        if [ -f "${candidate}" ]; then
          printf '%s' "${candidate}"
          return 0
        fi
        ;;
    esac
  done
  return 0
}

_tw_complete() {
  local cur prev
  cur="${COMP_WORDS[COMP_CWORD]}"
  prev="${COMP_WORDS[COMP_CWORD-1]}"

  case "${prev}" in
    diff)
      COMPREPLY=( $(compgen -f -- "${cur}") )
      return 0
      ;;
    batch)
      COMPREPLY=( $(compgen -d -- "${cur}") )
      return 0
      ;;
    --root)
      local workflow
      workflow="$(_tw_find_workflow)"
      if [ -n "${workflow}" ]; then
        COMPREPLY=( $(compgen -W "$(_tw_root_values "${workflow}")" -- "${cur}") )
      fi
      return 0
      ;;
  esac

  COMPREPLY=( $(compgen -W "${_tw_commands}" -- "${cur}") )
}

if [ -n "${BASH_VERSION-}" ]; then
  complete -F _tw_complete tw
fi
