import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from db import outcomes
from main import create_app

SEND = {"sender_id": 1, "recipient_id": 2, "amount_paise": 40}


def balances(client):
    return [client.get(f"/accounts/{i}").json()["balance_paise"] for i in (1, 2)]


def test_replay_across_restart(database_url):
    requests = [
        ("/accounts", "a", {}, 201),
        ("/accounts", "b", {}, 201),
        ("/accounts/1/deposits", "credit", {"amount_paise": 100}, 200),
        ("/transfers", "transfer", SEND, 200),
    ]

    def issue(client):
        receipts = []
        for path, key, body, status in requests:
            response = client.post(path, json=body, headers={"Idempotency-Key": key})
            assert response.status_code == status
            receipts.append(response.json())
        return receipts

    with TestClient(create_app(database_url)) as client:
        original = issue(client)
        assert issue(client) == original
    with TestClient(create_app(database_url)) as client:
        assert balances(client) == [60, 40]
        assert issue(client) == original
        assert balances(client) == [60, 40]
        assert client.get("/accounts/3").status_code == 404


def test_global_key(funded, client):
    sent = funded("/transfers", "send", **SEND)
    assert sent.status_code == 200
    for path, key, payload in [
        ("/accounts", "send", {}),
        ("/transfers", "send", dict(SEND, amount_paise=1)),
        ("/transfers", "send", dict(SEND, sender_id=2, recipient_id=1)),
        ("/accounts/2/deposits", "fund", {"amount_paise": 100}),
    ]:
        r = funded(path, key, **payload)
        assert r.status_code == 409
        assert r.json()["code"] == "idempotency_conflict"
    replay = funded("/transfers", "send", **dict(reversed(SEND.items())))
    assert replay.status_code == 200 and replay.json() == sent.json()
    assert balances(client) == [60, 40]


def test_replay_refusal(funded, client):
    request = dict(SEND, amount_paise=101)
    refused = funded("/transfers", "attempt", **request)
    assert refused.status_code == 409
    assert funded("/accounts/1/deposits", "more", amount_paise=1).status_code == 200
    retry = funded("/transfers", "attempt", **request)
    assert retry.status_code == 409 and retry.json() == refused.json()
    assert balances(client) == [101, 0]
    assert funded("/transfers", "Attempt", **request).status_code == 200
    assert balances(client) == [0, 101]


@pytest.mark.parametrize("stage", ["credit", "outcome"])
def test_atomic_failure(stage, app, client, funded):
    engine = app.state.engine
    writes = []

    def fail(conn, cursor, statement, parameters, context, many):
        sql = statement.lower()
        if sql.startswith("update accounts"):
            writes.append(sql)
        if (stage == "credit" and len(writes) == 2) or (
            stage == "outcome" and sql.startswith("insert into outcomes")
        ):
            raise RuntimeError("injected failure")

    event.listen(engine, "before_cursor_execute", fail)
    try:
        r = funded("/transfers", "x", **SEND)
    finally:
        event.remove(engine, "before_cursor_execute", fail)
    assert len(writes) == 2 and r.status_code == 500
    assert r.json()["code"] == "internal_error"
    assert balances(client) == [100, 0]
    with engine.connect() as conn:
        assert conn.scalar(select(outcomes.c.key).where(outcomes.c.key == "x")) is None
    assert funded("/transfers", "x", **SEND).status_code == 200
    assert balances(client) == [60, 40]
