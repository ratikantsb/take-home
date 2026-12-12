# Wallet Service

One FastAPI service for zero-balance accounts, deposits, transfers and balance reads.
All amounts are integer paise. This exercise has no authentication. Run it locally
with test data only.

## Start

Install Docker with Compose v2 and run from the repository root.

```sh
docker compose up --build
```

Open [interactive docs](http://localhost:8000/docs). Compose keeps SQLite in a
named volume mounted at /data. Keep that volume when recreating containers.

## Test the running container

After changing source or tests, rebuild with `docker compose up -d --build wallet`.
Run `docker compose exec wallet python -m pytest -q` from the repository root.
The tests use temporary SQLite files separate from the wallet volume.

## Try it

In a second terminal with curl and jq, run this example once with fresh keys.
Expect a sender balance of 60 and a recipient balance of 40 after both submissions.

```sh
base=http://localhost:8000
post() {
  curl -sS -H 'Content-Type: application/json' -H "Idempotency-Key: $1" \
    -d "$3" "$base/$2"
}
a=$(post demo-a accounts '{}' | jq -er .id)
b=$(post demo-b accounts '{}' | jq -er .id)
post demo-fund "accounts/$a/deposits" '{"amount_paise":100}'
body=$(printf '{"sender_id":%s,"recipient_id":%s,"amount_paise":40}' "$a" "$b")
post demo-send transfers "$body"
post demo-send transfers "$body"
curl -sS "$base/accounts/$a"
curl -sS "$base/accounts/$b"
```

Every POST needs one unique Idempotency-Key per intent. Reuse it for retries,
including after a timeout. Replays return the original receipt even if balances
have changed. Changed inputs conflict (409). Business refusals also consume
the key. Malformed requests and lock timeouts (503) do not consume a new key.
See the [contract](specs/001-wallet-service/contracts/http.md).

## Local development

Use Python 3.12. Activate the environment with `.venv\Scripts\Activate.ps1` on
Windows or use the POSIX commands below.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
ruff check .
python -m pytest -q
python docs.py
uvicorn main:app
```

## Design and limits

`DATABASE_URL` defaults to `sqlite:///./wallet.db`. Only file-backed SQLite is
supported. SQLAlchemy sessions reserve the writer with BEGIN IMMEDIATE before
looking up a key or reading balances. Guarded updates and the stored receipt commit
together. Credits check available headroom before adding to avoid signed 64-bit
overflow. Balances cannot be negative or fractional. The five-second busy timeout
limits lock waits. SQLite serializes unrelated writes too. Keys never expire.

PostgreSQL or MySQL would need a unique key claim and ordered row locks with
deadlock handling. Neither has been verified. See the [design review](specs/001-wallet-service/research.md).

## What I Would Do Differently

For sustained write traffic I would measure lock waits and run the same race tests
against PostgreSQL before adopting row-level locking.

## Delivery and verification

See the [specification](specs/001-wallet-service/spec.md), [plan](specs/001-wallet-service/plan.md)
and [implementation queue](specs/001-wallet-service/tasks.md).

The wallet, tests, Compose files, CI workflow and static documentation generator
are implemented. On Windows with Python 3.12.10, Ruff passed and all 38 tests
passed, including 11 concurrency tests repeated separately. Starlette emitted one
AnyIO deprecation warning. Two live Uvicorn starts against the same temporary
SQLite file preserved balances and replay results. The static site built locally
with links and four operations checked. The API reference loads Swagger UI from
jsDelivr and disables request execution.

Compose configuration, image rebuild and startup passed. Inside the rebuilt
container all 38 tests and Ruff passed. Volume retention across recreation
remains unverified. GitHub Actions and Pages have not been verified remotely.
Set the Pages source to GitHub Actions. The workflow runs lint and tests in
parallel on pushes and pull requests. Only a successful default-branch push
can publish the static site. See the [validation guide](specs/001-wallet-service/quickstart.md).
