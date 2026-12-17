import pytest
from sqlalchemy import func, select

from smachno.exceptions import InsufficientStockError, NotFoundError, ValidationError
from smachno.models import Order, Product
from smachno.services.customer_service import register_customer
from smachno.services.order_service import ItemRequest, place_order
from test.factories import make_address, make_customer, make_product


def _stock(session, product_id: int) -> int:
    session.expire_all()
    value = session.scalar(select(Product.stock_quantity).where(Product.id == product_id))
    assert value is not None
    return value


def _order_count(session) -> int:
    session.expire_all()
    return session.scalar(select(func.count()).select_from(Order)) or 0


def test_place_order_reserves_stock_and_returns_lines(session) -> None:
    customer = make_customer(session, full_name="Олена Коваленко")
    address = make_address(session, customer, city="Київ")
    pizza = make_product(session, name="Маргарита", price_cents=18_900, stock_quantity=5)
    drink = make_product(session, name="Кола", price_cents=4_500, stock_quantity=8)

    order = place_order(
        session,
        customer.id,
        address.id,
        [ItemRequest(pizza.id, 2), ItemRequest(drink.id, 1)],
    )

    assert order.id is not None
    assert order.status == "confirmed"
    assert order.customer.full_name == "Олена Коваленко"
    assert order.address.city == "Київ"
    assert [(item.product_id, item.quantity, item.unit_price_cents) for item in order.items] == [
        (pizza.id, 2, 18_900),
        (drink.id, 1, 4_500),
    ]
    assert order.total_cents == 18_900 * 2 + 4_500
    assert _stock(session, pizza.id) == 3
    assert _stock(session, drink.id) == 7


def test_insufficient_stock_rolls_back_every_line(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    pizza = make_product(session, name="Маргарита", stock_quantity=5)
    cola = make_product(session, name="Кола", stock_quantity=1)

    with pytest.raises(InsufficientStockError) as caught:
        place_order(
            session,
            customer.id,
            address.id,
            [ItemRequest(pizza.id, 2), ItemRequest(cola.id, 5)],
        )

    assert caught.value.product_name == "Кола"
    assert _order_count(session) == 0
    assert _stock(session, pizza.id) == 5
    assert _stock(session, cola.id) == 1

    order = place_order(session, customer.id, address.id, [ItemRequest(cola.id, 1)])
    assert order.total_cents == cola.price_cents
    assert _stock(session, cola.id) == 0


def test_deleted_customer_and_foreign_address_do_not_create_an_order(session) -> None:
    owner = make_customer(session)
    other = make_customer(session)
    own_address = make_address(session, owner)
    foreign_address = make_address(session, other)
    product = make_product(session, stock_quantity=4)
    from smachno.services.customer_service import deactivate_customer

    deactivate_customer(session, owner.id)

    with pytest.raises(NotFoundError):
        place_order(session, owner.id, own_address.id, [ItemRequest(product.id, 1)])

    with pytest.raises(ValidationError):
        place_order(session, other.id, own_address.id, [ItemRequest(product.id, 1)])

    with pytest.raises(ValidationError):
        place_order(
            session,
            other.id,
            foreign_address.id,
            [ItemRequest(product.id, 1), ItemRequest(product.id, 1)],
        )

    assert _order_count(session) == 0
    assert _stock(session, product.id) == 4


def test_missing_product_and_unavailable_product(session) -> None:
    customer = make_customer(session)
    address = make_address(session, customer)
    hidden = make_product(session, name="Сезонне", is_available=False, stock_quantity=3)

    with pytest.raises(NotFoundError):
        place_order(session, customer.id, address.id, [ItemRequest(hidden.id + 1000, 1)])
    with pytest.raises(ValidationError):
        place_order(session, customer.id, address.id, [ItemRequest(hidden.id, 1)])
    with pytest.raises(ValidationError):
        place_order(session, customer.id, address.id, [])

    assert _order_count(session) == 0
    assert _stock(session, hidden.id) == 3


def test_register_customer_is_atomic(session) -> None:
    created = register_customer(
        session,
        email="  Olena@Example.com ",
        full_name="Олена Коваленко",
        phone="+380501112233",
        city="Київ",
        street="Саксаганського",
        building="12",
        apartment="8",
    )
    assert created.email == "olena@example.com"
    assert len(created.addresses) == 1
    assert created.addresses[0].is_default is True
    assert created.addresses[0].city == "Київ"

    with pytest.raises(ValidationError):
        register_customer(
            session,
            email="olena@example.com",
            full_name="Інша Олена",
            phone="+380509998877",
            city="Львів",
            street="Франка",
            building="1",
        )

    from smachno.models import Customer

    assert session.scalar(select(func.count()).select_from(Customer)) == 1
