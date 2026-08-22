from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class CategoryEnum(str, Enum):
    BILLING = "billing"
    BUG = "bug"
    FEATURE = "feature"
    ACCOUNT = "account"
    OTHER = "other"


class UrgencyEnum(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class TeamEnum(str, Enum):
    FINANCE = "finance"
    ENGINEERING = "engineering"
    PRODUCT = "product"
    SUPPORT = "support"
    SECURITY = "security"


class TriageRequest(BaseModel):
    text: str = Field(
        ...,
        description="The customer support message, feedback, or error description to triage",
        json_schema_extra={"example": "I was charged twice for invoice #INV-9402 on my Visa card."},
    )

    @field_validator("text")
    @classmethod
    def validate_text_length(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Field 'text' cannot be empty or whitespace only")
        if len(stripped) > 2000:
            raise ValueError("Field 'text' cannot exceed 2000 characters")
        return stripped


class TriageResponse(BaseModel):
    category: CategoryEnum = Field(..., description="Classified category from closed list")
    urgency: UrgencyEnum = Field(..., description="Assessed urgency level")
    suggested_team: TeamEnum = Field(..., description="Internal department to route the message to")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0")
    reason: str = Field(..., min_length=5, description="One concise sentence explaining the classification")
    key_entities: List[str] = Field(default_factory=list, description="Extracted keywords, IDs, or product names")
    needs_human_review: bool = Field(default=False, description="Flag indicating whether human verification is advised")
