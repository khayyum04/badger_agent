#!/usr/bin/env bash
# Tasks from a list file (one name per line, # comments) on the full Terminal-Bench 2.1 ($TB_DATASET).
#   op run --env-file=mini_agent/.env.op -- ./mini_agent/scripts/run_subset.sh                          # ../starter/eval/public_subset.txt
#   op run --env-file=mini_agent/.env.op -- ./mini_agent/scripts/run_subset.sh eval/experiment_subset.txt
# Extra harbor flags pass through after the file.
source "$(dirname "$0")/_common.sh"
SUBSET_FILE="${1:-../starter/eval/public_subset.txt}"; [ $# -gt 0 ] && shift
include_flags=()
while IFS= read -r line; do
  line="$(echo "${line%%#*}" | xargs)"
  # Package datasets (org/name, e.g. TB 2.1) name tasks "<org>/<task>"; lists hold bare names, so match "*/<task>".
  [ -n "$line" ] && { [[ "$TB_DATASET" == */* && "$line" != */* ]] && line="*/$line"; include_flags+=(-i "$line"); }
done < "$SUBSET_FILE"
[ ${#include_flags[@]} -gt 0 ] || { echo "error: no task names in $SUBSET_FILE" >&2; exit 1; }
run_harbor -d "$TB_DATASET" --agent "$AGENT" "${include_flags[@]}" \
  -n "${N_CONCURRENT:-2}" --jobs-dir jobs "$@"
