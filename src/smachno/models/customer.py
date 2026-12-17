from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smachno.models.base import Base


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(
            "length(btrim(email)) >= 3 AND position('@' IN email) > 1",
            name="customers_email_nonempty",
        ),
        CheckConstraint("length(btrim(phone)) >= 10", name="customers_phone_nonempty"),
        CheckConstraint("length(btrim(full_name)) > 0", name="customers_name_nonempty"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    addresses: Mapped[list["Address"]] = relationship(
        back_populates="customer",
        order_by="Address.id",
        lazy="selectin",
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")
