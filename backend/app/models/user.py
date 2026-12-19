from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.identity import display_name_key, new_user_id, normalize_display_name
from app.models.base import Base

if TYPE_CHECKING:
    from app.models import Item, Reservation


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("display_name_key", name="uq_users_display_name_key"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=new_user_id)
    token_version: Mapped[int] = mapped_column(Integer, server_default="0")
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(String(80))
    display_name_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now())
    items: Mapped[list["Item"]] = relationship(back_populates="owner", passive_deletes=True)
    reservations: Mapped[list["Reservation"]] = relationship(back_populates="borrower", passive_deletes="all")

    @validates("display_name")
    def set_display_name(self, _, value):
        name = normalize_display_name(value)
        self.display_name_key = display_name_key(name)
        return name
