"""Помилки предметної області. Сервіси перекладають їх у відкат транзакції."""


class AppError(Exception):
    """Базова помилка, яку викликає бізнес-логіка."""


class ValidationError(AppError):
    """Дані не пройшли перевірку ще до запису в базу."""


class NotFoundError(AppError):
    """Потрібного рядка немає, або його приховано м'яким видаленням."""


class InsufficientStockError(AppError):
    """На складі менше порцій, ніж просить замовлення."""

    def __init__(self, product_name: str, available: int, requested: int) -> None:
        self.product_name = product_name
        self.available = available
        self.requested = requested
        super().__init__(
            f"Недостатньо «{product_name}» на складі: є {available}, потрібно {requested}"
        )


class ConflictError(AppError):
    """Рядок змінився після того, як його прочитали. Оптимістичне блокування."""


class InvalidStateError(AppError):
    """Поточний стан сутності не дозволяє цю операцію."""
