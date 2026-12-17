"""Демо-дані для аналітики. Історичні замовлення проходять через ті самі сервіси, що й бойовий код."""

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from smachno.db import truncate_domain
from smachno.models import Address, Category, Order, Product
from smachno.services.catalog_service import change_product_price, create_category, create_product
from smachno.services.customer_service import deactivate_customer, register_customer
from smachno.services.order_service import ItemRequest, place_order, save_draft, update_order_status

UTC = timezone.utc


def _at(year: int, month: int, day: int, hour: int = 12) -> datetime:
    return datetime(year, month, day, hour, tzinfo=UTC)


CUSTOMERS = [
    {
        "email": "olena@example.com",
        "full_name": "Олена Коваленко",
        "phone": "+380501111111",
        "city": "Київ",
        "street": "Саксаганського",
        "building": "12",
        "apartment": "8",
    },
    {
        "email": "ihor@example.com",
        "full_name": "Ігор Мельник",
        "phone": "+380502222222",
        "city": "Київ",
        "street": "Липська",
        "building": "4",
        "apartment": None,
    },
    {
        "email": "maria@example.com",
        "full_name": "Марія Шевченко",
        "phone": "+380503333333",
        "city": "Львів",
        "street": "Франка",
        "building": "18",
        "apartment": "2",
    },
    {
        "email": "andrii@example.com",
        "full_name": "Андрій Бондар",
        "phone": "+380504444444",
        "city": "Дніпро",
        "street": "Яворницького",
        "building": "70",
        "apartment": "15",
    },
    {
        "email": "taras@example.com",
        "full_name": "Тарас Лисенко",
        "phone": "+380505555555",
        "city": "Київ",
        "street": "Хрещатик",
        "building": "22",
        "apartment": None,
    },
]

# (email, when, [(product name, quantity), ...])
ORDERS = [
    ("olena@example.com", _at(2026, 10, 3), [("Маргарита", 2), ("Кола", 1)]),
    ("olena@example.com", _at(2026, 10, 10), [("Пепероні", 2), ("Лимонад", 1)]),
    ("olena@example.com", _at(2026, 10, 18), [("Філадельфія", 2)]),
    ("olena@example.com", _at(2026, 10, 25), [("Класичний", 2), ("Чізбургер", 1)]),
    ("ihor@example.com", _at(2026, 10, 6), [("Каліфорнія", 2), ("Кола", 1)]),
    ("andrii@example.com", _at(2026, 10, 8), [("Гавайська", 1), ("Кола", 1)]),
    ("olena@example.com", _at(2026, 11, 4), [("Маргарита", 2), ("Гавайська", 1)]),
    ("olena@example.com", _at(2026, 11, 12), [("Дракон", 1), ("Каліфорнія", 1)]),
    ("olena@example.com", _at(2026, 11, 20), [("Чізбургер", 2), ("Кола", 2)]),
    ("ihor@example.com", _at(2026, 11, 6), [("Класичний", 1), ("Кола", 1)]),
    ("ihor@example.com", _at(2026, 11, 15), [("Маргарита", 2)]),
    ("andrii@example.com", _at(2026, 11, 22), [("Класичний", 2)]),
    ("olena@example.com", _at(2026, 12, 2), [("Маргарита", 3), ("Лимонад", 2)]),
    ("olena@example.com", _at(2026, 12, 8), [("Філадельфія", 2), ("Пепероні", 1)]),
    ("olena@example.com", _at(2026, 12, 12), [("Гавайська", 2), ("Кола", 12)]),
    ("ihor@example.com", _at(2026, 12, 1), [("Дракон", 1), ("Лимонад", 1)]),
    ("ihor@example.com", _at(2026, 12, 11), [("Чізбургер", 2), ("Пепероні", 2)]),
    ("maria@example.com", _at(2026, 12, 5), [("Філадельфія", 1), ("Лимонад", 1)]),
]


def seed(session: Session, *, reset: bool = False) -> bool:
    if reset:
        truncate_domain(session)
    existing = session.scalar(select(Category.id).limit(1))
    if existing is not None:
        return False

    categories = {
        "Піца": create_category(session, "Піца", "Піца з дров'яної печі"),
        "Суші": create_category(session, "Суші", "Роли та сети"),
        "Бургери": create_category(session, "Бургери", "Бургери з яловичини"),
        "Напої": create_category(session, "Напої", "Холодні напої"),
    }
    catalog = [
        ("Піца", "Маргарита", 18900, "Томатний соус, моцарела, базилік"),
        ("Піца", "Пепероні", 21900, "Пепероні та моцарела"),
        ("Піца", "Гавайська", 20900, "Курка та ананас"),
        ("Суші", "Філадельфія", 34900, "Лосось, вершковий сир"),
        ("Суші", "Каліфорнія", 28900, "Краб, огірок, авокадо"),
        ("Суші", "Дракон", 39900, "Вугор і соус унагі"),
        ("Бургери", "Класичний", 17900, "Котлета, салат, томат"),
        ("Бургери", "Чізбургер", 19900, "Котлета і чедер"),
        ("Напої", "Лимонад", 4900, "Домашній лимонад"),
        ("Напої", "Кола", 4500, "400 мл"),
    ]
    for category_name, name, price, description in catalog:
        create_product(
            session,
            category_id=categories[category_name].id,
            name=name,
            price_cents=price,
            stock_quantity=500,
            description=description,
        )

    addresses: dict[str, int] = {}
    customers: dict[str, int] = {}
    for raw in CUSTOMERS:
        customer = register_customer(session, **raw)
        customers[raw["email"]] = customer.id
        addresses[raw["email"]] = customer.addresses[0].id

    olena_id = customers["olena@example.com"]
    session.add(
        Address(
            customer_id=olena_id,
            city="Київ",
            street="Хрещатик",
            building="22",
            apartment="5",
            is_default=False,
            created_at=_at(2026, 9, 1),
        )
    )
    session.commit()

    products = {product.name: product for product in session.scalars(select(Product)).all()}
    for email, when, lines in ORDERS:
        order = place_order(
            session,
            customers[email],
            addresses[email],
            [ItemRequest(products[name].id, quantity) for name, quantity in lines],
        )
        version = order.version
        for status in ("preparing", "delivering", "completed"):
            order = update_order_status(session, order.id, status, version)
            version = order.version
        session.execute(update(Order).where(Order.id == order.id).values(created_at=when))
        session.commit()

    save_draft(
        session,
        customers["taras@example.com"],
        addresses["taras@example.com"],
        [ItemRequest(products["Маргарита"].id, 1)],
    )
    deactivate_customer(session, customers["andrii@example.com"])

    cola = session.scalar(select(Product).where(Product.name == "Кола"))
    if cola is None:
        raise RuntimeError("У демо-даних немає Коли")
    session.refresh(cola)
    change_product_price(session, cola.id, 4900, cola.version)
    return True
