# Validation guide

Planned commands for the implemented service. Use Docker Compose v2 and a POSIX
shell with curl and jq. Start from the repository root on an isolated fresh volume.

## Compose (T012)

```sh
docker compose up --build
```

In a second terminal, wait for startup. Use fresh keys on subsequent runs.

```sh
base=http://localhost:8000
post() {
  curl -sS -H 'Content-Type: application/json' -H "Idempotency-Key: $1" \
    -d "$3" "$base/$2"
}
a=$(post open-a accounts '{}' | jq -er .id)
b=$(post open-b accounts '{}' | jq -er .id)
curl -sS "$base/accounts/$a"
post fund "accounts/$a/deposits" '{"amount_paise":100}'
body=$(printf '{"sender_id":%s,"recipient_id":%s,"amount_paise":40}' "$a" "$b")
post send transfers "$body"
post send transfers "$body"
post send "accounts/$a/deposits" '{"amount_paise":1}'
post too-much transfers "$(echo "$body" | jq '.amount_paise=61')"
docker compose down
docker compose up -d
```

Expect zero, then 100, two identical 60/40 receipts, an idempotency conflict and
an insufficient-funds refusal. Keep the same Compose project and named volume.
Wait for the replacement container to be ready, then run in the same terminal.

```sh
post send transfers "$body"
curl -sS "$base/accounts/$a"
curl -sS "$base/accounts/$b"
curl -fsS "$base/openapi.json" | jq '.paths | keys'
docker compose down
```

Expect the same receipt, balances 60 and 40 and all four [paths](contracts/http.md).
Keep the named volume. See the [model](data-model.md) for restart expectations.

## Local checks (T013 only)

Use Python 3.12 in an isolated environment. Tests must create temporary files
independent of the developer database.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
ruff check .
python -m pytest -q
python -m pytest -q tests/test_concurrency.py
DATABASE_URL=sqlite:///./wallet.db uvicorn main:app
```

Require zero lint errors and passing tests. Verify ten distinct debits of 10 move
100, ten copies of one debit move 10, and only one competing debit of 80 succeeds
against 100. Confirm rollback after injected failure and retry after lock timeout.

## Publication check

Enable GitHub Actions as the Pages source. Inspect a pull request run for parallel
checks and skipped publication. Verify a failed check blocks deployment. On a green
default-branch push, open the Pages URL, follow the README, spec, plan, tasks and
constitution links, and compare all four documented operations with the downloaded schema.
