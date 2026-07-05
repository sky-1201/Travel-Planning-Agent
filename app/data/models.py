"""SQLAlchemy ORM 模型，严格对齐 数据库设计.md 的 DDL。"""

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ============ 用户与偏好 ============
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    nickname: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    preferences: Mapped["UserPreference | None"] = relationship(
        back_populates="user", uselist=False
    )
    trips: Mapped[list["Trip"]] = relationship(back_populates="user")
    sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    preferences: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="preferences")


# ============ 行程与版本 ============
class Trip(Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="chk_dates"),
        CheckConstraint(
            "status IN ('planning','active','completed','cancelled')", name="chk_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    destination: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    travelers: Mapped[dict] = mapped_column(JSONB, nullable=False)
    budget_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    requirement: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")  # M4: 存 TravelRequirement
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="planning")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="trips")
    itineraries: Mapped[list["TripItinerary"]] = relationship(back_populates="trip")
    events: Mapped[list["ChangeEvent"]] = relationship(back_populates="trip")


class TripItinerary(Base):
    __tablename__ = "trip_itineraries"
    __table_args__ = (UniqueConstraint("trip_id", "version", name="uq_trip_version"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    days: Mapped[list] = mapped_column(JSONB, nullable=False)
    total_cost_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    feasibility_score: Mapped[float] = mapped_column(Float, nullable=False)
    constraints_satisfied: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trip: Mapped["Trip"] = relationship(back_populates="itineraries")


# ============ 景点种子库（核心约束数据）============
class Attraction(Base):
    __tablename__ = "attractions"
    __table_args__ = (
        UniqueConstraint("code", name="uq_attraction_code"),
        CheckConstraint(
            "indoor_outdoor IN ('indoor','outdoor','mixed')", name="chk_indoor_outdoor"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    district: Mapped[str] = mapped_column(String(32), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255))
    longitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    latitude: Mapped[float] = mapped_column(Numeric(9, 6), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    indoor_outdoor: Mapped[str] = mapped_column(String(8), nullable=False)
    ticket_price_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reservation_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    reservation_url: Mapped[str | None] = mapped_column(String(255))
    recommended_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    open_hours: Mapped[list["AttractionOpenHour"]] = relationship(
        back_populates="attraction", cascade="all, delete-orphan"
    )
    special_dates: Mapped[list["AttractionSpecialDate"]] = relationship(
        back_populates="attraction", cascade="all, delete-orphan"
    )


class AttractionOpenHour(Base):
    __tablename__ = "attraction_open_hours"
    __table_args__ = (
        UniqueConstraint("attraction_id", "day_of_week", name="uq_attr_dow"),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="chk_dow"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    attraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attractions.id", ondelete="CASCADE"), nullable=False
    )
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    open_time: Mapped[time | None] = mapped_column(Time)
    close_time: Mapped[time | None] = mapped_column(Time)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    attraction: Mapped["Attraction"] = relationship(back_populates="open_hours")


class AttractionSpecialDate(Base):
    __tablename__ = "attraction_special_dates"
    __table_args__ = (
        UniqueConstraint("attraction_id", "date", name="uq_attr_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    attraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attractions.id", ondelete="CASCADE"), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    open_time: Mapped[time | None] = mapped_column(Time)
    close_time: Mapped[time | None] = mapped_column(Time)
    note: Mapped[str | None] = mapped_column(String(255))

    attraction: Mapped["Attraction"] = relationship(back_populates="special_dates")


# ============ 会话与消息 ============
class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    trip_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant','system','tool')", name="chk_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["ChatSession"] = relationship(back_populates="messages")


# ============ 变更事件（动态重排）============
class ChangeEvent(Base):
    __tablename__ = "change_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('weather','attraction_closed','transport','user_modify')",
            name="chk_event_type",
        ),
        CheckConstraint(
            "status IN ('pending','processed','failed')", name="chk_event_status"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    unavailable_attractions: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    outdoor_forbidden_dates: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trip: Mapped["Trip"] = relationship(back_populates="events")
