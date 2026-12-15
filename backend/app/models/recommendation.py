from sqlalchemy import Enum, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TenantScopedMixin, TimestampMixin
from app.models.enums import IntelligenceModule, Priority, RecommendationStatus


class Recommendation(TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "recommendations"

    recommendation_id: Mapped[int] = mapped_column(primary_key=True)
    module: Mapped[IntelligenceModule] = mapped_column(
        Enum(IntelligenceModule, name="intelligence_module"), nullable=False
    )
    recommendation_text: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict | None] = mapped_column(JSON)  # Rule-Based Evidence output
    target_customer_id: Mapped[str | None] = mapped_column(String(64))
    priority: Mapped[Priority] = mapped_column(
        Enum(Priority, name="priority"), default=Priority.medium, nullable=False
    )
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(RecommendationStatus, name="recommendation_status"),
        default=RecommendationStatus.pending,
        nullable=False,
    )
    is_simulated: Mapped[bool] = mapped_column(default=False, nullable=False)

    decisions = relationship("Decision", back_populates="recommendation")
    feedback = relationship("Feedback", back_populates="recommendation")
