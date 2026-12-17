from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smachno.models.base import Base


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="products_name_nonempty"),
        CheckConstraint("length(name_key) > 0", name="products_name_key_nonempty"),
        CheckConstraint("price_cents > 0", name="products_price_positive"),
        CheckConstraint("stock_quantity >= 0", name="products_stock_nonnegative"),
        CheckConstraint("version >= 1", name="products_version_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(200))
    name_key: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_cents: Mapped[int] = mapped_column(Integer)
    stock_quantity: Mapped[int] = mapped_column(Integer)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    category: Mapped["Category"] = relationship(back_populates="products")
    price_changes: Mapped[list["ProductPriceHistory"]] = relationship(
        back_populates="product",
        order_by="ProductPriceHistory.id",
    )


class ProductPriceHistory(Base):
    __tablename__ = "product_price_history"
    __table_args__ = (
        CheckConstraint("old_price_cents > 0", name="price_history_old_positive"),
        CheckConstraint("new_price_cents > 0", name="price_history_new_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    old_price_cents: Mapped[int] = mapped_column(Integer)
    new_price_cents: Mapped[int] = mapped_column(Integer)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    product: Mapped[Product] = relationship(back_populates="price_changes")
