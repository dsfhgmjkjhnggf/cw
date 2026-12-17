from dataclasses import dataclass

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from smachno.domain import assert_transition, holds_stock, utcnow
from smachno.exceptions import (
    AppError,
    ConflictError,
    InsufficientStockError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from smachno.models import Order, OrderItem
from smachno.repositories.catalog_repository import lock_products
from smachno.repositories.customer_repository import get_address, get_customer
from smachno.repositories.order_repository import get_order_graph, list_items, lock_order


@dataclass(frozen=True)
class ItemRequest:
    product_id: int
    quantity: int


def place_order(
    session: Session,
    customer_id: int,
    address_id: int,
    items: list[ItemRequest],
) -> Order:
    """Підтверджує замовлення і списує склад в одній транзакції."""
    return _create_order(session, customer_id, address_id, items, status="confirmed", reserve=True)


def save_draft(
    session: Session,
    customer_id: int,
    address_id: int,
    items: list[ItemRequest],
) -> Order:
    """Чернетка фіксує ціни, але не чіпає склад. Її можна фізично видалити."""
    return _create_order(session, customer_id, address_id, items, status="draft", reserve=False)


def update_order_status(
    session: Session,
    order_id: int,
    new_status: str,
    expected_version: int,
) -> Order:
    """Змінює статус, якщо version не встиг змінитися. Скасування повертає страви на склад."""
    try:
        order = lock_order(session, order_id)
        if order is None:
            raise NotFoundError("Замовлення не знайдено")
        if order.version != expected_version:
            raise ConflictError("Замовлення вже змінено іншим запитом")
        assert_transition(order.status, new_status)
        item_rows = list_items(session, order.id)
        if order.status == "draft" and new_status == "confirmed":
            _reserve(session, [ItemRequest(item.product_id, item.quantity) for item in item_rows])
        elif new_status == "cancelled" and holds_stock(order.status):
            _release(session, item_rows)
        order.status = new_status
        order.version += 1
        order.updated_at = utcnow()
        session.commit()
        loaded = get_order_graph(session, order.id)
        if loaded is None:
            raise NotFoundError("Замовлення не знайдено")
        return loaded
    except AppError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise ValidationError("Не вдалося оновити замовлення")


def delete_draft_order(session: Session, order_id: int) -> None:
    """Жорстке видалення чернетки. Позиції зникають каскадом ON DELETE CASCADE."""
    try:
        order = lock_order(session, order_id)
        if order is None:
            raise NotFoundError("Замовлення не знайдено")
        if order.status != "draft":
            raise InvalidStateError(
                "Видалити можна лише чернетку. Підтверджене замовлення скасовуйте зміною статусу."
            )
        session.execute(delete(Order).where(Order.id == order.id))
        session.commit()
    except AppError:
        session.rollback()
        raise


def _create_order(
    session: Session,
    customer_id: int,
    address_id: int,
    items: list[ItemRequest],
    *,
    status: str,
    reserve: bool,
) -> Order:
    try:
        _validate_items(items)
        customer = get_customer(session, customer_id)
        if customer is None:
            raise NotFoundError("Клієнта не знайдено")
        address = get_address(session, address_id)
        if address is None:
            raise NotFoundError("Адресу не знайдено")
        if address.customer_id != customer_id:
            raise ValidationError("Адреса не належить цьому клієнту")

        products = _reserve(session, items) if reserve else _lock_available(session, items)
        now = utcnow()
        order = Order(
            customer_id=customer_id,
            address_id=address_id,
            status=status,
            version=1,
            created_at=now,
            updated_at=now,
        )
        session.add(order)
        session.flush()
        for item in items:
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    unit_price_cents=products[item.product_id].price_cents,
                )
            )
        session.commit()
        loaded = get_order_graph(session, order.id)
        if loaded is None:
            raise NotFoundError("Замовлення не знайдено")
        return loaded
    except AppError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise ValidationError("Не вдалося зберегти замовлення")


def _validate_items(items: list[ItemRequest]) -> None:
    if not items:
        raise ValidationError("Замовлення має містити хоча б одну позицію")
    product_ids = [item.product_id for item in items]
    if len(product_ids) != len(set(product_ids)):
        raise ValidationError("Один продукт не можна додати в замовлення двічі")
    for item in items:
        if item.quantity <= 0:
            raise ValidationError("Кількість має бути додатною")


def _lock_available(session: Session, items: list[ItemRequest]) -> dict:
    products = lock_products(session, [item.product_id for item in items])
    if set(products) != {item.product_id for item in items}:
        raise NotFoundError("Один або кілька продуктів не знайдено")
    for item in items:
        product = products[item.product_id]
        if not product.is_available:
            raise ValidationError(f"Продукт «{product.name}» зараз недоступний")
    return products


def _reserve(session: Session, items: list[ItemRequest]) -> dict:
    products = _lock_available(session, items)
    for item in items:
        product = products[item.product_id]
        if product.stock_quantity < item.quantity:
            raise InsufficientStockError(product.name, product.stock_quantity, item.quantity)
    now = utcnow()
    for item in items:
        product = products[item.product_id]
        product.stock_quantity -= item.quantity
        product.version += 1
        product.updated_at = now
    return products


def _release(session: Session, items: list[OrderItem]) -> None:
    products = lock_products(session, [item.product_id for item in items])
    now = utcnow()
    for item in items:
        product = products.get(item.product_id)
        if product is None:
            raise NotFoundError("Продукт із замовлення не знайдено")
        product.stock_quantity += item.quantity
        product.version += 1
        product.updated_at = now
