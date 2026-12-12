import pytest

MAX = 2**63 - 1


def error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]


def test_accounts(client):
    for i in (1, 2):
        r = client.post("/accounts", json={}, headers={"Idempotency-Key": str(i)})
        assert r.status_code == 201
        assert r.json() == {"id": i, "balance_paise": 0}
    r = client.post(
        "/accounts/1/deposits",
        json={"amount_paise": 125},
        headers={"Idempotency-Key": "credit"},
    )
    assert r.status_code == 200
    assert r.json() == {"id": 1, "balance_paise": 125}
    assert client.get("/accounts/1").json() == r.json()
    assert client.get("/accounts/2").json()["balance_paise"] == 0


def test_unknown(client, funded):
    error(client.get("/accounts/3"), 404, "account_not_found")
    error(
        funded("/accounts/3/deposits", "no", amount_paise=1), 404, "account_not_found"
    )
    error(client.get("/accounts/3"), 404, "account_not_found")
    for account in (0, -1, MAX + 1, "xyz"):
        error(client.get(f"/accounts/{account}"), 422, "invalid_request")


@pytest.mark.parametrize("values", [[], [" "], ["one", "two"]])
def test_invalid_key(client, values):
    headers = [("Idempotency-Key", v) for v in values]
    error(client.post("/accounts", json={}, headers=headers), 422, "invalid_request")
    error(client.get("/accounts/1"), 404, "account_not_found")


@pytest.mark.parametrize("amount", [0, -1, True, "1", 1.0, 0.1, None, MAX + 1])
def test_invalid_amounts(client, funded, amount):
    error(
        funded("/accounts/1/deposits", "x", amount_paise=amount), 422, "invalid_request"
    )
    error(
        funded("/transfers", "x", sender_id=1, recipient_id=2, amount_paise=amount),
        422,
        "invalid_request",
    )
    assert client.get("/accounts/1").json()["balance_paise"] == 100
    assert client.get("/accounts/2").json()["balance_paise"] == 0


def test_fields(funded):
    for path, body in [
        ("/accounts", {"id": 1}),
        ("/accounts/1/deposits", {}),
        ("/transfers", {"sender_id": True, "recipient_id": 2, "amount_paise": 1}),
    ]:
        error(funded(path, "x", **body), 422, "invalid_request")
    assert funded("/accounts/1/deposits", "x", amount_paise=1).status_code == 200


@pytest.mark.parametrize("amount", [40, 100])
def test_transfer(funded, client, amount):
    body = dict(sender_id=1, recipient_id=2, amount_paise=amount)
    response = funded("/transfers", "send", **body)
    assert response.status_code == 200
    assert response.json() == dict(
        **body, sender_balance_paise=100 - amount, recipient_balance_paise=amount
    )
    assert client.get("/accounts/1").json()["balance_paise"] == 100 - amount
    assert client.get("/accounts/2").json()["balance_paise"] == amount


@pytest.mark.parametrize(
    "sender,receiver,amount,status,code",
    [
        (1, 2, 101, 409, "insufficient_funds"),
        (1, 1, 1, 422, "self_transfer"),
        (1, 3, 1, 404, "account_not_found"),
        (3, 1, 1, 404, "account_not_found"),
    ],
)
def test_refusal(funded, client, sender, receiver, amount, status, code):
    response = funded(
        "/transfers",
        "send",
        sender_id=sender,
        recipient_id=receiver,
        amount_paise=amount,
    )
    error(response, status, code)
    assert client.get("/accounts/1").json()["balance_paise"] == 100
    assert client.get("/accounts/2").json()["balance_paise"] == 0


def test_overflow(funded, client):
    assert funded("/accounts/2/deposits", "fill", amount_paise=MAX).status_code == 200
    error(
        funded("/accounts/2/deposits", "extra", amount_paise=1), 422, "balance_overflow"
    )
    error(
        funded("/transfers", "send", sender_id=1, recipient_id=2, amount_paise=1),
        422,
        "balance_overflow",
    )
    assert client.get("/accounts/1").json()["balance_paise"] == 100
    assert client.get("/accounts/2").json()["balance_paise"] == MAX


def test_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]
    expected = {
        "/accounts": {"201", "409"},
        "/accounts/{id}": {"200", "404"},
        "/accounts/{id}/deposits": {"200", "404", "409"},
        "/transfers": {"200", "404", "409"},
    }
    assert paths.keys() == expected.keys()
    for path, statuses in expected.items():
        method = "get" if path == "/accounts/{id}" else "post"
        operation = paths[path][method]
        responses = operation["responses"]
        assert statuses | {"422", "500", "503"} <= responses.keys()
        assert "HTTPValidationError" not in str(responses["422"])
        if method == "post":
            assert any(
                p["name"].lower() == "idempotency-key" and p["required"]
                for p in operation["parameters"]
            )
