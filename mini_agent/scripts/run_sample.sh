#!/usr/bin/env bash
# 10-task Terminal-Bench sample (terminal-bench-sample@2.0), or one task from it.
# Smoke tests only: the sample is still 2.0. For a 2.1 smoke test: run_full.sh -i <task> -n 1.
#   op run --env-file=mini_agent/.env.op -- ./mini_agent/scripts/run_sample.sh            # all 10
#   op run --env-file=mini_agent/.env.op -- ./mini_agent/scripts/run_sample.sh chess-best-move    # one task
# Extra harbor flags pass through after the task name.
source "$(dirname "$0")/_common.sh"
TASK="${1:-}"; [ $# -gt 0 ] && shift
run_harbor -d terminal-bench-sample@2.0 --agent "$AGENT" ${TASK:+-i "$TASK"} \
  -n "${N_CONCURRENT:-1}" --jobs-dir jobs "$@"
