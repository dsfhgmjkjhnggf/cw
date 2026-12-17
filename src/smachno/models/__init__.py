"""Імпорт усіх моделей реєструє їх в одному SQLAlchemy registry."""

from sqlalchemy.orm import configure_mappers

from smachno.models.address import Address
from smachno.models.category import Category
from smachno.models.customer import Customer
from smachno.models.order import Order, OrderItem
from smachno.models.product import Product, ProductPriceHistory

configure_mappers()

__all__ = [
    "Address",
    "Category",
    "Customer",
    "Order",
    "OrderItem",
    "Product",
    "ProductPriceHistory",
]
