from datetime import datetime
from typing import TYPE_CHECKING, List

from sqlalchemy import DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.database import Base

if TYPE_CHECKING:
    from src.modules.processing.models import Processing
    from src.modules.requirements.models import Requirement
    from src.modules.users.models import User


class Resume(Base):
    __tablename__ = "resumes"

    resume_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.requirement_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    resume: Mapped[str] = mapped_column(Text, nullable=False)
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

    user: Mapped["User"] = relationship(
        "User",
        back_populates="resumes",
    )
    requirement: Mapped["Requirement"] = relationship(
        "Requirement",
        back_populates="resumes",
    )
    processing: Mapped[List["Processing"]] = relationship(
        "Processing",
        back_populates="resume",
    )
