from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.database import Base

if TYPE_CHECKING:
    from src.modules.requirements.models import Requirement
    from src.modules.resumes.models import Resume
    from src.modules.users.models import User


class Processing(Base):
    __tablename__ = "processing"

    processing_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.requirement_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.resume_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    requirement: Mapped["Requirement"] = relationship(
        "Requirement",
        back_populates="processing",
    )
    resume: Mapped["Resume"] = relationship(
        "Resume",
        back_populates="processing",
    )
    user: Mapped["User"] = relationship(
        "User",
        back_populates="processing",
    )
