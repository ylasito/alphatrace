#!/usr/bin/env bash
set -euo pipefail

docker compose up --build --wait --wait-timeout 120
first=$(docker compose exec -T api python -m alphatrace.cli ingest-fixtures)
second=$(docker compose exec -T api python -m alphatrace.cli ingest-fixtures)
printf '%s\n%s\n' "$first" "$second"

# Probe from the API container so this also works with a custom published port.
docker compose exec -T api python - "$first" "$second" <<'PY'
import hashlib
import json
import sys
import urllib.request

base = "http://127.0.0.1:8000"

def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as response:
        return json.load(response)

assert json.loads(sys.argv[1])["inserted"] + json.loads(sys.argv[1])["duplicates"] == 3
assert json.loads(sys.argv[2]) == {"inserted": 0, "duplicates": 3}
assert get("/health/live")["status"] == "alive"
assert get("/health/ready")["status"] == "ready"
sender = "0x" + "a1" * 20
page = get(f"/v1/wallets/1/{sender}/events?limit=2")
assert len(page["items"]) == page["next_offset"] == 2
(event,) = get(f"/v1/wallets/1/{sender}/events?limit=2&offset=2")["items"]
evidence = get(f"/v1/evidence/{event['evidence_id']}")
assert event["is_fixture"] is evidence["is_fixture"] is True
assert event["amount_atomic"] == str(2**256 - 1)
assert hashlib.sha256(evidence["raw_payload"].encode()).hexdigest() == event["content_hash"]
print("Synthetic fixture and evidence API passed")
PY

docker compose stop db
docker compose exec -T api python - <<'PY'
import json
import urllib.error
import urllib.request

base = "http://127.0.0.1:8000/health/"
with urllib.request.urlopen(base + "live", timeout=10) as response:
    assert response.status == 200
try:
    urllib.request.urlopen(base + "ready", timeout=10).close()
except urllib.error.HTTPError as exc:
    assert exc.code == 503
    assert json.load(exc)["status"] == "unready"
else:
    raise AssertionError("Readiness should fail while PostgreSQL is stopped")
print("Database outage behavior passed")
PY

docker compose up -d --wait --wait-timeout 120
docker compose exec -T api python -c \
  'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health/ready", timeout=10).close()'
after_restart=$(docker compose exec -T api python -m alphatrace.cli ingest-fixtures)
python3 -c 'import json, sys; assert json.loads(sys.argv[1]) == {"inserted": 0, "duplicates": 3}' "$after_restart"
printf '%s\n' "Database recovery and persistent fixture checks passed"
