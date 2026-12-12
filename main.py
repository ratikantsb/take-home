import json
import os
import sqlite3
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from db import accounts, make_engine, metadata, outcomes, writer

MAX = 2**63 - 1
Positive = Annotated[int, Field(strict=True, gt=0, le=MAX)]
AccountId = Annotated[int, Path(gt=0, le=MAX)]
Key = Annotated[str, Header(alias="Idempotency-Key")]


class CreateAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Deposit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_paise: Positive


class Transfer(Deposit):
    sender_id: Positive
    recipient_id: Positive


class Account(BaseModel):
    id: Positive
    balance_paise: int = Field(ge=0, le=MAX)


class Receipt(Transfer):
    sender_balance_paise: int = Field(ge=0, le=MAX)
    recipient_balance_paise: int = Field(ge=0, le=MAX)


class Error(BaseModel):
    code: str
    message: str


def errors(*statuses):
    return {status: {"model": Error} for status in (*statuses, 422, 500, 503)}


def invalid():
    return JSONResponse(
        {"code": "invalid_request", "message": "Invalid path, body or Idempotency-Key"},
        422,
    )


def balance(session, account_id):
    return session.scalar(
        select(accounts.c.balance_paise).where(accounts.c.id == account_id)
    )


def apply_change(session, body, account_id):
    if isinstance(body, CreateAccount):
        new_id = session.execute(accounts.insert()).inserted_primary_key[0]
        return 201, Account(id=new_id, balance_paise=0)

    amount = body.amount_paise
    transfer = isinstance(body, Transfer)
    target = body.recipient_id if transfer else account_id
    if transfer and body.sender_id == target:
        return 422, Error(code="self_transfer", message="Accounts must differ")

    credit = balance(session, target)
    debit = balance(session, body.sender_id) if transfer else None
    if credit is None or (transfer and debit is None):
        return 404, Error(code="account_not_found", message="Account not found")
    if transfer and debit < amount:
        return 409, Error(code="insufficient_funds", message="Insufficient funds")
    if credit > MAX - amount:
        return 422, Error(code="balance_overflow", message="Balance exceeds limit")

    # Any failed guard after this point must abort both updates.
    c = accounts.c
    if transfer:
        result = session.execute(
            accounts.update()
            .where(c.id == body.sender_id, c.balance_paise >= amount)
            .values(balance_paise=c.balance_paise - amount)
        )
        if result.rowcount != 1:
            raise RuntimeError("Debit failed")
    result = session.execute(
        accounts.update()
        .where(c.id == target, c.balance_paise <= MAX - amount)
        .values(balance_paise=c.balance_paise + amount)
    )
    if result.rowcount != 1:
        raise RuntimeError("Credit failed")
    if transfer:
        return 200, Receipt(
            **body.model_dump(),
            sender_balance_paise=debit - amount,
            recipient_balance_paise=credit + amount,
        )
    return 200, Account(id=target, balance_paise=credit + amount)


def mutate(request, key, body, account_id=None):
    key = key.strip(" \t")
    if not key or len(request.headers.getlist("idempotency-key")) != 1:
        return invalid()
    fingerprint = json.dumps(
        [request.scope["route"].path, account_id, body.model_dump()], sort_keys=True
    )
    with writer(request.app.state.engine) as session:
        saved = session.execute(outcomes.select().where(outcomes.c.key == key)).first()
        if saved:
            if saved.request != fingerprint:
                return JSONResponse(
                    {
                        "code": "idempotency_conflict",
                        "message": "Key already used for different inputs",
                    },
                    409,
                )
            status, content = saved.status, saved.body
        else:
            status, receipt = apply_change(session, body, account_id)
            content = receipt.model_dump_json()
            session.execute(
                outcomes.insert().values(
                    key=key, request=fingerprint, status=status, body=content
                )
            )
    return Response(content, status, media_type="application/json")


def create_app(database_url=None):
    @asynccontextmanager
    async def lifespan(app):
        engine = make_engine(
            database_url or os.getenv("DATABASE_URL", "sqlite:///./wallet.db")
        )
        app.state.engine = engine
        try:
            metadata.create_all(engine)
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Wallet Service", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return invalid()

    @app.middleware("http")
    async def handle_failures(request, call_next):
        try:
            return await call_next(request)
        except OperationalError as exc:
            if (getattr(exc.orig, "sqlite_errorcode", 0) & 255) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            ):
                return JSONResponse(
                    {"code": "database_busy", "message": "Retry with the same key"}, 503
                )
        except Exception:
            pass
        return JSONResponse(
            {"code": "internal_error", "message": "Request failed"}, 500
        )

    @app.post(
        "/accounts", status_code=201, response_model=Account, responses=errors(409)
    )
    def create(request: Request, key: Key, body: CreateAccount):
        return mutate(request, key, body)

    @app.get("/accounts/{id}", response_model=Account, responses=errors(404))
    def read(id: AccountId):
        with Session(app.state.engine) as session:
            value = balance(session, id)
        if value is None:
            return JSONResponse(
                {"code": "account_not_found", "message": "Account not found"}, 404
            )
        return Account(id=id, balance_paise=value)

    @app.post(
        "/accounts/{id}/deposits", response_model=Account, responses=errors(404, 409)
    )
    def deposit(request: Request, id: AccountId, key: Key, body: Deposit):
        return mutate(request, key, body, id)

    @app.post("/transfers", response_model=Receipt, responses=errors(404, 409))
    def transfer(request: Request, key: Key, body: Transfer):
        return mutate(request, key, body)

    return app


app = create_app()
