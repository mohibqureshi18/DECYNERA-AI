import enum


class UserRole(str, enum.Enum):
    owner = "owner"
    manager = "manager"
    member = "member"


class Priority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class RecommendationStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    executed = "executed"


class DecisionStatus(str, enum.Enum):
    approved = "approved"
    rejected = "rejected"


class IntelligenceModule(str, enum.Enum):
    business_intelligence = "business_intelligence"
    customer_intelligence = "customer_intelligence"
    next_best_action = "next_best_action"
    campaign_optimization = "campaign_optimization"
    content_strategy = "content_strategy"
    business_planning = "business_planning"


class UploadStatus(str, enum.Enum):
    processing = "processing"
    completed = "completed"
    failed = "failed"
