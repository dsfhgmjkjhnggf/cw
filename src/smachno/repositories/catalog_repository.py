from sqlalchemy import select
from sqlalchemy.orm import Session

from smachno.domain import escape_like, validate_page
from smachno.exceptions import ValidationError
from smachno.models import Product


def lock_products(session: Session, product_ids: list[int]) -> dict[int, Product]:
    if not product_ids:
        return {}
    stmt = (
        select(Product)
        .where(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
    )
    return {product.id: product for product in session.scalars(stmt).all()}


def lock_product(session: Session, product_id: int) -> Product | None:
    stmt = select(Product).where(Product.id == product_id).with_for_update()
    return session.scalar(stmt)


def list_products_by_category(
    session: Session,
    category_id: int,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[Product]:
    limit, offset = validate_page(limit, offset)
    stmt = (
        select(Product)
        .where(Product.category_id == category_id)
        .order_by(Product.price_cents.desc(), Product.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all())


def search_products(
    session: Session,
    term: str,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[Product]:
    limit, offset = validate_page(limit, offset)
    cleaned = term.strip()
    if not cleaned:
        raise ValidationError("Порожній пошуковий запит")
    pattern = f"%{escape_like(cleaned.casefold())}%"
    stmt = (
        select(Product)
        .where(Product.name_key.like(pattern, escape="\\"))
        .order_by(Product.name, Product.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all())
