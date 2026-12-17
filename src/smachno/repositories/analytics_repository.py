from sqlalchemy import text
from sqlalchemy.orm import Session

from smachno.queries import (
    CUSTOMER_VALUE_SQL,
    DEFAULT_MIN_REVENUE_CENTS,
    DEFAULT_MIN_SPENT_CENTS,
    DEFAULT_TOP_N,
    MONTHLY_REVENUE_SQL,
    TOP_PRODUCTS_SQL,
)


def _rows(session: Session, sql: str, params: dict) -> list[dict]:
    result = session.execute(text(sql), params).mappings().all()
    return [dict(row) for row in result]


def monthly_revenue_by_category(
    session: Session,
    *,
    min_revenue_cents: int = DEFAULT_MIN_REVENUE_CENTS,
) -> list[dict]:
    return _rows(session, MONTHLY_REVENUE_SQL, {"min_revenue_cents": min_revenue_cents})


def top_products_by_category(session: Session, *, top_n: int = DEFAULT_TOP_N) -> list[dict]:
    return _rows(session, TOP_PRODUCTS_SQL, {"top_n": top_n})


def customer_value(session: Session, *, min_spent_cents: int = DEFAULT_MIN_SPENT_CENTS) -> list[dict]:
    return _rows(session, CUSTOMER_VALUE_SQL, {"min_spent_cents": min_spent_cents})
