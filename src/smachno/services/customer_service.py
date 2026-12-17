from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from smachno.domain import clean_email, clean_phone, require_text, utcnow
from smachno.exceptions import AppError, InvalidStateError, NotFoundError, ValidationError
from smachno.models import Address, Customer
from smachno.repositories.customer_repository import lock_customer


def register_customer(
    session: Session,
    *,
    email: str,
    full_name: str,
    phone: str,
    city: str,
    street: str,
    building: str,
    apartment: str | None = None,
) -> Customer:
    """Створює клієнта і його першу адресу в одній транзакції."""
    try:
        customer = Customer(
            email=clean_email(email),
            full_name=require_text(full_name, "ім'я", 200),
            phone=clean_phone(phone),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        session.add(customer)
        try:
            session.flush()
        except IntegrityError as exc:
            raise ValidationError("Клієнт з таким email вже існує") from exc

        apartment_value = None
        if apartment and apartment.strip():
            apartment_value = require_text(apartment, "квартира", 20)
        session.add(
            Address(
                customer_id=customer.id,
                city=require_text(city, "місто", 100),
                street=require_text(street, "вулиця", 200),
                building=require_text(building, "будинок", 20),
                apartment=apartment_value,
                is_default=True,
                created_at=utcnow(),
            )
        )
        session.commit()
        return customer
    except AppError:
        session.rollback()
        raise


def deactivate_customer(session: Session, customer_id: int) -> Customer:
    """М'яке видалення: рядок лишається, нові замовлення для нього закриті."""
    try:
        customer = lock_customer(session, customer_id)
        if customer is None:
            raise NotFoundError("Клієнта не знайдено")
        if customer.deleted_at is not None:
            raise InvalidStateError("Клієнта вже деактивовано")
        now = utcnow()
        customer.deleted_at = now
        customer.updated_at = now
        session.commit()
        return customer
    except AppError:
        session.rollback()
        raise
