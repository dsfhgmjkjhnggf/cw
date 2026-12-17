from datetime import datetime

from sqlalchemy.orm import Session

from smachno.domain import utcnow
from smachno.models import Address, Category, Customer, Order, OrderItem, Product

_seq = 0


def _next() -> int:
    global _seq
    _seq += 1
    return _seq


def make_customer(session: Session, **overrides) -> Customer:
    number = _next()
    now = utcnow()
    values = {
        "email": f"user{number}@example.com",
        "full_name": f"Клієнт {number}",
        "phone": f"+38050{number:07d}",
        "created_at": now,
        "updated_at": now,
    }
    values.update(overrides)
    customer = Customer(**values)
    session.add(customer)
    session.commit()
    return customer


def make_address(session: Session, customer: Customer, **overrides) -> Address:
    values = {
        "customer_id": customer.id,
        "city": "Київ",
        "street": "Хрещатик",
        "building": "1",
        "apartment": None,
        "is_default": True,
        "created_at": utcnow(),
    }
    values.update(overrides)
    address = Address(**values)
    session.add(address)
    session.commit()
    return address


def make_category(session: Session, name: str | None = None, description: str | None = None) -> Category:
    category = Category(name=name or f"Категорія {_next()}", description=description)
    session.add(category)
    session.commit()
    return category


def make_product(
    session: Session,
    *,
    category: Category | None = None,
    name: str | None = None,
    price_cents: int = 10_000,
    stock_quantity: int = 10,
    is_available: bool = True,
) -> Product:
    if category is None:
        category = make_category(session)
    now = utcnow()
    product_name = name or f"Страва {_next()}"
    product = Product(
        category_id=category.id,
        name=product_name,
        name_key=product_name.casefold(),
        price_cents=price_cents,
        stock_quantity=stock_quantity,
        is_available=is_available,
        version=1,
        created_at=now,
        updated_at=now,
    )
    session.add(product)
    session.commit()
    return product


def make_order(
    session: Session,
    *,
    customer: Customer,
    address: Address,
    status: str,
    created_at: datetime,
    lines: list[tuple[Product, int]],
) -> Order:
    order = Order(
        customer_id=customer.id,
        address_id=address.id,
        status=status,
        version=1,
        created_at=created_at,
        updated_at=created_at,
    )
    session.add(order)
    session.flush()
    for product, quantity in lines:
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=quantity,
                unit_price_cents=product.price_cents,
            )
        )
    session.commit()
    return order
