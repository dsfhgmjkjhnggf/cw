from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smachno.models.base import Base


class Address(Base):
    __tablename__ = "addresses"
    __table_args__ = (
        CheckConstraint("length(btrim(city)) > 0", name="addresses_city_nonempty"),
        CheckConstraint("length(btrim(street)) > 0", name="addresses_street_nonempty"),
        CheckConstraint("length(btrim(building)) > 0", name="addresses_building_nonempty"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    city: Mapped[str] = mapped_column(String(100))
    street: Mapped[str] = mapped_column(String(200))
    building: Mapped[str] = mapped_column(String(20))
    apartment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    customer: Mapped["Customer"] = relationship(back_populates="addresses")
