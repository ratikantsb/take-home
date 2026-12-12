# Implementation Plan: Wallet Service

**Branch**: `ratikantsb` | **Date**: 2026-12-12 | **Spec**: [Wallet Service](spec.md)

**Input**: `specs/001-wallet-service/spec.md`. Spec Kit resolves the feature as
`001-wallet-service` independently of the Git checkout.

## Summary

Build one synchronous wallet API around the [HTTP contract](contracts/http.md).
Serialize SQLite writers before checking keys. Commit the complete reply with the
balance change, or commit a business refusal without changing balances. Keep reads
short and independent. Deliver the smallest working version within an hour.

## Technical Context

- **Language/Version** Python 3.12
- **Primary Dependencies** FastAPI, Pydantic 2, SQLAlchemy 2.0 Core statements
  through Session, Uvicorn
- **Storage** File SQLite via `DATABASE_URL`, default `sqlite:///./wallet.db`.
  Compose sets `sqlite:////data/wallet.db` and mounts a named volume at /data.
- **Testing** pytest, HTTPX, Ruff. Use FastAPI TestClient for ordinary requests.
- **Target Platform** Linux container, one Uvicorn worker on port 8000
- **Project Type** Single REST service
- **Performance Goals** Complete ten overlapping local transfers without lost updates.
  Five-second SQLite busy timeout per connection. No throughput guarantee.
- **Constraints** Integer paise, durable outcomes, no authentication, UI, broker,
  repository layer, deployment platform or extra business features.
- **Scale/Scope** Four operations, two tables, one feature and one future tasks.md.

## Constitution Check

Design review against constitution 1.0.0. Pass means the design addresses the rule.
Implementation evidence is still required.

| Principle | Before design | After design and verification |
|---|---|---|
| I Simplicity | Pass | Pass. Two application modules, no extra services. |
| II Correctness | Pass | Pass. Guarded updates, nonnegative constraint and fault tests. |
| III Idempotency | Pass | Pass. Global key, atomic outcome and explicit error contract. |
| IV Persistence | Pass | Pass. Volume, restart check and documented portability limits. |
| V Quality | Pass | Pass. Independent sessions, contention tests and lint gate. |
| VI Delivery | Pass | Pass. One Spec Kit queue, Codex implementation and Aide visibility. |
| VII Execution | Pass | Pass. Compose startup, parallel CI and gated static publication. |
| VIII Transparency | Pass | Pass. Public artifacts, README evidence and limitations. |

## Project Structure

### Documentation (this feature)

In `specs/001-wallet-service/`, retain spec.md and checklists/requirements.md.
Phase 0 records [research and race analysis](research.md). Phase 1 defines the
[data model](data-model.md), [contract](contracts/http.md) and [validation guide](quickstart.md).
Generate tasks.md in the tasks phase as the sole implementation queue.

### Source Code (repository root)

Planned ownership below also defines dependency boundaries for task generation.
Each row owns its listed files exclusively. Parallel rows can start once their inputs
are fixed. Use one requirements file with pinned compatible versions for this submission.

| Stage | Owner and files | Dependency and independent check |
|---|---|---|
| Foundation | Environment, requirements.txt and .gitignore | Pin stack, ignore databases, sidecars, environments and secrets. Verify imports. |
| Foundation [P] | Storage, db.py | Contract and model. Provide engine creation, tables, session and mutation boundary. Verify constraint and rollback on a temporary file. |
| Foundation [P] | Packaging, Dockerfile, compose.yaml and .dockerignore | Fixed main:app entry point and requirements path. Validate Compose config. Copy only required files. |
| Build [P] | HTTP, main.py | Foundation. Expose create_app(database_url=None) and app. Initialize tables in lifespan. Own schemas, errors and routes. Check OpenAPI. |
| Build [P] | Fixtures, tests/conftest.py | Foundation and app factory signature. Expose temp URL, app and client fixtures. Verify teardown closes engines. |
| Build [P] | Delivery, .github/workflows/ci.yml and docs.py | Fixed commands and paths. Validate workflow and static export after app integration. |
| Verify [P] | Behavior, tests/test_api.py | App and fixtures. Cover stories 1-2, input boundaries, schema and error responses. |
| Verify [P] | Replay, tests/test_replay.py | App and fixtures. Cover story 3, changed inputs, fault injection and restart. |
| Verify [P] | Races, tests/test_concurrency.py | App and fixtures. Cover story 4 and timeout recovery. |
| Verify [P] | Reviewer guide, README.md | Working app and Compose. Run quickstart, document decisions, gaps and What I Would Do Differently. |

One integrator updates tasks.md and Aide progress after checks. Keep parallel edits
out of shared files. Budget 10 minutes for foundations, 25 for build, 15 for tests
and 10 for integration. Preserve correctness checks if the estimate slips.

## Integration and release checks

Use a fresh temporary file per test. Start one application lifespan and release
independent HTTPX requests together using a barrier before the requests, never
inside the writer lock. Each request opens a fresh session. Assert every status,
receipt, individual balance and final total. Include duplicate creation and deposit,
opposite transfers, conflicting keys and a delayed writer. Reopen the same file
with a new engine for restart tests. Inject failures using test-only SQLAlchemy
events before credit and before outcome insertion. Avoid production test switches.
Race a deposit against a transfer using a shared key. Check both possible winners
against US4. Exercise busy failures at BEGIN with an external writer and at COMMIT
with an independent reader holding an explicit read transaction in rollback-journal
mode. Confirm the write reached commit in the latter test. On timeout, roll back
or discard the connection before returning 503. Check for unchanged balances,
no new outcome and no leaked lock. Release the blocker and retry the same key.

One workflow runs on push and pull_request. Independent lint and test jobs install
requirements on Python 3.12 with contents read access and run `ruff check .` and
`python -m pytest -q`. The Pages job uses `needs: [lint, test]` and the condition
`github.event_name == 'push' && github.ref == format('refs/heads/{0}', github.event.repository.default_branch)`.
Use the github-pages environment, serialize deployments and grant only that job
contents read, pages write and id-token write. Configure Pages for Actions.

In the Pages job, check out the triggering commit, set up Python 3.12 and run
`python -m pip install -r requirements.txt` including the pinned Markdown renderer.
Run `python docs.py` to export app.openapi() offline without opening a database.
Stage the README as site/index.html, feature Markdown including tasks.md as HTML,
the constitution from `.specify/memory/constitution.md` as site/constitution.html,
openapi.json and a static Swagger UI reference with execution disabled. Rewrite
relative Markdown links to their rendered targets, including the constitution.
Validate local links and all four operations before uploading only site/ with
upload-pages-artifact and deploying with deploy-pages.
Leave the previous site intact on failures. No backend runs on Pages.

## Complexity Tracking

No constitutional exceptions. SQLite serializes even unrelated writes. Stored
outcomes grow indefinitely. PostgreSQL and MySQL require a separate verified locking
protocol described in research.md. Record actual test and publishing status at handoff.
