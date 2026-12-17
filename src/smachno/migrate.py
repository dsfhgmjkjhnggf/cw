"""Застосовує SQL-файли з каталогу migrations один раз кожен."""

from __future__ import annotations

import os
import time
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from smachno.db import database_url, ensure_database, make_engine


def migrations_dir() -> Path:
    configured = os.environ.get("MIGRATIONS_DIR")
    if configured:
        return Path(configured)
    cwd = Path.cwd() / "migrations"
    if cwd.is_dir():
        return cwd
    raise FileNotFoundError("Не знайдено каталог migrations. Запускайте команди з кореня проєкту.")


def split_sql(script: str) -> list[str]:
    statements: list[str] = []
    buffer: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            statement = "\n".join(buffer).strip().rstrip(";").strip()
            buffer = []
            if statement:
                statements.append(statement)
    tail = "\n".join(buffer).strip().rstrip(";").strip()
    if tail:
        statements.append(tail)
    return statements


def apply_migrations(engine: Engine) -> list[str]:
    applied_now: list[str] = []
    directory = migrations_dir()
    files = sorted(directory.glob("*.sql"))
    if not files:
        raise FileNotFoundError(f"У {directory} немає SQL-міграцій")

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename VARCHAR(255) PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        )
        rows = conn.execute(text("SELECT filename FROM schema_migrations")).scalars()
        applied = set(rows)

    for path in files:
        if path.name in applied:
            continue
        statements = split_sql(path.read_text(encoding="utf-8"))
        with engine.begin() as conn:
            for statement in statements:
                conn.execute(text(statement))
            conn.execute(
                text("INSERT INTO schema_migrations (filename) VALUES (:name)"),
                {"name": path.name},
            )
        applied_now.append(path.name)
    return applied_now


def connect_with_retry(url: str | None = None, attempts: int = 30) -> Engine:
    target = url or database_url()
    last: Exception | None = None
    for _ in range(attempts):
        try:
            ensure_database(target)
            engine = make_engine(target)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return engine
        except OperationalError as exc:
            last = exc
            time.sleep(1)
    raise SystemExit(f"База даних недоступна: {last}")
