# Wallet Service design review

## Transaction ownership

**Decision** Use synchronous FastAPI handlers, one SQLAlchemy 2 Session per request and
one engine per application. For SQLite set Python 3.12 sqlite3 connection arguments
`autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL`, `isolation_level=None`, `timeout=5.0`.
The timeout installs the busy handler on each connection. Inside a fresh Session.begin()
issue `BEGIN IMMEDIATE` as the first SQL for every POST. Let the context commit or roll
back. Close the session on every path. GET uses a single short SELECT. Initialize tables
at startup before accepting traffic.

**Rationale** A logical session transaction alone does not reserve a writer. Reserving
before any read makes a waiting writer see the preceding committed result. A deferred
read followed by a lock upgrade can fail immediately. A timeout bounds waiting for
contention, without guaranteeing eventual success. Keep the default journal and avoid
long reads. Readers can delay commit. On busy at begin, write or commit, ensure rollback
or discard the connection before returning 503. Never send success before commit.

**Alternatives** Avoid a global begin hook that locks reads, driver-managed always-open
transactions that collide with explicit BEGIN, and process locks that miss other workers.
WAL still has one writer. Revisit only if measured reader contention warrants it.

Sources include [Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html#sqlite3.connect),
[SQLAlchemy transaction control](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#transactions-with-sqlite-and-the-sqlite3-driver)
and [SQLite transactions](https://www.sqlite.org/lang_transaction.html).

## Failure analysis

| Challenge | Decision and rationale | Verification |
|---|---|---|
| Two writers see an absent key | Look up only after reserving the writer. A unique key is the final guard. | Race equal keys and differing payloads across independent sessions. |
| Overdraft or lost deposit | Read under reservation, precheck both balances and apply guarded arithmetic updates. Require one affected row each. | Race two debits of 80 against 100 and deposits of 15 and 25. |
| Credit fails after debit | Raise through the transaction boundary. Never convert a failed second update into a committed refusal. | Inject a credit failure and retry the same key. |
| Outcome insert fails | Roll back all effects. A separate key commit could strand a charge or an orphan key. | Fail the insert and verify unchanged balances and absent key. |
| Refusal changes on retry | Return a stored error value through normal commit. Raising inside would erase it. | Fund after refusal and replay. |
| Response lost after commit | Persist validated response before commit and replay it without recalculation. | Restart and retry after intervening changes. |
| Lock outlasts timeout | Report retryable contention. Never cache a transient failure. | Hold an external writer past timeout, release and retry. |
| Credit exceeds integer range | Check headroom before addition. SQLite can promote overflow to real. | Test maximum plus one and a full recipient. |

Use [strict Pydantic validation](https://docs.pydantic.dev/latest/concepts/strict_mode/)
and [SQLite arithmetic rules](https://sqlite.org/lang_expr.html#operators_and_parse_affecting_attributes).
Prefer storing canonical input over a hash or a separately committed pending state.
No background reconciliation, ledger, distributed lock or automatic retry loop is needed.

## Future engines

**Decision** Ship SQLite only. Fail clearly on unsupported URLs. SQLAlchemy isolates
connection configuration but cannot make the locking protocol portable.

**Rationale** On [PostgreSQL](https://www.postgresql.org/docs/current/explicit-locking.html)
or [MySQL InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-locking-reads.html),
claim a unique key inside the transaction before touching accounts. On duplicate, roll
back and read the winner in a fresh transaction to avoid stale snapshots or an aborted
transaction. Lock existing accounts by primary key in ascending order with separate
SELECT FOR UPDATE statements. Retry deadlocks or serialization failures as whole
transactions with the same key and a bounded retry budget. Verify isolation, key
collation, constraints and contention tests on each engine first.

**Alternative** Locking account rows alone misses concurrent creations and duplicate
keys used on unrelated accounts. A locking read on a missing key is insufficient.

## Delivery

**Decision** Use a single gated workflow and a small static export of FastAPI's
[generated schema](https://fastapi.tiangolo.com/how-to/extending-openapi/) and rendered
Markdown. Use relative links under the project URL.

**Rationale** [Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
support artifact deployment after checks. A running API host or separate publishing
branch would add setup without improving the review experience.
