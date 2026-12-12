<!--
Sync Impact Report
Version change: unratified scaffold → 1.0.0
Modified principles: none previously adopted.
Added principles: I. Simplicity First, II. Financial Correctness,
III. Idempotency and API Contracts, IV. Persistence and Database Portability,
V. Testing and Quality, VI. Parallel and Spec-Driven Delivery,
VII. Execution, CI/CD and Public Documentation, VIII. Documentation and Transparency.
Added sections: Delivery Priorities and Compliance Review. Governance rules established.
Removed sections: none.
Deferred items: none. [P] is the literal Spec Kit parallel task marker.
Remove this report after review and before committing.
-->
# Wallet Service Constitution

## Core Principles

### I. Simplicity First

Build one small REST API using Python, FastAPI, SQLAlchemy, and Pydantic. Maintain one
feature specification and one implementation queue. Target a functional submission within
one hour. Prefer readable, maintainable code and the smallest working implementation.
Exclude microservices, message brokers, authentication, frontend applications, and
speculative abstractions.

### II. Financial Correctness (NON-NEGOTIABLE)

- Store all money as integer paise. Never use floating-point arithmetic for money.
- Accept only positive integer amounts for deposits and transfers. Reject self-transfers.
- Keep every balance nonnegative. Enforce critical invariants in the database wherever
  practical, including a nonnegative balance constraint.
- Debit the sender and credit the recipient in one atomic database transaction. A failed
  transfer must leave both balances unchanged.
- Prevent lost updates, overdrafts, and unintended creation or destruction of money under
  concurrency. Every transfer must preserve total funds.

### III. Idempotency and API Contracts

- Require the `Idempotency-Key` header on every mutating endpoint. Persist keys under a
  database uniqueness constraint. Commit each successful mutation and its record atomically.
- For the same key, operation, and equivalent payload, return the original result without
  repeating the mutation. Return HTTP 409 if the operation or payload differs.
- Define explicit request and response schemas, HTTP status codes, and consistent error
  responses. Generate OpenAPI documentation through FastAPI.

### IV. Persistence and Database Portability

Default to file-backed SQLite configured through `DATABASE_URL`. Use SQLAlchemy for
database access to allow future PostgreSQL and MySQL adoption. Handle SQLite transactions
and write locks explicitly. Document database-specific concurrency behavior and claim
compatibility only for verified databases. Preserve application data and idempotency
records across restarts. Never commit database files, credentials, or secrets.

### V. Testing and Quality (NON-NEGOTIABLE)

- Use pytest to verify successful transfers, insufficient funds, idempotent replay,
  conflicting keys, and persistence across restarts.
- Run concurrent transfers through independent database sessions sharing one file-backed
  database. Include competing debits that together exceed the available balance.
  Assert that total funds remain unchanged and no balance becomes negative.
- Test concurrent requests with the same idempotency key and verify a single mutation.
- Prioritize correctness over arbitrary coverage targets. Run linting and tests before
  declaring implementation complete.

### VI. Parallel and Spec-Driven Delivery

Use Spec Kit for specification, planning, task generation, and implementation of the sole
feature, `001-wallet-service`. Use Codex for implementation and Spec Kit Aide to track
progress. Establish API contracts and database foundations before dependent work.
Keep tasks small, independently verifiable, and explicit about dependencies. Mark only
independent tasks with `[P]` for parallel execution. Avoid concurrent edits to the same file.

### VII. Execution, CI/CD and Public Documentation

Document `docker compose up --build` as the single startup command. Persist the SQLite
database in a Docker volume. Run linting and tests through GitHub Actions on pushes and
pull requests. After successful CI on the default branch, publish static OpenAPI
documentation and project specifications to GitHub Pages. GitHub Pages serves static
content only. External API deployment is optional and must never block submission.

### VIII. Documentation and Transparency

Keep the README concise. Cover setup, execution, testing, API examples, architecture
decisions, and limitations. Include a section titled "What I Would Do Differently" with
one meaningful improvement. An optional note may relate wallet correctness patterns to
inspection or channel APIs.

Retain Spec Kit specifications, plans, and tasks in the public repository. Document
completed work and unfinished requirements. Never fabricate test results, deployment
status, or completion claims.

## Delivery Priorities

Financial correctness, persistence, and automated tests take precedence over optional
features. If time runs short, cut optional scope and disclose outstanding requirements.

## Compliance Review

Check the specification, plan, task queue, and implementation against all eight principles
at each corresponding review. Record deviations, their justification, and corrective
actions in the affected artifact. Documentation alone cannot waive a non-negotiable rule.

## Governance

This constitution governs all specifications, plans, tasks, and implementations.
Propose amendments through a pull request describing the rationale, affected principles,
and migration steps. Obtain maintainer approval before adoption. Update the version and
last amended date on adoption, preserving the original ratification date.

Use semantic versioning. Increment MAJOR for incompatible changes or principle removals,
MINOR for new principles or materially expanded guidance, and PATCH for clarifications
that preserve existing obligations.

**Version**: 1.0.0 | **Ratified**: 2026-12-12 | **Last Amended**: 2026-12-12
