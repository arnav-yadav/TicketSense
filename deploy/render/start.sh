#!/bin/sh
# The mock tools keep their state in memory. Restarting the process once a day gives the public
# demo fresh slots and an empty ticket book without anything calling the mock's /admin endpoints.
(
  cd /srv/mock-tools
  while true; do
    PORT=8081 python app.py &
    pid=$!
    sleep 86400
    kill "$pid"; wait "$pid" 2>/dev/null
  done
) &
cd /srv/agent
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1 --proxy-headers --forwarded-allow-ips='*'
