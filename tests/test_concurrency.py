"""US4: independent requests contending for one file-backed wallet."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from db import accounts, outcomes


def post(client, path, key, body):
    return client.post(path, headers={"Idempotency-Key": key}, json=body)


def deposit(key, amount):
    return "/accounts/1/deposits", key, {"amount_paise": amount}


def transfer(key, amount, sender=1, recipient=2):
    return (
        "/transfers",
        key,
        {"sender_id": sender, "recipient_id": recipient, "amount_paise": amount},
    )


def seed(client, *balances):
    for i, balance in enumerate(balances, 1):
        assert post(client, "/accounts", f"open-{i}", {}).json()["id"] == i
        if balance:
            assert (
                post(
                    client,
                    f"/accounts/{i}/deposits",
                    f"fund-{i}",
                    {"amount_paise": balance},
                ).status_code
                == 200
            )


def snapshot(client):
    with client.app.state.engine.connect() as conn:
        balances = conn.scalars(
            select(accounts.c.balance_paise).order_by(accounts.c.id)
        ).all()
        keys = set(conn.scalars(select(outcomes.c.key)))
    assert all(balance >= 0 for balance in balances)
    return balances, keys


def race(client, requests):
    before, keys = snapshot(client)
    gate = Barrier(len(requests), timeout=10)
    sessions = set()

    def record(session, transaction, connection):
        if connection.engine is client.app.state.engine:
            sessions.add(session)

    def send(request):
        gate.wait()
        return post(client, *request)

    event.listen(Session, "after_begin", record)
    try:
        with ThreadPoolExecutor(max_workers=len(requests)) as pool:
            replies = list(pool.map(send, requests))
    finally:
        event.remove(Session, "after_begin", record)
    assert len(sessions) == len(requests)
    after, stored = snapshot(client)
    assert stored == keys | {key for _, key, _ in requests}
    if all(path == "/transfers" for path, _, _ in requests):
        assert sum(before) == sum(after)
    return replies, after


@pytest.mark.parametrize("duplicate", [False, True])
def test_ten_transfers(client, duplicate):
    seed(client, 100, 0)
    requests = [transfer("same" if duplicate else str(i), 10) for i in range(10)]
    replies, balances = race(client, requests)
    assert all(r.status_code == 200 for r in replies)
    if duplicate:
        assert all(r.json() == replies[0].json() for r in replies)
        assert balances == [90, 10]
    else:
        assert sorted(r.json()["recipient_balance_paise"] for r in replies) == list(
            range(10, 101, 10)
        )
        assert balances == [0, 100]


def test_competing_debits(client):
    seed(client, 100, 0, 0)
    replies, balances = race(
        client, [transfer("a", 80), transfer("b", 80, recipient=3)]
    )
    assert sorted(r.status_code for r in replies) == [200, 409]
    for reply, balance in zip(replies, balances[1:]):
        if reply.status_code == 409:
            assert reply.json()["code"] == "insufficient_funds"
            assert balance == 0
        else:
            assert balance == 80
    assert balances[0] == 20


def test_opposite_transfers(client):
    seed(client, 100, 100)
    replies, balances = race(client, [transfer("a", 60), transfer("b", 40, 2, 1)])
    assert all(r.status_code == 200 for r in replies)
    assert balances == [80, 120]


def test_duplicate_creation(client):
    replies, balances = race(client, [("/accounts", "create", {})] * 2)
    assert all(r.status_code == 201 and r.json() == replies[0].json() for r in replies)
    assert balances == [0]


@pytest.mark.parametrize("key,amount,total", [("b", 25, 40), ("a", 15, 15)])
def test_deposits(client, key, amount, total):
    seed(client, 0)
    replies, balances = race(client, [deposit("a", 15), deposit(key, amount)])
    assert all(r.status_code == 200 for r in replies)
    assert balances == [total]


@pytest.mark.parametrize(
    "other,expected",
    [(deposit("race", 25), [125, 0]), (transfer("race", 40), [60, 40])],
)
def test_key_conflict(client, other, expected):
    seed(client, 100, 0)
    requests = [deposit("race", 15), other]
    replies, balances = race(client, requests)
    assert sorted(r.status_code for r in replies) == [200, 409]
    winner = next(i for i, reply in enumerate(replies) if reply.status_code == 200)
    assert replies[1 - winner].json()["code"] == "idempotency_conflict"
    assert balances == (expected if winner else [115, 0])
    assert post(client, *requests[winner]).json() == replies[winner].json()
    assert snapshot(client)[0] == balances


@pytest.mark.parametrize("phase", ["begin", "commit"])
def test_busy_retry(client, phase):
    seed(client, 100, 0)
    engine = client.app.state.engine
    before = snapshot(client)
    request = transfer("retry", 40)
    commits = []

    @event.listens_for(engine, "checkout")
    def shorten_wait(connection, *_):
        connection.execute("PRAGMA busy_timeout = 100")

    @event.listens_for(engine, "commit")
    def track_commit(connection):
        commits.append(connection)

    with closing(sqlite3.connect(engine.url.database, timeout=0)) as blocker:
        if phase == "begin":
            blocker.execute("BEGIN IMMEDIATE")
        else:
            # Rollback journal readers allow the debit but prevent commit.
            blocker.execute("BEGIN")
            blocker.execute("SELECT * FROM accounts").fetchall()
        reply = post(client, *request)
        assert reply.status_code == 503
        assert reply.json()["code"] == "database_busy"
        assert bool(commits) == (phase == "commit")
        blocker.rollback()
        blocker.execute("BEGIN EXCLUSIVE")  # No leaked writer lock.
        blocker.rollback()

    assert snapshot(client) == before
    first = post(client, *request)
    assert first.status_code == 200
    assert post(client, *request).json() == first.json()
    assert snapshot(client) == ([60, 40], before[1] | {"retry"})
