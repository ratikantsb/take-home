import sqlite3
from contextlib import contextmanager

from sqlalchemy import (
    CheckConstraint,
    Column,
    Integer,
    MetaData,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

metadata = MetaData()
accounts = Table(
    "accounts",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("balance_paise", Integer, nullable=False, server_default="0"),
    CheckConstraint("typeof(balance_paise) = 'integer' AND balance_paise >= 0"),
)
outcomes = Table(
    "outcomes",
    metadata,
    Column("key", Text, primary_key=True),
    Column("request", Text, nullable=False),
    Column("status", Integer, nullable=False),
    Column("body", Text, nullable=False),
    CheckConstraint("length(trim(key)) > 0"),
    CheckConstraint("status IN (200,201,404,409,422)"),
)


def make_engine(url):
    parsed = make_url(url)
    if (
        parsed.drivername not in ("sqlite", "sqlite+pysqlite")
        or parsed.database in (None, "", ":memory:", "file::memory:")
        or parsed.query.get("mode") == "memory"
    ):
        raise ValueError("DATABASE_URL requires file-backed SQLite")
    return create_engine(
        parsed,
        connect_args={
            "autocommit": sqlite3.LEGACY_TRANSACTION_CONTROL,
            "isolation_level": None,
            "timeout": 5.0,
            "check_same_thread": False,
        },
    )


@contextmanager
def writer(engine):
    with Session(engine) as session:
        with session.begin():
            # Reserve the writer before reading either keys or balances.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            yield session
