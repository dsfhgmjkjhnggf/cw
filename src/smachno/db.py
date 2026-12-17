"""Підключення до PostgreSQL."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

_DB_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_engine: Engine | None = None


def database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://smachno:smachno@localhost:5432/smachno",
    )


def test_database_url() -> str:
    return os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://smachno:smachno@localhost:5432/smachno_test",
    )


def make_engine(url: str | None = None) -> Engine:
    engine = create_engine(url or database_url(), pool_pre_ping=True)

    @event.listens_for(engine, "connect")
    def _set_utc(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("SET TIME ZONE 'UTC'")
        cursor.close()

    return engine


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def ensure_database(url: str) -> None:
    target = make_url(url)
    name = target.database
    if name is None or not _DB_NAME.fullmatch(name):
        raise RuntimeError(f"Некоректна назва бази: {name}")
    admin = create_engine(
        target.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": name},
            ).scalar()
            if exists is None:
                conn.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        admin.dispose()


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    engine = make_engine(url) if url is not None else get_engine()
    session = Session(engine, expire_on_commit=False)
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        if url is not None:
            engine.dispose()


TRUNCATE_DOMAIN_SQL = """
TRUNCATE TABLE
    order_items,
    orders,
    product_price_history,
    products,
    categories,
    addresses,
    customers
RESTART IDENTITY CASCADE
"""


def truncate_domain(session: Session) -> None:
    session.execute(text(TRUNCATE_DOMAIN_SQL))
    session.commit()


def postgres_is_up(url: str) -> bool:
    engine = make_engine(url)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False
    finally:
        engine.dispose()
