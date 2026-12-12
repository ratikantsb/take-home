# Wallet data model

## Persistent tables

| Table | Field | Constraint or meaning |
|---|---|---|
| accounts | id | SQLite INTEGER PRIMARY KEY, generated positive identifier |
| accounts | balance_paise | INTEGER NOT NULL DEFAULT 0, CHECK(typeof(balance_paise) = 'integer' AND balance_paise >= 0) |
| outcomes | key | TEXT PRIMARY KEY NOT NULL, binary comparison, CHECK(length(trim(key)) > 0) |
| outcomes | request | TEXT NOT NULL, canonical JSON of operation, path ID and validated body |
| outcomes | status | INTEGER NOT NULL, CHECK(status IN (200,201,404,409,422)) |
| outcomes | body | TEXT NOT NULL, serialized validated response JSON |

SQLite integers have a signed 64-bit ceiling. Validate strictly before binding.
Canonicalize with sorted field names and compact separators. Keep key values global,
immutable and unexpired. No additional index is needed for primary-key access.

## Relationships and transitions

Creation yields one account at zero. A deposit credits one existing account. A
transfer relates two distinct accounts and subtracts and adds the same amount.
These operations need no separate history tables. Outcomes contain snapshots,
including requests for nonexistent accounts, so their IDs cannot require foreign keys.

1. Validate the [wire contract](contracts/http.md). Invalid structure leaves storage alone.
2. Reserve the writer as in [research](research.md). Look up the key first. Return a
   matching outcome or conflict without writing. Never recompute a stored balance.
3. For a new key, evaluate business rules before writes. Record a refusal alone if
   needed. Otherwise insert the account or update balances. Require debit balance
   >= amount and credit balance <= maximum minus amount in both checks and update
   predicates. Require one affected row per update. Read final values in the same
   session using Core statements to avoid stale ORM objects.
4. Serialize the receipt, insert the outcome and commit once. Respond from the
   snapshot only after success. No helper commits. Errors during either update,
   serialization or outcome insertion abort the entire unit. Retry an uncertain
   result with the original key. The durable state is either absent or complete.

Reads use new sessions and never expose uncommitted changes. Conservation assertions
compare totals before and after a transfer batch without external credits. Separate
reads straddling a commit do not represent a single snapshot.
