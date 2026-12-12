# Feature Specification: Wallet Service

**Feature Branch**: `001-wallet-service` (feature identifier only)
**Created**: 2026-12-12
**Status**: Draft
**Input**: Provide a persistent wallet REST API with safe transfers, repeatable requests,
and a reproducible public submission.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Open and fund an account (Priority: P1)

A caller needs a stable account identifier and an exact balance in paise.

**Why this priority**: Callers need a funded account before they can send money.

**Independent Test**: Open two accounts, fund one, and read both balances.

**Acceptance Scenarios**:

1. **Given** two new request keys, **When** the caller opens two accounts, **Then** each
   receives a distinct identifier and a zero balance.
2. **Given** two empty accounts, **When** the caller deposits 125 paise into A, **Then**
   the receipt and subsequent read show 125 for A and a separate read shows zero for B.
3. **Given** an unknown account, **When** a caller reads or funds it, **Then** the service
   reports a missing account and creates nothing.

### User Story 2 - Move money safely (Priority: P1)

A sender needs a transfer to move the exact amount or leave both accounts untouched.

**Why this priority**: Partial transfers can permanently lose funds.

**Independent Test**: Start each case with A holding 100 paise and B holding 20.

**Acceptance Scenarios**:

1. **Given** those balances, **When** A sends B 40, **Then** A holds 60 and B holds 60.
2. **Given** those balances, **When** A sends B exactly 100, **Then** A holds zero and B holds 120.
3. **Given** those balances, **When** A attempts to send 101, sends to itself, or names a
   missing recipient, **Then** each refusal explains why and preserves 100 and 20.
4. **Given** a transfer in progress, **When** processing fails before completion, **Then**
   neither side changes and no success is recorded.

### User Story 3 - Retry without duplicating money (Priority: P1)

A caller who loses a response needs to recover the original outcome after reconnecting.

**Why this priority**: An uncertain outcome must never cause a second charge.

**Independent Test**: Repeat each mutation with its original key before and after restart.

**Acceptance Scenarios**:

1. **Given** a completed creation, deposit, or transfer, **When** the caller repeats it
   with the same key, **Then** the original status and body return with no new effect.
2. **Given** a used key, **When** the operation, account, direction, or amount changes,
   **Then** the caller receives HTTP 409 and the original outcome remains available.
3. **Given** a deposit of 100 followed by a transfer of 40, **When** the service restarts
   and the caller retries both, **Then** both original receipts return and the sender
   still holds 60. The recipient retains the 40.
4. **Given** an insufficient-funds refusal, **When** the sender adds funds and retries
   the refused request with its old key, **Then** the refusal repeats. A new key permits
   a fresh attempt.

### User Story 4 - Submit overlapping requests (Priority: P1)

Independent callers need every accepted change to count exactly once.

**Why this priority**: Individually valid requests can jointly exceed available funds.

**Independent Test**: Release independent callers together against the same accounts.
Use fresh keys except where duplicates are specified.

**Acceptance Scenarios**:

1. **Given** A holds 100 and B holds zero, **When** ten concurrent transfers each send
   10 from A to B, **Then** all succeed and the final balances are zero and 100.
2. **Given** A holds 100 and B and C hold zero, **When** B and C each compete to receive
   80 from A, **Then** exactly one transfer succeeds, A retains 20 and only one recipient gains 80.
3. **Given** the first starting balances, **When** ten callers send the same 10-paise
   transfer with one key, **Then** all receive the same result and balances are 90 and 10.
4. **Given** an empty account, **When** two deposits of 15 and 25 overlap, **Then**
   distinct keys yield 40. With one shared key, one succeeds and one conflicts, leaving
   only the winning amount.
5. **Given** A holds 100 and B zero, **When** a deposit of 15 to A and a transfer of
   40 from A to B race with one key, **Then** one succeeds and the other returns 409.
   Balances are either 115/0 or 60/40. Retrying the winner repeats its receipt only.
6. **Given** a lock prevents a new transfer from starting or committing, **When** the
   wait expires, **Then** return 503 with no changes or new outcome. After release,
   retrying the same key succeeds once and subsequent attempts replay the receipt.

### User Story 5 - Evaluate the submission (Priority: P2)

A reviewer needs to run the service and check its documented behavior independently.

**Why this priority**: Reviewers need reproducible evidence once the core flows work.

**Independent Test**: Follow the README from a clean checkout and inspect publication results.

**Acceptance Scenarios**:

1. **Given** documented prerequisites, **When** a reviewer runs `docker compose up --build`,
   **Then** the wallet examples work and recreating the container with the same volume
   preserves balances and replay results.
2. **Given** a push or pull request, **When** GitHub Actions runs, **Then** lint and test
   results are visible. Failed checks leave published documentation unchanged.
3. **Given** successful default-branch checks, **When** publication completes, **Then**
   visitors can read the current specification and static OpenAPI reference on GitHub Pages
   without starting the service.

### Edge Cases

- Reject missing amounts, zero, negatives, fractions, decimal representations, strings,
  booleans and amounts that would overflow a balance. Never round or partially credit.
- Reject missing or blank mutation keys without side effects. Reads require no key.
- Reject a missing sender just like a missing recipient. An interrupted response after
  completion must be recoverable by retrying the original key.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Callers MUST be able to create zero-balance accounts and read the latest
  committed balance by unique identifier.
- **FR-002**: Deposits MUST increase only the named existing account by the exact amount.
  Deposits and transfers MUST accept only positive integer paise.
- **FR-003**: Transfers MUST move funds between distinct existing accounts in one
  indivisible change. Refuse insufficient funds. Never expose a partial result.
- **FR-004**: Overlapping operations MUST have the effect of some sequential ordering,
  with no lost updates, negative balances or change in total funds from transfers.
- **FR-005**: Every mutation MUST require an `Idempotency-Key`. Equivalent requests
  sharing a key MUST replay the original completed status and body even when simultaneous.
  A lock timeout (503) is transient. It MUST leave any prior result intact and MUST
  NOT consume a new key. Retry the identical request with the same key after contention.
  Different operations or payloads sharing a key MUST conflict with HTTP 409.
- **FR-006**: A successful change and its replay result MUST become permanent together.
  Accounts, balances and completed outcomes MUST survive restarts.
- **FR-007**: Document inputs, results and statuses for all four operations. Errors MUST
  include a stable reason code and readable message distinguishing invalid input,
  missing accounts, insufficient funds and key conflicts.
- **FR-008**: Provide one-command startup with persistent storage and automated tests
  covering Stories 1-4 and the edge cases. Run lint and tests on every push and pull request.
- **FR-009**: Keep the specification, plan and single task queue public. Publish static
  specifications and API documentation only after successful default-branch checks.
  Document setup, examples, testing, decisions, limitations, completed and unfinished work,
  and one meaningful improvement under "What I Would Do Differently".

### Key Entities

- **Account**: A unique identifier and a nonnegative balance in paise.
- **Deposit**: An external credit to one account.
- **Transfer**: A matched debit and credit for one amount between two accounts.
- **Request outcome**: A key associated with an operation, its inputs and the original result.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A reviewer can open two accounts, deposit, transfer and verify both balances
  using only the published examples, without assistance.
- **SC-002**: Every refused or interrupted uncompleted transfer changes zero balances.
  Every successful transfer preserves the combined balance to the paise.
- **SC-003**: All ten distinct transfers in Story 4 succeed. Competing debits produce
  exactly one winner and no negative balance.
- **SC-004**: Ten simultaneous identical submissions produce one effect and ten matching
  completed results in US4 scenario 3. In the forced timeout case, retry after release.
  Replaying completed requests after a restart produces zero additional changes.
- **SC-005**: One documented command starts the service. A reviewer can inspect both
  public documents without running it and verify that a failed check prevents publication.

## Assumptions

- Use one feature and one implementation queue. Target a working submission within one
  hour. Exclude authentication, frontend, message queues and additional business features.
- Keys are case-sensitive, global and retained indefinitely. Equivalent inputs have the
  same operation, account identifiers and values regardless of field order or whitespace
  outside values. Creation needs no caller-supplied account data.
- Well-formed business refusals consume the key. Malformed requests and failures before
  completion leave a fresh key available. Use 201 for creation, 200 for other successes,
  422 for invalid input or self-transfer, 404 for missing accounts and 409 for insufficient
  funds or key conflicts. Reason codes distinguish the two conflicts.
- Amounts and balances are capped at 9,223,372,036,854,775,807 paise. Reject overflow
  as invalid input. Deposits are the only source of new funds.
- Restart recovery assumes retained storage. Publication depends on repository access
  and Pages permissions. Pages hosts static content only. External hosting is optional.
