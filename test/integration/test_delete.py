from datetime import datetime, timezone

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from smachno.exceptions import InvalidStateError, NotFoundError
from smachno.models import Customer, Order, OrderItem, Product
from smachno.repositories.customer_repository import list_active_customers
from smachno.services.customer_service import deactivate_customer
from smachno.services.order_service import ItemRequest, delete_draft_order, place_order, save_draft
from test.factories import make_address, make_customer, make_product


def test_soft_delete_hides_customer_but_keeps_orders(session) -> None:
    customer = make_customer(session, full_name="Андрій Бондар")
    address = make_address(session, customer)
    product = make_product(session, stock_quantity=3)
    order = place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])

    deactivated = deactivate_customer(session, customer.id)
    assert deactivated.deleted_at is not None

    visible = list_active_customers(session, datetime(2020, 1, 1, tzinfo=timezone.utc))
    assert customer.id not in {row.id for row in visible}

    with pytest.raises(NotFoundError):
        place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])
    with pytest.raises(InvalidStateError):
        deactivate_customer(session, customer.id)

    stored = session.get(Order, order.id)
    assert stored is not None
    assert stored.status == "confirmed"
    assert session.get(Customer, customer.id) is not None


def test_hard_delete_removes_only_drafts(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    product = make_product(session, stock_quantity=4)
    draft = save_draft(session, customer.id, address.id, [ItemRequest(product.id, 2)])
    confirmed = place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])

    delete_draft_order(session, draft.id)
    session.expire_all()
    assert session.get(Order, draft.id) is None
    leftover = session.scalar(select(func.count()).select_from(OrderItem).where(OrderItem.order_id == draft.id))
    assert leftover == 0

    with pytest.raises(InvalidStateError):
        delete_draft_order(session, confirmed.id)
    with pytest.raises(NotFoundError):
        delete_draft_order(session, draft.id)

    stored = session.get(Order, confirmed.id)
    assert stored is not None
    assert stored.status == "confirmed"
    assert session.scalar(select(Product.stock_quantity).where(Product.id == product.id)) == 3


def test_database_rejects_invalid_money_second_default_address_and_customer_delete(session) -> None:
    customer = make_customer(session)
    make_address(session, customer, is_default=True)
    with pytest.raises(IntegrityError):
        make_address(session, customer, building="2", is_default=True)
    session.rollback()

    product = make_product(session, stock_quantity=2)
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                """
                INSERT INTO products (
                    category_id, name, name_key, price_cents, stock_quantity,
                    is_available, version, created_at, updated_at
                ) VALUES (
                    :category_id, 'Безкоштовно', 'безкоштовно', 0, 1, true, 1, NOW(), NOW()
                )
                """
            ),
            {"category_id": product.category_id},
        )
    session.rollback()

    address = make_address(session, customer, building="9", is_default=False)
    place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])
    with pytest.raises(IntegrityError):
        session.execute(delete(Product).where(Product.id == product.id))
        session.commit()
    session.rollback()

    with pytest.raises(IntegrityError):
        session.execute(delete(Customer).where(Customer.id == customer.id))
        session.commit()
    session.rollback()

    assert session.get(Customer, customer.id) is not None
    assert session.get(Product, product.id) is not None
