import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from smachno.db import ensure_database, make_engine, test_database_url, truncate_domain
from smachno.migrate import apply_migrations


@pytest.fixture(scope="session")
def engine():
    url = test_database_url()
    try:
        ensure_database(url)
        db_engine = make_engine(url)
        with db_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        apply_migrations(db_engine)
    except OperationalError as exc:
        pytest.exit(
            "PostgreSQL недоступний. Запустіть базу: docker compose up -d db\n" + str(exc),
            returncode=1,
        )
    yield db_engine
    db_engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables(engine):
    with Session(engine) as session:
        truncate_domain(session)
    yield
    with Session(engine) as session:
        truncate_domain(session)


@pytest.fixture
def session(engine):
    db = Session(engine, expire_on_commit=False)
    try:
        yield db
    finally:
        db.rollback()
        db.close()
