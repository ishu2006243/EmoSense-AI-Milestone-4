from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Full name of the user")
    email: EmailStr = Field(..., description="Valid email address")
    password: str = Field(..., min_length=8, max_length=128, description="Password (minimum 8 characters)")
    confirm_password: str = Field(..., description="Confirmation matching the password")

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, values):
        if "password" in values.data and v != values.data["password"]:
            raise ValueError("Passwords do not match.")
        return v

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str):
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(..., min_length=1, description="Account password")


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    created_at: Optional[Any] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class AnalysisRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=5000, description="Text to analyze for emotions and sentiment")
    consent: bool = Field(..., description="User consent to analyze and save this text")

    @field_validator("text")
    @classmethod
    def validate_non_empty(cls, v: str):
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Input text cannot be empty or purely whitespace.")
        return cleaned

    @field_validator("consent")
    @classmethod
    def require_consent(cls, value: bool):
        if not value:
            raise ValueError("Please provide your consent before analyzing your text.")
        return value


class SentimentScores(BaseModel):
    positive: float
    negative: float
    neutral: float
    compound: float


class EmotionScores(BaseModel):
    happiness: float
    sadness: float
    anger: float
    fear: float
    surprise: float
    neutral: float


class RecommendationItem(BaseModel):
    category: str
    title: str
    description: str
    action_steps: List[str]


class EmotionPrediction(BaseModel):
    emotion: str = Field(..., description="GoEmotions label predicted by the transformer.")
    confidence: float = Field(..., ge=0, le=1, description="Sigmoid probability for this label.")


class TransformerModelMetadata(BaseModel):
    name: str
    architecture: str
    threshold: float = Field(..., ge=0, le=1)
    device: str


class BaselineEmotionMetadata(BaseModel):
    primary_emotion: str
    emotion_scores: Dict[str, float]


class TransformerEmotionMetadata(BaseModel):
    available: bool
    model: Optional[TransformerModelMetadata] = None
    message: Optional[str] = None
    threshold: float = Field(..., ge=0, le=1)
    predictions: List[EmotionPrediction]
    scores: Dict[str, float] = Field(default_factory=dict)
    emotion_scores: Dict[str, float]
    mapped_scores: Dict[str, float]


class UrgentSafetyMetadata(BaseModel):
    triggered: bool
    message: str
    india_emergency_number: str
    guidance: List[str]


class AnalysisMetadata(BaseModel):
    consent_given: bool
    baseline: BaselineEmotionMetadata
    transformer: TransformerEmotionMetadata
    urgent_safety: UrgentSafetyMetadata


class AnalysisResponse(BaseModel):
    id: int
    user_id: int
    original_text: str
    processed_text: str
    sentiment: str = Field(..., description="VADER polarity label: positive, negative, or neutral.")
    positive_score: float
    negative_score: float
    neutral_score: float
    compound_score: float = Field(..., description="VADER compound sentiment score from -1 to 1.")
    primary_emotion: str = Field(
        ...,
        description="Recommendation-driving emotion; lexical fallback is used if no transformer label passes its threshold.",
    )
    emotion_scores: Dict[str, float] = Field(
        ...,
        description="Six-category emotion scores for compatibility with the existing application.",
    )
    recommendations: List[Dict[str, Any]]
    explanation: Optional[Dict[str, Any]] = None
    analysis_metadata: Optional[AnalysisMetadata] = None
    created_at: Optional[Any] = None


class SentimentDistribution(BaseModel):
    positive: int = 0
    negative: int = 0
    neutral: int = 0


class DashboardStatsResponse(BaseModel):
    total_analyses: int
    most_frequent_emotion: str
    sentiment_distribution: Dict[str, int]
    emotion_distribution: Dict[str, int]
    detected_emotion_distribution: Dict[str, int]
    sentiment_trends: List[Dict[str, Any]]
    recent_analyses: List[Dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    service: str
    database_connected: bool
    database_details: str



class FeedbackRequest(BaseModel):
    analysis_id: int = Field(..., gt=0)
    recommendation_id: str = Field(..., min_length=1, max_length=100)
    is_helpful: bool
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)

    @field_validator("recommendation_id")
    @classmethod
    def validate_recommendation_id(cls, value: str):
        value = value.strip()
        if not value:
            raise ValueError("Recommendation ID cannot be empty.")
        return value

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: Optional[str]):
        if value is not None:
            value = value.strip()
            return value or None
        return value


class PilotEvaluationRequest(BaseModel):
    emotion_analysis_relevance: int = Field(..., ge=1, le=5)
    recommendation_relevance: int = Field(..., ge=1, le=5)
    recommendation_understandability: int = Field(..., ge=1, le=5)
    recommendation_practicality: int = Field(..., ge=1, le=5)
    recommendation_would_use_again: int = Field(..., ge=1, le=5)
    ease_of_use: int = Field(..., ge=1, le=5)
    interface_experience: int = Field(..., ge=1, le=5)
    overall_satisfaction: int = Field(..., ge=1, le=5)
    written_feedback: Optional[str] = Field(None, max_length=2000)
    suggestions: Optional[str] = Field(None, max_length=2000)
    consent_given: bool

    @field_validator("consent_given")
    @classmethod
    def require_pilot_consent(cls, value: bool):
        if not value:
            raise ValueError("Please agree to the pilot feedback privacy notice.")
        return value

    @field_validator("written_feedback", "suggestions")
    @classmethod
    def normalize_optional_feedback(cls, value: Optional[str]):
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
