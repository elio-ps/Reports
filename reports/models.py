from datetime import datetime

from flask_login import UserMixin
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .extensions import db

ROLES = ("member", "admin")


class Client(db.Model):
    __tablename__ = "client"
    __table_args__ = (
        CheckConstraint("length(name) BETWEEN 1 AND 100", name="ck_client_name_length"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_client_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_client_longitude"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    # passive_deletes="all": let the database (ON DELETE RESTRICT) refuse the deletion.
    users: Mapped[list["User"]] = relationship(back_populates="client",
                                               passive_deletes="all")
    reports: Mapped[list["Report"]] = relationship(back_populates="client",
                                                   passive_deletes="all")
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)

    def __str__(self):
        return self.name


class User(UserMixin, db.Model):
    __tablename__ = "user"
    __table_args__ = (
        CheckConstraint("role IN ('member', 'admin')", name="ck_user_role"),
        CheckConstraint("role = 'admin' OR client_id IS NOT NULL",
                        name="ck_user_member_has_client"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("client.id", ondelete="RESTRICT"))
    client: Mapped[Client | None] = relationship(back_populates="users")

    @property
    def is_admin(self):
        return self.role == "admin"


class ReportType(db.Model):
    __tablename__ = "report_type"
    __table_args__ = (
        CheckConstraint("length(label) BETWEEN 1 AND 50", name="ck_report_type_label_length"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)

    # passive_deletes="all": let the database (ON DELETE RESTRICT) refuse the deletion.
    reports: Mapped[list["Report"]] = relationship(back_populates="type",
                                                   passive_deletes="all")

    def __str__(self):
        return self.label


class Report(db.Model):
    __tablename__ = "report"
    __table_args__ = (
        CheckConstraint("length(title) BETWEEN 1 AND 80",
                        name="ck_report_title_length"),
        CheckConstraint("length(description) BETWEEN 10 AND 500",
                        name="ck_report_description_length"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_report_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_report_longitude"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="New")
    priority: Mapped[str | None] = mapped_column(String(20))
    follow_up_note: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)

    type_id: Mapped[int | None] = mapped_column(
        ForeignKey("report_type.id", ondelete="RESTRICT"))
    type: Mapped[ReportType | None] = relationship(back_populates="reports")

    client_id: Mapped[int] = mapped_column(
        ForeignKey("client.id", ondelete="RESTRICT"), nullable=False)
    client: Mapped[Client] = relationship(back_populates="reports")
