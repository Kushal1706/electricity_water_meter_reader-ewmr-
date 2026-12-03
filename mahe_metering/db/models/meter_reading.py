from datetime import datetime
from decimal import Decimal
from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from mahe_metering.db.base import Base

class MeterReading(Base):
    __tablename__ = "meter_readings"
    __table_args__ = (Index("ix_meter_readings_meter_timestamp", "meter_id", "reading_timestamp"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    meter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("meters.id", ondelete="RESTRICT"), nullable=False, index=True)
    captured_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    reading_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    reading_unit: Mapped[str] = mapped_column(String(30), nullable=False)
    reading_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ocr_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    ocr_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    ocr_response: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    meter: Mapped["Meter"] = relationship(back_populates="readings")
    captured_by_user: Mapped["User"] = relationship(back_populates="meter_readings")
