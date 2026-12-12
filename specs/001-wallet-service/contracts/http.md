# Wallet HTTP contract

Use JSON objects. All listed fields are required. Forbid extra fields. Account IDs
are positive integers. Monetary fields are integer paise, at most 9223372036854775807.
Inputs must be positive JSON integers. Reject strings, booleans, nulls and decimal
tokens including 1.0. Balances may be zero.

| Operation | Request body | Success and example body |
|---|---|---|
| POST /accounts | `{}` | 201 `{"id":1,"balance_paise":0}` |
| GET /accounts/{id} | none | 200 `{"id":1,"balance_paise":100}` |
| POST /accounts/{id}/deposits | `{"amount_paise":100}` | 200 `{"id":1,"balance_paise":100}` |
| POST /transfers | `{"sender_id":1,"recipient_id":2,"amount_paise":40}` | 200 `{"sender_id":1,"recipient_id":2,"amount_paise":40,"sender_balance_paise":60,"recipient_balance_paise":40}` |

Require one nonblank `Idempotency-Key` header on every POST. Use case-sensitive
values after HTTP whitespace trimming. GET ignores keys. Replays return the original
status and JSON body, including historical balances. For a valid request, check key
conflict before business rules. A different operation, path ID or validated field
value conflicts. For simultaneous conflicting requests the first committed result wins.

A 503 is transient. Roll back or discard the failed transaction before responding.
Never store the 503 or overwrite a prior outcome. After contention clears, resend
the identical request with the same key to recover the original result or complete
the operation once. After an uncertain 500, also retry with the original key.

## Error contract

Every error has the shape `{"code":"insufficient_funds","message":"Insufficient funds"}`.
Codes are stable. Apply the following checks in order where relevant.

| HTTP | Code | Applies to | Store as new outcome |
|---|---|---|---|
| 422 | invalid_request | Invalid path, body or missing, blank or repeated key | No |
| 409 | idempotency_conflict | Any POST reusing a key for different inputs | No |
| 422 | self_transfer | Matching sender and recipient | Yes |
| 404 | account_not_found | Missing account on read, deposit or either transfer side | POST only |
| 409 | insufficient_funds | Amount exceeds sender balance | Yes |
| 422 | balance_overflow | Deposit or transfer exceeds recipient capacity | Yes |
| 503 | database_busy | Lock timeout, retry with the same key | No |
| 500 | internal_error | Unexpected failure, retry with the same key | No |

Bound IDs to the same maximum as amounts. Normalize validation errors into this
envelope. Never disclose SQL or credentials. Document all applicable statuses and
schemas in FastAPI OpenAPI, including the custom 422 response. Test the generated
schema against this contract. Only these four business operations are in scope.
