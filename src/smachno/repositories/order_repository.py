from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from smachno.domain import ALLOWED_TRANSITIONS, validate_page
from smachno.exceptions import ValidationError
from smachno.models import Customer, Order, OrderItem


@dataclass(frozen=True)
class OrderListItem:
    order_id: int
    status: str
    customer_name: str
    created_at: datetime


def lock_order(session: Session, order_id: int) -> Order | None:
    stmt = select(Order).where(Order.id == order_id).with_for_update()
    return session.scalar(stmt)


def list_items(session: Session, order_id: int) -> list[OrderItem]:
    stmt = select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)
    return list(session.scalars(stmt).all())


def get_order_graph(session: Session, order_id: int) -> Order | None:
    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items),
            joinedload(Order.customer),
            joinedload(Order.address),
        )
    )
    return session.execute(stmt).unique().scalar_one_or_none()


def list_orders_by_status(
    session: Session,
    status: str,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[OrderListItem]:
    limit, offset = validate_page(limit, offset)
    if status not in ALLOWED_TRANSITIONS:
        raise ValidationError("Невідомий статус замовлення")
    stmt = (
        select(Order.id, Order.status, Customer.full_name, Order.created_at)
        .join(Customer, Customer.id == Order.customer_id)
        .where(Order.status == status)
        .order_by(Order.created_at.desc(), Order.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        OrderListItem(
            order_id=row[0],
            status=row[1],
            customer_name=row[2],
            created_at=row[3],
        )
        for row in session.execute(stmt).all()
    ]
