from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from smachno.domain import validate_page
from smachno.models import Address, Customer


def get_customer(session: Session, customer_id: int, *, include_deleted: bool = False) -> Customer | None:
    stmt = select(Customer).where(Customer.id == customer_id)
    if not include_deleted:
        stmt = stmt.where(Customer.deleted_at.is_(None))
    return session.scalar(stmt)


def lock_customer(session: Session, customer_id: int) -> Customer | None:
    stmt = select(Customer).where(Customer.id == customer_id).with_for_update()
    return session.scalar(stmt)


def get_address(session: Session, address_id: int) -> Address | None:
    return session.get(Address, address_id)


def list_active_customers(
    session: Session,
    created_after: datetime,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[Customer]:
    limit, offset = validate_page(limit, offset)
    stmt = (
        select(Customer)
        .where(Customer.deleted_at.is_(None), Customer.created_at > created_after)
        .order_by(Customer.created_at.desc(), Customer.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all())
