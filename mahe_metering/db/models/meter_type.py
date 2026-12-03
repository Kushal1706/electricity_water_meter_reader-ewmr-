from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from mahe_metering.db.base import Base

class MeterType(Base):
    __tablename__ = "meter_types"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    meters: Mapped[list["Meter"]] = relationship(back_populates="meter_type")
