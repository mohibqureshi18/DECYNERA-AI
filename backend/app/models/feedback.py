from datetime import date

from sqlalchemy import Date, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TenantScopedMixin, TimestampMixin


class Feedback(TenantScopedMixin, TimestampMixin, Base):
    """Recorded business outcome for a recommendation (feedback and learning loop)."""

    __tablename__ = "feedback"

    feedback_id: Mapped[int] = mapped_column(primary_key=True)
    recommendation_id: Mapped[int] = mapped_column(
        ForeignKey("recommendations.recommendation_id", ondelete="CASCADE"), index=True
    )
    actual_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    outcome_date: Mapped[date | None] = mapped_column(Date)

    recommendation = relationship("Recommendation", back_populates="feedback")
