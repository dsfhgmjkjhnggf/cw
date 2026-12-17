from datetime import datetime, timedelta, timezone

from smachno.repositories.analytics_repository import (
    customer_value,
    monthly_revenue_by_category,
    top_products_by_category,
)
from smachno.repositories.catalog_repository import list_products_by_category, search_products
from smachno.repositories.customer_repository import list_active_customers
from smachno.repositories.order_repository import list_orders_by_status
from smachno.services.customer_service import deactivate_customer
from smachno.services.order_service import ItemRequest, place_order, save_draft
from test.factories import make_address, make_category, make_customer, make_order, make_product

UTC = timezone.utc


def test_menu_is_filtered_sorted_and_paged(session) -> None:
    pizza = make_category(session, "Піца")
    drinks = make_category(session, "Напої")
    make_product(session, category=pizza, name="Борщ", price_cents=100)
    make_product(session, category=pizza, name="Вареники", price_cents=200)
    make_product(session, category=pizza, name="Сирники", price_cents=300)
    make_product(session, category=drinks, name="Кола", price_cents=999)

    first_page = list_products_by_category(session, pizza.id, limit=2, offset=0)
    second_page = list_products_by_category(session, pizza.id, limit=2, offset=2)

    assert [item.name for item in first_page] == ["Сирники", "Вареники"]
    assert [item.name for item in second_page] == ["Борщ"]


def test_search_treats_percent_as_text(session) -> None:
    category = make_category(session, "Напої")
    make_product(session, category=category, name="100% сік")
    make_product(session, category=category, name="Кола")

    assert [item.name for item in search_products(session, "сік")] == ["100% сік"]
    assert [item.name for item in search_products(session, "%")] == ["100% сік"]
    assert [item.name for item in search_products(session, "кола")] == ["Кола"]


def test_orders_join_customers_and_active_customers_skip_deleted(session) -> None:
    customer = make_customer(session, full_name="Олена Коваленко")
    address = make_address(session, customer)
    product = make_product(session, stock_quantity=5)
    confirmed = place_order(session, customer.id, address.id, [ItemRequest(product.id, 1)])
    draft = save_draft(session, customer.id, address.id, [ItemRequest(product.id, 1)])

    confirmed_rows = list_orders_by_status(session, "confirmed")
    draft_rows = list_orders_by_status(session, "draft")
    assert [row.order_id for row in confirmed_rows] == [confirmed.id]
    assert confirmed_rows[0].customer_name == "Олена Коваленко"
    assert [row.order_id for row in draft_rows] == [draft.id]

    old = make_customer(session, created_at=datetime(2023, 1, 1, tzinfo=UTC), updated_at=datetime(2023, 1, 1, tzinfo=UTC))
    recent = make_customer(session, created_at=datetime(2026, 6, 1, tzinfo=UTC), updated_at=datetime(2026, 6, 1, tzinfo=UTC))
    gone = make_customer(session, created_at=datetime(2026, 7, 1, tzinfo=UTC), updated_at=datetime(2026, 7, 1, tzinfo=UTC))
    deactivate_customer(session, gone.id)

    visible = list_active_customers(session, datetime(2024, 1, 1, tzinfo=UTC), limit=10, offset=0)
    visible_ids = {row.id for row in visible}
    assert recent.id in visible_ids
    assert customer.id in visible_ids
    assert old.id not in visible_ids
    assert gone.id not in visible_ids


def test_monthly_revenue_ignores_open_orders_and_small_groups(session) -> None:
    pizza = make_category(session, "Піца")
    drinks = make_category(session, "Напої")
    margherita = make_product(session, category=pizza, name="Маргарита", price_cents=10_000)
    pepperoni = make_product(session, category=pizza, name="Пепероні", price_cents=20_000)
    cola = make_product(session, category=drinks, name="Кола", price_cents=1_000)
    customer = make_customer(session)
    address = make_address(session, customer)

    make_order(
        session,
        customer=customer,
        address=address,
        status="completed",
        created_at=datetime(2026, 1, 15, tzinfo=UTC),
        lines=[(margherita, 2), (pepperoni, 1)],
    )
    make_order(
        session,
        customer=customer,
        address=address,
        status="completed",
        created_at=datetime(2026, 1, 20, tzinfo=UTC),
        lines=[(cola, 3)],
    )
    make_order(
        session,
        customer=customer,
        address=address,
        status="completed",
        created_at=datetime(2026, 2, 2, tzinfo=UTC),
        lines=[(margherita, 1)],
    )
    make_order(
        session,
        customer=customer,
        address=address,
        status="draft",
        created_at=datetime(2026, 1, 18, tzinfo=UTC),
        lines=[(pepperoni, 5)],
    )
    make_order(
        session,
        customer=customer,
        address=address,
        status="cancelled",
        created_at=datetime(2026, 1, 19, tzinfo=UTC),
        lines=[(margherita, 4)],
    )

    rows = monthly_revenue_by_category(session, min_revenue_cents=5_000)
    assert [
        (row["category"], row["month"].month, row["order_count"], row["total_revenue_cents"])
        for row in rows
    ] == [
        ("Піца", 2, 1, 10_000),
        ("Піца", 1, 1, 40_000),
    ]


def test_top_products_and_customer_tiers(session) -> None:
    pizza = make_category(session, "Піца")
    drinks = make_category(session, "Напої")
    margherita = make_product(session, category=pizza, name="Маргарита", price_cents=10_000)
    pepperoni = make_product(session, category=pizza, name="Пепероні", price_cents=20_000)
    cola = make_product(session, category=drinks, name="Кола", price_cents=1_000)
    cheap = make_product(session, category=drinks, name="Вода", price_cents=100)
    buyer = make_customer(session, full_name="Олена Коваленко")
    regular = make_customer(session, full_name="Ігор Мельник")
    occasional = make_customer(session, full_name="Марія Шевченко")
    tiny = make_customer(session, full_name="Дрібний Чек")
    addresses = {
        person.id: make_address(session, person, building=str(person.id), is_default=True)
        for person in (buyer, regular, occasional, tiny)
    }

    # Two completed lines make Маргарита (30 000) ahead of Пепероні (20 000).
    make_order(
        session,
        customer=buyer,
        address=addresses[buyer.id],
        status="completed",
        created_at=datetime(2026, 1, 15, tzinfo=UTC),
        lines=[(margherita, 2), (pepperoni, 1)],
    )
    make_order(
        session,
        customer=buyer,
        address=addresses[buyer.id],
        status="completed",
        created_at=datetime(2026, 2, 2, tzinfo=UTC),
        lines=[(margherita, 1), (cola, 3)],
    )

    top = top_products_by_category(session, top_n=1)
    assert sorted(
        (row["category"], row["product_name"], row["total_sales_cents"]) for row in top
    ) == [
        ("Напої", "Кола", 3_000),
        ("Піца", "Маргарита", 30_000),
    ]

    start = datetime(2026, 3, 1, tzinfo=UTC)
    for day in range(10):
        make_order(
            session,
            customer=buyer,
            address=addresses[buyer.id],
            status="completed",
            created_at=start + timedelta(days=day),
            lines=[(cola, 2)],
        )
    for day in range(5):
        make_order(
            session,
            customer=regular,
            address=addresses[regular.id],
            status="completed",
            created_at=start + timedelta(days=day),
            lines=[(pepperoni, 1)],
        )
    make_order(
        session,
        customer=occasional,
        address=addresses[occasional.id],
        status="completed",
        created_at=start,
        lines=[(margherita, 1)],
    )
    make_order(
        session,
        customer=tiny,
        address=addresses[tiny.id],
        status="completed",
        created_at=start,
        lines=[(cheap, 1)],
    )

    tiers = {
        row["full_name"]: (row["customer_tier"], row["order_count"], row["total_spent_cents"])
        for row in customer_value(session, min_spent_cents=500)
    }
    assert "Дрібний Чек" not in tiers
    assert tiers["Олена Коваленко"][0] == "VIP"
    assert tiers["Олена Коваленко"][1] == 12
    assert tiers["Ігор Мельник"] == ("Regular", 5, 100_000)
    assert tiers["Марія Шевченко"] == ("Occasional", 1, 10_000)

    olena = next(row for row in customer_value(session, min_spent_cents=500) if row["full_name"] == "Олена Коваленко")
    assert olena["customer_lifetime_days"] == (olena["last_order"] - olena["first_order"]).days
