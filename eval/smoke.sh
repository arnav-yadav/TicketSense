#!/bin/sh
# Compose smoke gate: the compose path boots, and with no LLM key it degrades cleanly to rules-only.
#   sh eval/smoke.sh        (needs Docker, ports 8000 and 8081 free, and eval/requirements.txt installed)
# Builds the stack with every LLM key blanked, posts one dev thread, validates the ticket against
# schema/ticket.schema.json, checks the mock filed exactly one ticket, then tears the stack down.
set -eu
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
OVR=$(mktemp -t smoke-compose.XXXXXX)
trap 'docker compose -p desk_smoke -f docker-compose.yml -f "$OVR" down -v >/dev/null 2>&1; rm -f "$OVR"' EXIT

# environment: beats env_file, so a local .env cannot hand the smoke run a key
cat > "$OVR" <<'EOF'
services:
  agent:
    environment:
      LLM_API_KEY: ""
      LLM_FALLBACK_MODEL: ""
      LLM_FALLBACK2_API_KEY: ""
EOF

docker compose -p desk_smoke -f docker-compose.yml -f "$OVR" up -d --build
for _ in $(seq 60); do curl -sf localhost:8000/health >/dev/null 2>&1 && break; sleep 2; done
curl -sf localhost:8000/health | grep -q '"reader":"rules-only"' || { echo "FAIL: agent not in rules-only mode"; exit 1; }

curl -sf -X POST localhost:8000/process -H 'Content-Type: application/json' \
  --data @dev/labelled/threads/D001.json > "$OVR.ticket"
"$PY" - "$OVR.ticket" <<'EOF'
import json, sys
import jsonschema
ticket = json.load(open(sys.argv[1]))
jsonschema.validate(ticket, json.load(open("schema/ticket.schema.json")))
print("ticket valid:", ticket["thread_id"], ticket["intent"], ticket["booking"]["status"])
EOF
rm -f "$OVR.ticket"
count=$(curl -sf localhost:8081/admin/tickets | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["count"])')
[ "$count" = "1" ] || { echo "FAIL: mock holds $count tickets, expected 1"; exit 1; }
echo "SMOKE OK: boots, rules-only, valid ticket, exactly one ticket filed"
