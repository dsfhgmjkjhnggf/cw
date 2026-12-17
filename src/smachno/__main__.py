"""Команди: migrate, seed, report, bootstrap."""

from __future__ import annotations

import argparse

from sqlalchemy.orm import Session

from smachno.db import session_scope
from smachno.migrate import apply_migrations, connect_with_retry
from smachno.repositories.analytics_repository import (
    customer_value,
    monthly_revenue_by_category,
    top_products_by_category,
)
from smachno.seed import seed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m smachno", description="Сервіс доставки «Смачно»")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="Застосувати SQL-міграції")
    seed_parser = sub.add_parser("seed", help="Заповнити демонстраційні дані")
    seed_parser.add_argument("--reset", action="store_true", help="Очистити таблиці перед заповненням")

    report = sub.add_parser("report", help="Надрукувати аналітичний звіт")
    report.add_argument("kind", choices=["revenue", "top", "customers", "all"])

    sub.add_parser("bootstrap", help="Міграції, демо-дані і всі звіти")
    args = parser.parse_args(argv)

    if args.command == "migrate":
        _migrate()
    elif args.command == "seed":
        _migrate()
        with session_scope() as db:
            created = seed(db, reset=args.reset)
        print("Демо-дані записано." if created else "Демо-дані вже є. Для перезапису: python -m smachno seed --reset")
    elif args.command == "report":
        with session_scope() as db:
            _print_report(db, args.kind)
    elif args.command == "bootstrap":
        _migrate()
        with session_scope() as db:
            created = seed(db)
        print("Демо-дані записано." if created else "Демо-дані вже є, звіт побудовано по них.")
        with session_scope() as db:
            _print_report(db, "all")


def _migrate() -> None:
    engine = connect_with_retry()
    try:
        applied = apply_migrations(engine)
    finally:
        engine.dispose()
    if applied:
        print("Застосовано міграції: " + ", ".join(applied))
    else:
        print("Міграції вже застосовані.")


def _print_report(session: Session, kind: str) -> None:
    if kind in {"revenue", "all"}:
        print("\nВиторг за категоріями і місяцями (лише завершені замовлення, поріг 100 грн)")
        print("Категорія | Місяць | Замовлення | Виторг, грн")
        for row in monthly_revenue_by_category(session):
            month = row["month"].strftime("%Y-%m")
            print(
                f"{row['category']} | {month} | {row['order_count']} | {_uah(row['total_revenue_cents'])}"
            )
    if kind in {"top", "all"}:
        print("\nТоп-3 страви в кожній категорії")
        print("Категорія | Місце | Страва | Порції | Виторг, грн")
        for row in top_products_by_category(session):
            print(
                f"{row['category']} | {row['rank_in_category']} | {row['product_name']} | "
                f"{row['units_sold']} | {_uah(row['total_sales_cents'])}"
            )
    if kind in {"customers", "all"}:
        print("\nЦінність клієнтів (деактивовані теж входять, якщо вже замовляли)")
        print("Клієнт | Замовлення | Витрачено, грн | Днів з першого замовлення | Сегмент")
        for row in customer_value(session):
            print(
                f"{row['full_name']} | {row['order_count']} | {_uah(row['total_spent_cents'])} | "
                f"{row['customer_lifetime_days']} | {row['customer_tier']}"
            )


def _uah(cents: int) -> str:
    return f"{cents / 100:.2f}"


if __name__ == "__main__":
    main()
