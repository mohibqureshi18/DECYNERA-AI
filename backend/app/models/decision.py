from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TenantScopedMixin
from app.models.enums import DecisionStatus


class Decision(TenantScopedMixin, Base):
    """Human-in-the-loop approval or rejection of a recommendation."""

    __tablename__ = "decisions"

    decision_id: Mapped[int] = mapped_column(primary_key=True)
    recommendation_id: Mapped[int] = mapped_column(
        ForeignKey("recommendations.recommendation_id", ondelete="CASCADE"), index=True
    )
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"))
    decision_status: Mapped[DecisionStatus] = mapped_column(
        Enum(DecisionStatus, name="decision_status"), nullable=False
    )
    comment: Mapped[str | None] = mapped_column(Text)
    decision_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    recommendation = relationship("Recommendation", back_populates="decisions")
