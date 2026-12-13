#!/usr/bin/env bash
# Model bake-off on dev_40. Each config runs its own agent on :8010 with fallbacks DISABLED,
# so every ticket is served by the model under test (or degrades to rules, which is counted).
# Runs are sequential: they share the mock tools, which run_eval resets before each run.
#   usage: eval/bakeoff.sh  "name provider model key_var rpm" ...
set -u
if lsof -nP -iTCP:8010 -sTCP:LISTEN >/dev/null; then echo "ABORT: :8010 already in use"; exit 1; fi
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
PY=.venv/bin/python
for spec in "$@"; do
  read -r name provider model keyvar rpm <<<"$spec"
  echo "=== $name ($provider:$model, rpm $rpm) $(date +%H:%M:%S)"
  (cd agent && exec env LLM_PROVIDER="$provider" LLM_MODEL="$model" LLM_API_KEY="${!keyvar}" LLM_RPM="$rpm" \
     LLM_FALLBACK_MODEL= LLM_FALLBACK2_PROVIDER= LLM_FALLBACK2_MODEL= LLM_FALLBACK2_API_KEY= \
     MOCK_TOOLS_URL=http://localhost:8081 ../.venv/bin/uvicorn app.main:app --port 8010 --log-level warning) &
  pid=$!
  for _ in $(seq 30); do curl -sf localhost:8010/health >/dev/null && break; sleep 1; done
  health=$(curl -s localhost:8010/health); echo "$health"
  # never let a leftover agent serve the wrong model: require exactly the model under test
  if [[ "$health" != *"\"targets\":[\"$provider:$model\"]"* ]]; then
    echo "ABORT: agent on :8010 is not $provider:$model"; kill $pid; exit 1
  fi
  $PY eval/run_eval.py --name "$name" --split dev_40 --agent http://localhost:8010/process
  kill $pid; wait $pid 2>/dev/null
  while lsof -nP -iTCP:8010 -sTCP:LISTEN >/dev/null; do sleep 1; done   # port free before the next agent
done
echo "=== done $(date +%H:%M:%S)"
