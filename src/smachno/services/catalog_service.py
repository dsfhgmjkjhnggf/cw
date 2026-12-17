from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from smachno.domain import require_text, utcnow
from smachno.exceptions import AppError, ConflictError, NotFoundError, ValidationError
from smachno.models import Category, Product, ProductPriceHistory
from smachno.repositories.catalog_repository import lock_product


def create_category(session: Session, name: str, description: str | None = None) -> Category:
    try:
        category = Category(name=require_text(name, "назва категорії", 100))
        if description and description.strip():
            category.description = description.strip()
        session.add(category)
        try:
            session.flush()
        except IntegrityError as exc:
            raise ValidationError("Категорія з такою назвою вже існує") from exc
        session.commit()
        return category
    except AppError:
        session.rollback()
        raise


def create_product(
    session: Session,
    *,
    category_id: int,
    name: str,
    price_cents: int,
    stock_quantity: int,
    description: str | None = None,
) -> Product:
    try:
        if price_cents <= 0:
            raise ValidationError("Ціна має бути додатною")
        if stock_quantity < 0:
            raise ValidationError("Залишок не може бути від'ємним")
        category = session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Категорію не знайдено")
        now = utcnow()
        cleaned_name = require_text(name, "назва страви", 200)
        product = Product(
            category_id=category_id,
            name=cleaned_name,
            name_key=cleaned_name.casefold(),
            description=description.strip() if description and description.strip() else None,
            price_cents=price_cents,
            stock_quantity=stock_quantity,
            is_available=True,
            version=1,
            created_at=now,
            updated_at=now,
        )
        session.add(product)
        session.commit()
        return product
    except AppError:
        session.rollback()
        raise


def change_product_price(
    session: Session,
    product_id: int,
    new_price_cents: int,
    expected_version: int,
) -> Product:
    """Оновлює ціну лише якщо version збігається, і пише попередню ціну в історію."""
    try:
        if new_price_cents <= 0:
            raise ValidationError("Ціна має бути додатною")
        product = lock_product(session, product_id)
        if product is None:
            raise NotFoundError("Продукт не знайдено")
        if product.version != expected_version:
            raise ConflictError("Товар вже змінено іншим запитом")
        if product.price_cents == new_price_cents:
            raise ValidationError("Нова ціна збігається з поточною")
        session.add(
            ProductPriceHistory(
                product_id=product.id,
                old_price_cents=product.price_cents,
                new_price_cents=new_price_cents,
                changed_at=utcnow(),
            )
        )
        product.price_cents = new_price_cents
        product.version += 1
        product.updated_at = utcnow()
        session.commit()
        return product
    except AppError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise ValidationError("Не вдалося змінити ціну")
