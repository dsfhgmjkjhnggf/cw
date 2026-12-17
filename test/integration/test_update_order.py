import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from smachno.exceptions import ConflictError, InsufficientStockError, InvalidStateError
from smachno.models import Order, OrderItem, Product, ProductPriceHistory
from smachno.services.catalog_service import change_product_price
from smachno.services.order_service import ItemRequest, place_order, save_draft, update_order_status
from test.factories import make_address, make_customer, make_product


def _stock(session, product_id: int) -> int:
    session.expire_all()
    value = session.scalar(select(Product.stock_quantity).where(Product.id == product_id))
    assert value is not None
    return value


def test_cancel_returns_stock_and_completed_order_cannot_change(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, price_cents=10_000, stock_quantity=5)
    order = place_order(session, customer.id, address.id, [ItemRequest(product.id, 2)])
    seen = order.version

    cancelled = update_order_status(session, order.id, "cancelled", seen)
    assert cancelled.status == "cancelled"
    assert cancelled.version == seen + 1
    assert _stock(session, product.id) == 5

    fresh = place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])
    version = fresh.version
    for status in ("preparing", "delivering", "completed"):
        fresh = update_order_status(session, fresh.id, status, version)
        version = fresh.version
    assert fresh.status == "completed"

    with pytest.raises(InvalidStateError):
        update_order_status(session, fresh.id, "cancelled", version)
    assert _stock(session, product.id) == 4


def test_optimistic_lock_rejects_stale_version(engine, session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, stock_quantity=5)
    order = place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])
    seen = order.version

    first = Session(engine, expire_on_commit=False)
    second = Session(engine, expire_on_commit=False)
    try:
        update_order_status(first, order.id, "preparing", seen)
        with pytest.raises(ConflictError):
            update_order_status(second, order.id, "cancelled", seen)
    finally:
        first.close()
        second.close()

    session.expire_all()
    stored = session.get(Order, order.id)
    assert stored is not None
    assert stored.status == "preparing"
    assert stored.version == seen + 1
    assert _stock(session, product.id) == 4


def test_confirming_a_draft_reserves_stock(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, price_cents=5_000, stock_quantity=4)
    draft = save_draft(session, customer.id, address.id, [ItemRequest(product.id, 3)])

    assert draft.status == "draft"
    assert _stock(session, product.id) == 4

    confirmed = update_order_status(session, draft.id, "confirmed", draft.version)
    assert confirmed.status == "confirmed"
    assert confirmed.items[0].unit_price_cents == 5_000
    assert _stock(session, product.id) == 1


def test_confirming_a_draft_without_stock_leaves_it_draft(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, stock_quantity=1)
    draft = save_draft(session, customer.id, address.id, [ItemRequest(product.id, 2)])

    with pytest.raises(InsufficientStockError):
        update_order_status(session, draft.id, "confirmed", draft.version)

    session.expire_all()
    stored = session.get(Order, draft.id)
    assert stored is not None
    assert stored.status == "draft"
    assert stored.version == draft.version
    assert _stock(session, product.id) == 1


def test_price_change_keeps_history_and_old_order_price(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, name="Кола", price_cents=4_500, stock_quantity=10)
    order = place_order(session, customer.id, address.id, [ItemRequest(product.id, 2)])

    session.refresh(product)
    seen = product.version
    updated = change_product_price(session, product.id, 4_900, seen)
    assert updated.price_cents == 4_900
    assert updated.version == seen + 1

    paid = session.scalar(select(OrderItem.unit_price_cents).where(OrderItem.order_id == order.id))
    assert paid == 4_500
    history = session.scalars(select(ProductPriceHistory).where(ProductPriceHistory.product_id == product.id)).all()
    assert len(history) == 1
    assert history[0].old_price_cents == 4_500
    assert history[0].new_price_cents == 4_900

    with pytest.raises(ConflictError):
        change_product_price(session, product.id, 5_000, seen)
    assert session.scalar(select(func.count()).select_from(ProductPriceHistory)) == 1
