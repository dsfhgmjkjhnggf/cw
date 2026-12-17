"""Чисті правила без доступу до бази. Їх покривають модульні тести."""

from datetime import datetime, timezone

from smachno.exceptions import InvalidStateError, ValidationError


def utcnow() -> datetime:
    return datetime.now(timezone.utc)

STOCK_HOLDING_STATUSES = frozenset({"confirmed", "preparing", "delivering"})

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"confirmed", "cancelled"}),
    "confirmed": frozenset({"preparing", "cancelled"}),
    "preparing": frozenset({"delivering", "cancelled"}),
    "delivering": frozenset({"completed", "cancelled"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


def assert_transition(current: str, new: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(current)
    if allowed is None or new not in allowed:
        raise InvalidStateError(f"Неможливо змінити статус з «{current}» на «{new}»")


def holds_stock(status: str) -> bool:
    return status in STOCK_HOLDING_STATUSES


def line_total(unit_price_cents: int, quantity: int) -> int:
    if unit_price_cents <= 0:
        raise ValidationError("Ціна позиції має бути додатною")
    if quantity <= 0:
        raise ValidationError("Кількість має бути додатною")
    return unit_price_cents * quantity


def order_total(lines: list[tuple[int, int]]) -> int:
    return sum(line_total(price, quantity) for price, quantity in lines)


def validate_page(limit: int, offset: int) -> tuple[int, int]:
    if limit < 1 or limit > 100:
        raise ValidationError("Розмір сторінки має бути від 1 до 100")
    if offset < 0:
        raise ValidationError("Зсув сторінки не може бути від'ємним")
    return limit, offset


def require_text(value: str, field: str, max_len: int) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"Поле «{field}» не може бути порожнім")
    if len(cleaned) > max_len:
        raise ValidationError(f"Поле «{field}» задовге")
    return cleaned


def clean_email(email: str) -> str:
    cleaned = email.strip().lower()
    if len(cleaned) < 3 or "@" not in cleaned[1:]:
        raise ValidationError("Некоректний email")
    if len(cleaned) > 255:
        raise ValidationError("Email задовгий")
    return cleaned


def clean_phone(phone: str) -> str:
    cleaned = phone.strip()
    if len(cleaned) < 10 or len(cleaned) > 32:
        raise ValidationError("Некоректний телефон")
    return cleaned


def escape_like(term: str) -> str:
    """Екранує символи шаблону LIKE, щоб пошук шукав літерали."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
