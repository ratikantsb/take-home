# Tasks: 001-wallet-service

Use [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md) and the
[constitution](../../.specify/memory/constitution.md). Paths start at repository root.
Each task owns its named outputs. Inputs and verification targets are read-only.
Only the integrator updates this queue and mirrors progress in Aide.

## Foundations

### Phase 1 - Setup

- [X] T001 Confirm [HTTP contract](contracts/http.md) and [database design](data-model.md) against FR-001 through FR-007. Pin Python 3.12-compatible FastAPI, SQLAlchemy 2.0, Pydantic 2, Uvicorn, pytest, HTTPX, Ruff and documentation dependencies in `requirements.txt`. Verify imports. Exclude environments, secrets, database files and sidecars in `.gitignore`.

### Phase 2 - Blocking prerequisites

- [X] T002 After T001, implement `db.py` with the exact fields below. Use file-backed `DATABASE_URL` (default `sqlite:///./wallet.db`), reject unsupported engines, initialize tables and provide fresh SQLAlchemy sessions. Apply the driver settings in research.md, five-second busy timeout and explicit `BEGIN IMMEDIATE` before any mutation read. Keep GET read-only. Verify constraints and rollback on a temporary file.

| T002 field | Required definition from data-model.md |
|---|---|
| accounts.id | SQLite INTEGER PRIMARY KEY, generated positive identifier |
| accounts.balance_paise | INTEGER NOT NULL DEFAULT 0, CHECK(typeof(balance_paise) = 'integer' AND balance_paise >= 0) |
| outcomes.key | TEXT PRIMARY KEY NOT NULL, binary comparison, CHECK(length(trim(key)) > 0) |
| outcomes.request | TEXT NOT NULL, canonical JSON of operation, path ID and validated body |
| outcomes.status | INTEGER NOT NULL, CHECK(status IN (200,201,404,409,422)) |
| outcomes.body | TEXT NOT NULL, serialized validated response JSON |

Freeze `main:app`, `create_app(database_url=None)`, and pytest fixtures `database_url`,
`app`, `client` at T002. All initial parallel work depends on this gate.

## Parallel implementation

### Phase 3 - US1 Open and fund accounts (P1, first increment)

- [X] T003 [P] [US1] After T002, create `tests/conftest.py` with isolated temporary SQLite files, HTTPX-backed TestClient lifespan and engine disposal. In `tests/test_api.py` test creation, reads, deposits, unknown accounts, invalid keys, strict integers, overflow and contract responses.
- [X] T004 [P] [US1] After T002, implement the app factory, lifespan, schemas, error envelope and account routes in `main.py`. Require exactly one nonblank Idempotency-Key per POST. Compare global keys and canonical inputs under lock, replay stored status/body or return 409 on mismatch. Commit each validated success or business refusal with its effects before responding. Roll back exceptions, return 503 on busy and leave malformed requests uncached. Guard credits against overflow.

**Check** Two IDs start at zero. Depositing 125 into A leaves B at zero.

### Phase 4 - US2 Transfer safely (P1)

- [X] T005 [P] [US2] After T003, the same test owner extends `tests/test_api.py` with transfer contract tests for success, exact depletion, invalid amounts, missing accounts, self-transfer, insufficient funds and recipient overflow. Assert both balances on every refusal.
- [X] T006 [P] [US2] After T004, the same API owner adds POST /transfers in `main.py` through the shared mutation boundary. Precheck both accounts, guard debit and credit, require one affected row each and abort on either failure. Return the committed receipt. Document all four operations and error schemas in OpenAPI.

**Check** From 100/20, sending 40 yields 60/60. Sending 101 from the initial state changes nothing.

### Phase 5 - US3 Recover original outcomes (P1)

- [X] T007 [P] [US3] After T002, author `tests/test_replay.py` against T004/T006. Replay all mutations after intervening changes and engine restart. Check reordered fields, changed operation, direction, account and amount, refusal after funding and malformed-key recovery. Inject failures before credit and outcome insertion using SQLAlchemy events. Verify rollback, absent outcome and successful same-key retry.

**Check** Reopening the same file preserves 60/40 and original receipts. Conflicts never replace a result.

### Phase 6 - US4 Preserve funds under concurrency (P1)

- [X] T008 [P] [US4] After T002, author `tests/test_concurrency.py` against T002/T004/T006. Release independent HTTPX requests together before lock acquisition using separate sessions on one file. Race distinct and duplicate transfers, competing debits, opposite directions, duplicate creations, equal and conflicting deposits and distinct credits. Race deposit and transfer under one key per US4. Require one success, one 409 and only the winning effect. Force BEGIN and COMMIT timeouts as in plan.md. Verify 503, rollback, no new outcome or leaked lock, then release and retry the same key twice for exactly one effect. Assert statuses, receipts, key counts, exact balances, nonnegativity and transfer conservation.

**Check** Ten transfers of 10 move 100 with unique keys or 10 with one key. Only one debit of 80 wins against 100.

### Phase 7 - US5 Reproduce and review the submission (P2)

- [ ] T009 [P] [US5] After T002, create `Dockerfile`, `.dockerignore` and `compose.yaml` for one Uvicorn worker on port 8000 with `sqlite:////data/wallet.db` and a named volume at /data. Verify `docker compose config`.
- [X] T010 [P] [US5] After T002, implement `docs.py` and `.github/workflows/ci.yml`. Run independent lint and pytest jobs on pushes and pull requests. Require both successes and a default-branch push for Pages deployment. Follow plan.md permissions and concurrency rules. In the Pages job check out the commit, set up Python 3.12 and install requirements.txt. Export app.openapi() offline, render API and project docs including `.specify/memory/constitution.md`, rewrite relative links, validate links and four operations, then upload and deploy only site/.
- [X] T011 [P] [US5] After T002, draft `README.md` with prerequisites, one-command startup, tests, examples, architecture, SQLite locking, future PostgreSQL/MySQL differences, limitations, progress, unfinished work and "What I Would Do Differently". Keep deployment claims evidence-based.

**Check** A reviewer can follow the guide unaided, restart without data loss and read both public references.

## Integration

### Phase 8 - Assemble and exercise

- [ ] T012 After T003-T011, the integrator runs only the Compose section of [quickstart.md](quickstart.md) from a clean environment with `docker compose up --build`. Recreate the container retaining its named volume, verify balances and same-key replay, compare generated OpenAPI with `specs/001-wallet-service/contracts/http.md`, and run `python docs.py`. Return defects to original owners and rerun affected checks.

## Verification

### Phase 9 - Polish and final acceptance

- [X] T013 After T012, run `ruff check .`, `python -m pytest -q` and repeated runs of `tests/test_concurrency.py`. Verify failure injection and persistence on fresh files. Resolve failures through owners and repeat before sign-off.
- [ ] T014 After T013, the integrator audits every row below and records evidence or gaps in `specs/001-wallet-service/tasks.md`. After T011 handoff, reconcile `README.md` with observed results. Check actual Actions and Pages evidence when available. Keep acceptance open for unmet or unverified requirements. Document and justify deviations.

| Acceptance scope | Evidence required |
|---|---|
| FR-001 to FR-003, SC-001/002, I-II | US1-2 examples and tests, integer constraints, fault rollback, one small service and no excluded features |
| FR-004 to FR-007, SC-003/004, III-V | US3-4 tests, durable outcomes, precise errors, concurrency invariants, configured storage, no tracked secrets or databases, green lint and tests |
| FR-008/009, SC-005, VI-VIII | US5 clean startup, single public spec/plan/queue, Aide progress, parallel CI on both triggers, failed checks block publication, green default push publishes working static links, complete README |
| Entire spec and governance | Review all 20 scenarios, edge cases, assumptions, delivery priorities and governance against constitution 1.0.0. Record any missing evidence explicitly. |

## Dependencies & Execution Order

T001 -> T002 -> parallel tracks below -> T012 -> T013 -> T014.
Story headings group work. They do not impose barriers between tracks.

| Story | Parallel example | Independent verification |
|---|---|---|
| US1 | T003 alongside T004 | Run account cases after both land |
| US2 | T005 alongside T006 | Run transfer cases after both land |
| US3 | T007 alongside T003 and T004 | Run replay suite after fixtures and all routes land |
| US4 | T008 alongside T007 | Run race suite after fixtures and all routes land |
| US5 | T009, T010 and T011 together | Exercise assembled service and publication gates at integration and acceptance |

## Implementation Strategy

Use Codex with one writer per file. Author tests against the frozen contract before
running them against the integrated app. Start with US1, then require US2-4 for a
financially correct wallet. Within the hour, protect correctness and required tests
first. Finish US5 for submission. External backend hosting is outside this queue.

## Acceptance evidence

- T001-T008, T013 (FR-001 through FR-008, SC-001 through SC-004, I-VI).
  Python 3.12.10, Ruff clean, 38 tests passed including 11 concurrency cases.
  Separate race runs passed. Tests covered independent file-backed sessions,
  competing debits, same-key races, rollback at credit and outcome insertion,
  BEGIN and COMMIT timeouts, overflow, refusal replay and restart.
  Starlette emitted one AnyIO deprecation warning. No test failures.
- T009 and T012 remain open for Docker validation. Compose and Docker files exist.
  Parsed YAML and checked volume and port mappings. Docker was unavailable.
  Ran T013 after substitute integration using two independent Uvicorn starts on
  one temporary file. Verified four paths, 60/40 balances, replay, conflict and
  refusal over HTTP. This does not verify volume retention across container recreation.
- T010-T011 (FR-009, VII-VIII). Workflow and README written. Checked job dependencies
  and built the static site with all four operations and local links validated.
- T014 remains open. Reviewed 20 scenarios and edge cases. Core wallet checks passed.
  US5, SC-005 and the delivery portions of FR-008/009 require Compose execution
  and hosted evidence for push and PR jobs, blocked deployment on failure and
  public Pages links after a successful default-branch push. No publication claimed.
