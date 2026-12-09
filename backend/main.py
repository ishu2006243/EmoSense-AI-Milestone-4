
import os
import json
import csv
import logging
import io
from datetime import datetime
from uuid import uuid4
from typing import Optional, Dict, Any

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status,
    Query,
    Path
)
from fastapi.responses import Response, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle
)
from xml.sax.saxutils import escape

# --------------------------------------------------
# LOCAL MODULES
# --------------------------------------------------

from database import (
    get_db_cursor,
    check_db_health,
    db_manager,
    DB_INTEGRITY_ERRORS
)

from models import (
    FeedbackRequest,
    UserRegisterRequest,
    UserLoginRequest,
    UserResponse,
    TokenResponse,
    AnalysisRequest,
    AnalysisResponse,
    DashboardStatsResponse,
    HealthResponse,
    PilotEvaluationRequest
)

from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)

from preprocessing import preprocess_text
from sentiment import analyze_sentiment
from emotion_detection import detect_emotion

from recommendations import (
    get_recommendations,
    get_milestone3_recommendations,
    AI_ESTIMATE_DISCLAIMER
)

from safety import detect_urgent_self_harm_risk
from transformer_emotion import predict_transformer_emotions


load_dotenv()


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

URGENT_SAFETY_MESSAGE = (
    "Your safety matters. If you may hurt yourself or are in immediate danger, "
    "contact local emergency services now. Please reach out to someone you "
    "trust and seek immediate help from a qualified mental health professional."
)

URGENT_SAFETY_GUIDANCE = [
    "If you are in India, call 112 for emergency help.",
    "If you may act on these thoughts, please do not stay alone; "
    "contact someone you trust to stay with you.",
    "If you can do so safely, move away from anything you could use to hurt yourself.",
    "This is not a diagnosis, and an automated text check may not fully "
    "understand your situation."
]


# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

logger = logging.getLogger("emosense.api")


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="EmoSense AI API",
    description=(
        "AI-Powered Emotional Tone Analyzer and "
        "Well-Being Recommendation System"
    ),
    version="1.0.0"
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:3000",
]

raw_cors = os.getenv("CORS_ORIGINS", "")

environment_origins = [
    origin.strip().strip('"').strip("'").rstrip("/")
    for origin in raw_cors.split(",")
    if origin.strip()
]

origins = list(dict.fromkeys(
    DEFAULT_CORS_ORIGINS + environment_origins
))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("CORS allowed origins: %s", origins)


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def _safe_json_parse(data: Any) -> Any:
    """Parse JSON whether stored as a string or returned natively."""

    if isinstance(data, (dict, list)):
        return data

    if isinstance(data, str):
        try:
            return json.loads(data)
        except (ValueError, TypeError):
            return {}

    return {}


def _transformer_history_summary(metadata: Any) -> Dict[str, Any]:
    """Extract actual transformer detections without inventing legacy results."""

    parsed = _safe_json_parse(metadata)

    if not isinstance(parsed, dict):
        return {
            "model_used": "Lexical baseline",
            "detected_emotions": []
        }

    transformer = parsed.get("transformer")

    if not isinstance(transformer, dict) or not transformer.get("available"):
        return {
            "model_used": "Lexical baseline",
            "detected_emotions": []
        }

    model = transformer.get("model")

    if isinstance(model, dict):
        model_used = (
            model.get("name")
            or model.get("architecture")
            or "Transformer"
        )
    else:
        model_used = "Transformer"

    predictions = transformer.get("predictions")

    detected_emotions = [
        prediction
        for prediction in predictions
        if isinstance(prediction, dict)
        and isinstance(prediction.get("emotion"), str)
        and isinstance(prediction.get("confidence"), (int, float))
    ] if isinstance(predictions, list) else []

    return {
        "model_used": model_used,
        "detected_emotions": detected_emotions
    }


# --------------------------------------------------
# ROOT AND HEALTH
# --------------------------------------------------

@app.get("/", tags=["Health"])
def root():
    return {
        "message": (
            "Welcome to EmoSense AI — Personalized Well-Being "
            "Through AI-Powered Emotional Analysis."
        ),
        "status": "online",
        "docs": "/docs"
    }


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"]
)
def health():
    db_ok, details = check_db_health()

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        service="EmoSense AI Backend",
        database_connected=db_ok,
        database_details=details
    )


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

@app.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Authentication"]
)
def register(req: UserRegisterRequest):

    normalized_email = req.email.strip().lower()

    with get_db_cursor() as cur:

        cur.execute(
            "SELECT id FROM users WHERE LOWER(email) = %s;",
            (normalized_email,)
        )

        existing = cur.fetchone()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "An account with this email address already exists. "
                    "Please log in or use a different email."
                )
            )

        hashed_pwd = hash_password(req.password)

        cur.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (%s, %s, %s);
            """,
            (req.name.strip(), normalized_email, hashed_pwd)
        )

        user_id = cur.lastrowid

        cur.execute(
            """
            SELECT id, name, email, created_at
            FROM users
            WHERE id = %s;
            """,
            (user_id,)
        )

        user_record = cur.fetchone()

    access_token = create_access_token({
        "sub": str(user_id),
        "email": normalized_email
    })

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(
            id=user_record["id"],
            name=user_record["name"],
            email=user_record["email"],
            created_at=str(user_record["created_at"])
            if user_record.get("created_at") else None
        )
    )


# --------------------------------------------------
# USER LOGIN - REACT FRONTEND JSON LOGIN
# --------------------------------------------------

@app.post(
    "/login",
    response_model=TokenResponse,
    tags=["Authentication"]
)
def login(req: UserLoginRequest):

    normalized_email = req.email.strip().lower()

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT id, name, email, password_hash, created_at
            FROM users
            WHERE LOWER(email) = %s;
            """,
            (normalized_email,)
        )

        user = cur.fetchone()

    if not user or not verify_password(
        req.password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please check your credentials.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token({
        "sub": str(user["id"]),
        "email": user["email"]
    })

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            created_at=str(user["created_at"])
            if user.get("created_at") else None
        )
    )


# --------------------------------------------------
# SWAGGER OAUTH2 LOGIN - FORM LOGIN
# --------------------------------------------------

@app.post(
    "/login-swagger",
    response_model=TokenResponse,
    tags=["Authentication"],
    summary="Login for Swagger OAuth2 authentication"
)
def login_swagger(
    form_data: OAuth2PasswordRequestForm = Depends()
):

    normalized_email = form_data.username.strip().lower()

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT id, name, email, password_hash, created_at
            FROM users
            WHERE LOWER(email) = %s;
            """,
            (normalized_email,)
        )

        user = cur.fetchone()

    if not user or not verify_password(
        form_data.password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token({
        "sub": str(user["id"]),
        "email": user["email"]
    })

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            created_at=str(user["created_at"])
            if user.get("created_at") else None
        )
    )


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

@app.get(
    "/me",
    response_model=UserResponse,
    tags=["Authentication"]
)
def get_me(
    current_user: dict = Depends(get_current_user)
):

    return UserResponse(
        id=current_user["id"],
        name=current_user["name"],
        email=current_user["email"],
        created_at=str(current_user["created_at"])
        if current_user.get("created_at") else None
    )


# --------------------------------------------------
# EMOTION AND SENTIMENT ANALYSIS
# --------------------------------------------------

@app.post(
    "/analyze",
    response_model=AnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Analysis"],
    summary="Analyze sentiment and emotions",
    description=(
        "Runs VADER sentiment analysis and local GoEmotions "
        "multi-label inference when a checkpoint is available. "
        "The response distinguishes VADER polarity and scores "
        "from transformer emotion labels and sigmoid probabilities."
    )
)
def analyze_text(
    req: AnalysisRequest,
    current_user: dict = Depends(get_current_user)
):

    text = req.text.strip()

    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text for analysis cannot be empty."
        )

    urgent_safety_triggered = detect_urgent_self_harm_risk(text)

    # 1. Text preprocessing
    preprocessed = preprocess_text(text)
    processed_text = preprocessed["processed_text"]

    # 2. Sentiment analysis
    sentiment_data = analyze_sentiment(text)

    sentiment_label = sentiment_data["sentiment"]
    pos_score = sentiment_data["positive_score"]
    neg_score = sentiment_data["negative_score"]
    neu_score = sentiment_data["neutral_score"]
    comp_score = sentiment_data["compound_score"]

    # 3. Baseline emotion detection
    baseline_emotion_data = detect_emotion(
        text,
        sentiment_compound=comp_score
    )

    # 4. Transformer emotion detection
    transformer_data = predict_transformer_emotions(
        preprocessed["cleaned_text"]
    )

    # 5. Select primary emotion
    # Transformer takes priority when valid mapped scores are available.

    transformer_mapped_scores = transformer_data.get(
        "mapped_scores", {}
    )

    use_transformer = (
        transformer_data.get("available", False)
        and isinstance(transformer_mapped_scores, dict)
        and bool(transformer_mapped_scores)
    )

    if use_transformer:

        primary_emotion = max(
            transformer_mapped_scores,
            key=transformer_mapped_scores.get
        )

        emotion_scores = transformer_mapped_scores.copy()

    else:

        primary_emotion = baseline_emotion_data["primary_emotion"]

        emotion_scores = baseline_emotion_data["emotion_scores"]

    # 6. Analysis metadata
    analysis_metadata = {
        "consent_given": req.consent,

        "baseline": {
            "primary_emotion": baseline_emotion_data["primary_emotion"],
            "emotion_scores": baseline_emotion_data["emotion_scores"]
        },

        "transformer": {
            "available": transformer_data["available"],
            "model": transformer_data["model"],
            "message": transformer_data.get("message"),
            "threshold": transformer_data["threshold"],
            "predictions": transformer_data["emotions"],
            "scores": transformer_data["scores"],
            "emotion_scores": transformer_data["scores"],
            "mapped_scores": transformer_mapped_scores
        },

        "urgent_safety": {
            "triggered": urgent_safety_triggered,
            "message": URGENT_SAFETY_MESSAGE,
            "india_emergency_number": "112",
            "guidance": URGENT_SAFETY_GUIDANCE
        }
    }

    # 7. Well-being recommendations
    if urgent_safety_triggered:

        recommendations = []

    elif use_transformer:

        # The recommendation engine uses original GoEmotions labels.
        # Do not pass mapped labels such as happiness or fear here.

        transformer_scores = transformer_data.get("scores", {})

        if isinstance(transformer_scores, dict) and transformer_scores:

            top_three_emotion_scores = dict(
                sorted(
                    transformer_scores.items(),
                    key=lambda item: item[1],
                    reverse=True
                )[:3]
            )

            recommendations = get_milestone3_recommendations(
                top_three_emotion_scores
            )

        else:

            recommendations = get_recommendations(
                primary_emotion,
                sentiment_label
            )

    else:

        recommendations = get_recommendations(
            primary_emotion,
            sentiment_label
        )

    # Add unique IDs to recommendations
    for recommendation in recommendations:

        recommendation_id = f"REC-{uuid4().hex[:10].upper()}"

        recommendation["recommendation_id"] = recommendation_id
        recommendation["id"] = recommendation_id

    # 8. Explanatory details
    explanation = {
        "emotion_explanation": (
            transformer_data.get("message")
            if use_transformer
            else baseline_emotion_data.get("explanation")
        ),

        "confidence": emotion_scores.get(primary_emotion),

        "sentiment_drivers": sentiment_data.get(
            "influential_words",
            []
        ),

        "disclaimer": AI_ESTIMATE_DISCLAIMER,

        "model": (
            transformer_data["model"]
            if use_transformer
            else "lexical baseline"
        )
    }

    # 9. Save analysis in database
    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            INSERT INTO analysis_results
            (
                user_id,
                original_text,
                processed_text,
                sentiment,
                positive_score,
                negative_score,
                neutral_score,
                compound_score,
                primary_emotion,
                emotion_scores,
                recommendations,
                analysis_metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                user_id,
                text,
                processed_text,
                sentiment_label,
                pos_score,
                neg_score,
                neu_score,
                comp_score,
                primary_emotion,
                json.dumps(emotion_scores),
                json.dumps(recommendations),
                json.dumps(analysis_metadata)
            )
        )

        record_id = cur.lastrowid

        cur.execute(
            "SELECT created_at FROM analysis_results WHERE id = %s;",
            (record_id,)
        )

        saved = cur.fetchone()

        created_at_val = (
            str(saved["created_at"])
            if saved and saved.get("created_at")
            else None
        )

    return AnalysisResponse(
        id=record_id,
        user_id=user_id,
        original_text=text,
        processed_text=processed_text,
        sentiment=sentiment_label,
        positive_score=pos_score,
        negative_score=neg_score,
        neutral_score=neu_score,
        compound_score=comp_score,
        primary_emotion=primary_emotion,
        emotion_scores=emotion_scores,
        recommendations=recommendations,
        explanation=explanation,
        analysis_metadata=analysis_metadata,
        created_at=created_at_val
    )


# --------------------------------------------------
# SUBMIT RECOMMENDATION FEEDBACK
# --------------------------------------------------

@app.post(
    "/feedback",
    status_code=status.HTTP_201_CREATED,
    tags=["Feedback"]
)
def submit_feedback(
    req: FeedbackRequest,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT recommendations
            FROM analysis_results
            WHERE id = %s AND user_id = %s;
            """,
            (req.analysis_id, user_id)
        )

        analysis = cur.fetchone()

        if not analysis:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Analysis record not found or access denied."
            )

        recommendations = _safe_json_parse(
            analysis["recommendations"]
        )

        if not isinstance(recommendations, list):
            recommendations = []

        match = next(
            (
                item
                for item in recommendations
                if isinstance(item, dict)
                and req.recommendation_id in {
                    item.get("recommendation_id"),
                    item.get("id")
                }
            ),
            None
        )

        if match is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recommendation not found in this analysis."
            )

        cur.execute(
            """
            INSERT INTO recommendation_feedback
            (
                user_id,
                analysis_id,
                recommendation_id,
                is_helpful,
                rating,
                comment
            )
            VALUES (%s, %s, %s, %s, %s, %s);
            """,
            (
                user_id,
                req.analysis_id,
                req.recommendation_id,
                req.is_helpful,
                req.rating,
                req.comment
            )
        )

        feedback_id = cur.lastrowid

        cur.execute(
            """
            SELECT
                feedback_id,
                analysis_id,
                recommendation_id,
                is_helpful,
                rating,
                comment,
                created_at
            FROM recommendation_feedback
            WHERE feedback_id = %s AND user_id = %s;
            """,
            (feedback_id, user_id)
        )

        saved = cur.fetchone()

    return {
        "message": "Feedback submitted successfully.",
        "feedback_id": saved["feedback_id"],
        "analysis_id": saved["analysis_id"],
        "recommendation_id": saved["recommendation_id"],
        "is_helpful": bool(saved["is_helpful"]),
        "rating": saved["rating"],
        "comment": saved["comment"],
        "created_at": str(saved["created_at"])
    }


# --------------------------------------------------
# FEEDBACK HISTORY
# --------------------------------------------------

@app.get(
    "/feedback",
    tags=["Feedback"]
)
def get_feedback_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT
                feedback_id,
                analysis_id,
                recommendation_id,
                is_helpful,
                rating,
                comment,
                created_at
            FROM recommendation_feedback
            WHERE user_id = %s
            ORDER BY created_at DESC, feedback_id DESC
            LIMIT %s OFFSET %s;
            """,
            (user_id, limit, offset)
        )

        rows = cur.fetchall()

    return [
        {
            "feedback_id": row["feedback_id"],
            "analysis_id": row["analysis_id"],
            "recommendation_id": row["recommendation_id"],
            "is_helpful": bool(row["is_helpful"]),
            "rating": row["rating"],
            "comment": row["comment"],
            "created_at": str(row["created_at"])
        }
        for row in rows
    ]


# --------------------------------------------------
# FEEDBACK ANALYTICS
# --------------------------------------------------

@app.get(
    "/feedback/analytics",
    tags=["Feedback"]
)
def get_feedback_analytics(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT is_helpful, rating
            FROM recommendation_feedback
            WHERE user_id = %s;
            """,
            (user_id,)
        )

        rows = cur.fetchall()

    total = len(rows)

    helpful = sum(
        bool(row["is_helpful"])
        for row in rows
    )

    not_helpful = total - helpful

    rating_distribution = {
        str(rating): 0
        for rating in range(1, 6)
    }

    rating_total = 0

    for row in rows:

        rating = int(row["rating"])

        if 1 <= rating <= 5:
            rating_distribution[str(rating)] += 1
            rating_total += rating

    return {
        "total_feedback": total,

        "average_rating": (
            round(rating_total / total, 2)
            if total else 0.0
        ),

        "helpful_count": helpful,
        "not_helpful_count": not_helpful,

        "helpful_percentage": (
            round(helpful / total * 100, 2)
            if total else 0.0
        ),

        "not_helpful_percentage": (
            round(not_helpful / total * 100, 2)
            if total else 0.0
        ),

        "rating_distribution": rating_distribution
    }


# --------------------------------------------------
# PILOT EVALUATION
# --------------------------------------------------

PILOT_EVALUATION_RATING_FIELDS = (
    "emotion_analysis_relevance",
    "recommendation_relevance",
    "recommendation_understandability",
    "recommendation_practicality",
    "recommendation_would_use_again",
    "ease_of_use",
    "interface_experience",
    "overall_satisfaction",
)


def _pilot_evaluation_is_admin(current_user: dict) -> bool:
    allowed_emails = {
        email.strip().casefold()
        for email in os.getenv("PILOT_EVALUATION_ADMIN_EMAILS", "").split(",")
        if email.strip()
    }
    current_email = str(current_user.get("email", "")).strip().casefold()
    return bool(allowed_emails and current_email in allowed_emails)


@app.post(
    "/pilot-evaluation",
    status_code=status.HTTP_201_CREATED,
    tags=["Pilot Evaluation"],
    summary="Submit confidential pilot evaluation ratings"
)
def submit_pilot_evaluation(
    req: PilotEvaluationRequest,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["id"]
    values = tuple(
        getattr(req, field)
        for field in PILOT_EVALUATION_RATING_FIELDS
    )
    values += (
        req.written_feedback,
        req.suggestions,
        req.consent_given,
    )

    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT response_id
                FROM pilot_evaluation_responses
                WHERE user_id = %s;
                """,
                (user_id,)
            )

            if cur.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A pilot evaluation has already been submitted for this account."
                )

            cur.execute(
                """
                INSERT INTO pilot_evaluation_responses
                (
                    user_id,
                    emotion_analysis_relevance,
                    recommendation_relevance,
                    recommendation_understandability,
                    recommendation_practicality,
                    recommendation_would_use_again,
                    ease_of_use,
                    interface_experience,
                    overall_satisfaction,
                    written_feedback,
                    suggestions,
                    consent_given
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (user_id, *values)
            )
    except DB_INTEGRITY_ERRORS as exc:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT response_id
                FROM pilot_evaluation_responses
                WHERE user_id = %s;
                """,
                (user_id,)
            )
            duplicate = cur.fetchone()

        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A pilot evaluation has already been submitted for this account."
            ) from exc
        raise

    return {
        "message": "Thank you. Your confidential pilot feedback has been recorded.",
        "submitted": True
    }


@app.get(
    "/pilot-evaluation/status",
    tags=["Pilot Evaluation"],
    summary="Check whether the current account has submitted pilot feedback"
)
def get_pilot_evaluation_status(
    current_user: dict = Depends(get_current_user)
):
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT response_id
            FROM pilot_evaluation_responses
            WHERE user_id = %s;
            """,
            (current_user["id"],)
        )
        submitted = cur.fetchone() is not None

    return {"submitted": submitted}


@app.get(
    "/pilot-evaluation/summary",
    tags=["Pilot Evaluation"],
    summary="Get de-identified aggregate pilot evaluation statistics"
)
def get_pilot_evaluation_summary(
    current_user: dict = Depends(get_current_user)
):
    if not _pilot_evaluation_is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Pilot evaluation summaries are restricted to authorized evaluators."
        )

    valid_ratings = " AND ".join(
        f"{field} BETWEEN 1 AND 5"
        for field in PILOT_EVALUATION_RATING_FIELDS
    )

    with get_db_cursor() as cur:
        cur.execute(
            f"""
            SELECT
                COUNT(*) AS valid_response_count,
                COUNT(DISTINCT user_id) AS participant_count,
                AVG(emotion_analysis_relevance) AS emotion_analysis_relevance,
                AVG(recommendation_relevance) AS recommendation_relevance,
                AVG(recommendation_understandability) AS recommendation_understandability,
                AVG(recommendation_practicality) AS recommendation_practicality,
                AVG(recommendation_would_use_again) AS recommendation_would_use_again,
                AVG((
                    recommendation_relevance
                    + recommendation_understandability
                    + recommendation_practicality
                    + recommendation_would_use_again
                ) / 4.0) AS recommendation_usefulness,
                AVG(ease_of_use) AS ease_of_use,
                AVG(interface_experience) AS interface_experience,
                AVG(overall_satisfaction) AS overall_satisfaction,
                SUM(CASE WHEN overall_satisfaction IN (4, 5) THEN 1 ELSE 0 END)
                    AS high_satisfaction_count,
                SUM(CASE
                    WHEN written_feedback IS NOT NULL
                        AND TRIM(written_feedback) <> ''
                    THEN 1 ELSE 0
                END) AS written_feedback_count,
                SUM(CASE
                    WHEN suggestions IS NOT NULL
                        AND TRIM(suggestions) <> ''
                    THEN 1 ELSE 0
                END) AS suggestion_count
            FROM pilot_evaluation_responses
            WHERE consent_given = 1 AND {valid_ratings};
            """
        )
        stats = cur.fetchone()

    response_count = int(stats["valid_response_count"] or 0)
    high_satisfaction_count = int(stats["high_satisfaction_count"] or 0)
    satisfaction_percentage = (
        round(high_satisfaction_count / response_count * 100, 2)
        if response_count
        else None
    )
    average_fields = (
        "emotion_analysis_relevance",
        "recommendation_relevance",
        "recommendation_understandability",
        "recommendation_practicality",
        "recommendation_would_use_again",
        "recommendation_usefulness",
        "ease_of_use",
        "interface_experience",
        "overall_satisfaction",
    )

    return {
        "participant_count": int(stats["participant_count"] or 0),
        "valid_response_count": response_count,
        "rating_averages": {
            field: (
                round(float(stats[field]), 2)
                if stats[field] is not None
                else None
            )
            for field in average_fields
        },
        "high_satisfaction_count": high_satisfaction_count,
        "satisfaction_percentage": satisfaction_percentage,
        "satisfaction_target_met": (
            satisfaction_percentage >= 80
            if satisfaction_percentage is not None
            else None
        ),
        "written_feedback_count": int(stats["written_feedback_count"] or 0),
        "suggestion_count": int(stats["suggestion_count"] or 0),
    }


# --------------------------------------------------
# ANALYSIS HISTORY
# --------------------------------------------------

@app.get(
    "/analysis-history",
    tags=["Analysis"]
)
def get_analysis_history(
    sentiment: Optional[str] = Query(
        None,
        description="Filter by sentiment: positive, negative, neutral"
    ),

    emotion: Optional[str] = Query(
        None,
        description="Filter by primary emotion"
    ),

    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),

    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    query = """
        SELECT
            id,
            user_id,
            original_text,
            processed_text,
            sentiment,
            positive_score,
            negative_score,
            neutral_score,
            compound_score,
            primary_emotion,
            emotion_scores,
            recommendations,
            analysis_metadata,
            created_at
        FROM analysis_results
        WHERE user_id = %s
    """

    params = [user_id]

    if sentiment:

        query += " AND LOWER(sentiment) = %s"

        params.append(sentiment.strip().lower())

    if emotion:

        query += " AND LOWER(primary_emotion) = %s"

        params.append(emotion.strip().lower())

    query += " ORDER BY created_at DESC LIMIT %s OFFSET %s;"

    params.extend([limit, offset])

    with get_db_cursor() as cur:

        cur.execute(query, tuple(params))

        rows = cur.fetchall()

    results = []

    for r in rows:

        results.append({
            "id": r["id"],
            "user_id": r["user_id"],
            "original_text": r["original_text"],
            "processed_text": r["processed_text"],
            "sentiment": r["sentiment"],

            "positive_score": float(r["positive_score"]),
            "negative_score": float(r["negative_score"]),
            "neutral_score": float(r["neutral_score"]),
            "compound_score": float(r["compound_score"]),

            "primary_emotion": r["primary_emotion"],

            "emotion_scores": _safe_json_parse(
                r["emotion_scores"]
            ),

            "recommendations": _safe_json_parse(
                r["recommendations"]
            ),

            "analysis_metadata": _safe_json_parse(
                r.get("analysis_metadata")
            ),

            "created_at": str(r["created_at"])
            if r.get("created_at") else None
        })

    return results


@app.get(
    "/analysis-history/export/csv",
    response_class=StreamingResponse,
    tags=["Analysis"]
)
def export_analysis_history_csv(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["id"]

    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                user_id,
                original_text,
                processed_text,
                sentiment,
                positive_score,
                negative_score,
                neutral_score,
                compound_score,
                primary_emotion,
                emotion_scores,
                recommendations,
                created_at
            FROM analysis_results
            WHERE user_id = %s
            ORDER BY created_at DESC;
            """,
            (user_id,)
        )
        rows = cur.fetchall()

    headers = [
        "Analysis ID",
        "User ID",
        "Original Text",
        "Processed Text",
        "Sentiment",
        "Positive Score",
        "Negative Score",
        "Neutral Score",
        "Compound Score",
        "Primary Emotion",
        "Emotion Scores",
        "Recommendations",
        "Created At"
    ]

    def generate_csv():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(headers)
        yield buffer.getvalue()

        buffer.seek(0)
        buffer.truncate(0)

        for row in rows:
            writer.writerow([
                row["id"],
                row["user_id"],
                row["original_text"],
                row["processed_text"],
                row["sentiment"],
                row["positive_score"],
                row["negative_score"],
                row["neutral_score"],
                row["compound_score"],
                row["primary_emotion"],
                json.dumps(
                    _safe_json_parse(row["emotion_scores"]),
                    ensure_ascii=False
                ),
                json.dumps(
                    _safe_json_parse(row["recommendations"]),
                    ensure_ascii=False
                ),
                row["created_at"]
            ])
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return StreamingResponse(
        generate_csv(),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                'attachment; filename="analysis_history.csv"'
        }
    )


@app.get(
    "/analysis-history/export/pdf",
    response_class=Response,
    responses={
        200: {
            "description": "Download the authenticated user's analysis report.",
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            }
        }
    },
    tags=["Analysis"]
)
def export_analysis_history_pdf(
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user["id"]

    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                original_text,
                sentiment,
                positive_score,
                negative_score,
                neutral_score,
                compound_score,
                primary_emotion,
                emotion_scores,
                recommendations,
                analysis_metadata,
                created_at
            FROM analysis_results
            WHERE user_id = %s
            ORDER BY created_at DESC;
            """,
            (user_id,)
        )
        rows = cur.fetchall()

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="MoodMentorTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#234E70"),
        alignment=TA_CENTER,
        spaceAfter=6
    ))
    styles.add(ParagraphStyle(
        name="MoodMentorSubtitle",
        parent=styles["Normal"],
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#36566F"),
        alignment=TA_CENTER,
        spaceAfter=8
    ))
    styles.add(ParagraphStyle(
        name="MoodMentorSection",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#234E70"),
        spaceBefore=9,
        spaceAfter=4,
        keepWithNext=True
    ))
    styles.add(ParagraphStyle(
        name="MoodMentorBody",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13,
        spaceAfter=4,
        wordWrap="CJK"
    ))
    styles.add(ParagraphStyle(
        name="MoodMentorSmall",
        parent=styles["BodyText"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#555555"),
        alignment=TA_CENTER
    ))

    def safe_paragraph_text(value, fallback="Not available"):
        if value is None or isinstance(value, (dict, list, tuple, set)):
            return fallback

        text = str(value).strip()
        if not text:
            return fallback

        text = "".join(
            character
            for character in text
            if character in "\t\n\r" or ord(character) >= 32
        )
        return escape(text).replace("\r\n", "\n").replace(
            "\r", "\n"
        ).replace("\n", "<br/>")

    def score_table(scores, first_column_heading):
        if not isinstance(scores, dict) or not scores:
            return Paragraph("Not available", styles["MoodMentorBody"])

        data = [[
            Paragraph(f"<b>{escape(first_column_heading)}</b>", styles["MoodMentorBody"]),
            Paragraph("<b>Score</b>", styles["MoodMentorBody"])
        ]]
        for label, score in sorted(scores.items(), key=lambda item: str(item[0])):
            if isinstance(score, (int, float)):
                score_text = f"{score:.3f}"
            else:
                score_text = safe_paragraph_text(score)
            data.append([
                Paragraph(safe_paragraph_text(label), styles["MoodMentorBody"]),
                Paragraph(score_text, styles["MoodMentorBody"])
            ])

        table = Table(data, colWidths=[3.5 * inch, 1.5 * inch], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF1F6")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#234E70")),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C7D3DD")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)
        ]))
        return table

    def explanation_text(metadata):
        if not isinstance(metadata, dict):
            return None

        explanation = metadata.get("explanation")
        if isinstance(explanation, str) and explanation.strip():
            return explanation
        if isinstance(explanation, dict):
            explanation = explanation.get("emotion_explanation")
            if isinstance(explanation, str) and explanation.strip():
                return explanation

        transformer = metadata.get("transformer")
        if isinstance(transformer, dict):
            message = transformer.get("message")
            if isinstance(message, str) and message.strip():
                return message

        return None

    story = [
        Paragraph("MoodMentor AI", styles["MoodMentorTitle"]),
        Paragraph("Emotional Well-being Analysis Report", styles["MoodMentorSubtitle"]),
        Paragraph(
            "Report generated: "
            + safe_paragraph_text(datetime.now().astimezone().strftime(
                "%B %d, %Y at %H:%M %Z"
            )),
            styles["MoodMentorSmall"]
        ),
        Spacer(1, 0.2 * inch)
    ]

    if not rows:
        story.append(Paragraph(
            "No analysis records were found for this account.",
            styles["MoodMentorBody"]
        ))

    for row in rows:
        story.append(Paragraph(
            f"Analysis Record {safe_paragraph_text(row.get('id'))}",
            styles["Heading1"]
        ))
        story.append(Paragraph(
            "<b>Analysis date:</b> "
            + safe_paragraph_text(row.get("created_at")),
            styles["MoodMentorBody"]
        ))

        story.append(Paragraph("Original Analyzed Text", styles["MoodMentorSection"]))
        story.append(Paragraph(
            safe_paragraph_text(row.get("original_text")),
            styles["MoodMentorBody"]
        ))

        story.append(Paragraph("Primary Detected Emotion", styles["MoodMentorSection"]))
        story.append(Paragraph(
            safe_paragraph_text(row.get("primary_emotion")),
            styles["MoodMentorBody"]
        ))

        story.append(Paragraph("Emotion Scores", styles["MoodMentorSection"]))
        story.append(score_table(
            _safe_json_parse(row.get("emotion_scores")),
            "Emotion"
        ))

        story.append(Paragraph("Sentiment", styles["MoodMentorSection"]))
        story.append(Paragraph(
            safe_paragraph_text(row.get("sentiment")),
            styles["MoodMentorBody"]
        ))
        sentiment_scores = {
            "Positive": row.get("positive_score"),
            "Negative": row.get("negative_score"),
            "Neutral": row.get("neutral_score"),
            "Compound": row.get("compound_score")
        }
        story.append(score_table(sentiment_scores, "Sentiment score"))

        story.append(Paragraph("Personalized Recommendations", styles["MoodMentorSection"]))
        recommendations = _safe_json_parse(row.get("recommendations"))
        if isinstance(recommendations, dict):
            recommendations = [recommendations]
        if not isinstance(recommendations, list) or not recommendations:
            story.append(Paragraph(
                "No recommendations recorded.",
                styles["MoodMentorBody"]
            ))
        else:
            for index, recommendation in enumerate(recommendations, start=1):
                if isinstance(recommendation, dict):
                    title = (
                        recommendation.get("title")
                        or recommendation.get("category")
                        or f"Recommendation {index}"
                    )
                    story.append(Paragraph(
                        f"<b>{safe_paragraph_text(title)}</b>",
                        styles["MoodMentorBody"]
                    ))
                    description = recommendation.get("description")
                    if description:
                        story.append(Paragraph(
                            safe_paragraph_text(description),
                            styles["MoodMentorBody"]
                        ))
                    steps = recommendation.get("action_steps")
                    if isinstance(steps, list):
                        for step in steps:
                            if step is not None:
                                story.append(Paragraph(
                                    "- " + safe_paragraph_text(step),
                                    styles["MoodMentorBody"]
                                ))
                elif isinstance(recommendation, (str, int, float)):
                    story.append(Paragraph(
                        safe_paragraph_text(recommendation),
                        styles["MoodMentorBody"]
                    ))

        story.append(Paragraph("AI Explanation", styles["MoodMentorSection"]))
        metadata = _safe_json_parse(row.get("analysis_metadata"))
        explanation = explanation_text(metadata)
        story.append(Paragraph(
            safe_paragraph_text(
                explanation,
                "No AI explanation is available for this record."
            ),
            styles["MoodMentorBody"]
        ))
        story.append(Spacer(1, 0.15 * inch))

    pdf_buffer = io.BytesIO()
    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title="MoodMentor AI Emotional Well-being Analysis Report",
        author="MoodMentor AI"
    )

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawRightString(
            letter[0] - 0.75 * inch,
            0.4 * inch,
            f"Page {doc.page}"
        )
        canvas.restoreState()

    document.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number
    )

    return Response(
        content=pdf_buffer.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition":
                'attachment; filename="analysis_history.pdf"'
        }
    )


# --------------------------------------------------
# GET SINGLE ANALYSIS RECORD
# --------------------------------------------------

@app.get(
    "/analysis-history/{analysis_id}",
    tags=["Analysis"]
)
def get_analysis_record(
    analysis_id: int = Path(..., gt=0),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT
                id,
                user_id,
                original_text,
                processed_text,
                sentiment,
                positive_score,
                negative_score,
                neutral_score,
                compound_score,
                primary_emotion,
                emotion_scores,
                recommendations,
                analysis_metadata,
                created_at
            FROM analysis_results
            WHERE id = %s AND user_id = %s;
            """,
            (analysis_id, user_id)
        )

        record = cur.fetchone()

    if not record:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis record not found or access denied."
        )

    return {
        "id": record["id"],
        "user_id": record["user_id"],
        "original_text": record["original_text"],
        "processed_text": record["processed_text"],
        "sentiment": record["sentiment"],

        "positive_score": float(record["positive_score"]),
        "negative_score": float(record["negative_score"]),
        "neutral_score": float(record["neutral_score"]),
        "compound_score": float(record["compound_score"]),

        "primary_emotion": record["primary_emotion"],

        "emotion_scores": _safe_json_parse(
            record["emotion_scores"]
        ),

        "recommendations": _safe_json_parse(
            record["recommendations"]
        ),

        "analysis_metadata": _safe_json_parse(
            record.get("analysis_metadata")
        ),

        "created_at": str(record["created_at"])
        if record.get("created_at") else None
    }


# --------------------------------------------------
# DELETE ANALYSIS RECORD
# --------------------------------------------------

@app.delete(
    "/analysis-history/{analysis_id}",
    status_code=status.HTTP_200_OK,
    tags=["Analysis"]
)
def delete_analysis_record(
    analysis_id: int = Path(..., gt=0),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        cur.execute(
            """
            SELECT id
            FROM analysis_results
            WHERE id = %s AND user_id = %s;
            """,
            (analysis_id, user_id)
        )

        record = cur.fetchone()

        if not record:

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Analysis record not found or access denied."
            )

        cur.execute(
            """
            DELETE FROM analysis_results
            WHERE id = %s AND user_id = %s;
            """,
            (analysis_id, user_id)
        )

    return {
        "message": "Analysis record successfully deleted.",
        "id": analysis_id
    }


# --------------------------------------------------
# DASHBOARD STATISTICS
# --------------------------------------------------

@app.get(
    "/dashboard/stats",
    response_model=DashboardStatsResponse,
    tags=["Dashboard"]
)
def get_dashboard_stats(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    with get_db_cursor() as cur:

        # Total analyses
        cur.execute(
            """
            SELECT COUNT(*) AS total
            FROM analysis_results
            WHERE user_id = %s;
            """,
            (user_id,)
        )

        count_row = cur.fetchone()

        total_analyses = (
            count_row["total"]
            if count_row else 0
        )

        # Sentiment distribution
        sentiment_dist = {
            "positive": 0,
            "negative": 0,
            "neutral": 0
        }

        cur.execute(
            """
            SELECT LOWER(sentiment) AS sentiment_val,
                   COUNT(*) AS cnt
            FROM analysis_results
            WHERE user_id = %s
            GROUP BY LOWER(sentiment);
            """,
            (user_id,)
        )

        for row in cur.fetchall():

            sentiment_value = row["sentiment_val"]

            if sentiment_value in sentiment_dist:
                sentiment_dist[sentiment_value] = row["cnt"]

        # Primary emotion distribution
        emotion_dist = {
            "happiness": 0,
            "sadness": 0,
            "anger": 0,
            "fear": 0,
            "surprise": 0,
            "neutral": 0
        }

        cur.execute(
            """
            SELECT LOWER(primary_emotion) AS emotion_val,
                   COUNT(*) AS cnt
            FROM analysis_results
            WHERE user_id = %s
            GROUP BY LOWER(primary_emotion);
            """,
            (user_id,)
        )

        for row in cur.fetchall():

            emotion_value = row["emotion_val"]

            if emotion_value in emotion_dist:
                emotion_dist[emotion_value] = row["cnt"]

        # Transformer detected emotion distribution
        detected_emotion_dist: Dict[str, int] = {}

        cur.execute(
            """
            SELECT analysis_metadata
            FROM analysis_results
            WHERE user_id = %s;
            """,
            (user_id,)
        )

        for row in cur.fetchall():

            transformer_summary = _transformer_history_summary(
                row.get("analysis_metadata")
            )

            for prediction in transformer_summary["detected_emotions"]:

                emotion = prediction["emotion"].strip().lower()

                if emotion:

                    detected_emotion_dist[emotion] = (
                        detected_emotion_dist.get(emotion, 0) + 1
                    )

        # Most frequent emotion
        if total_analyses > 0 and emotion_dist:

            most_frequent_emotion = max(
                emotion_dist,
                key=emotion_dist.get
            )

        else:

            most_frequent_emotion = "None yet"

        # Sentiment trends
        cur.execute(
            """
            SELECT id, sentiment, compound_score, created_at
            FROM analysis_results
            WHERE user_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 30;
            """,
            (user_id,)
        )

        trend_rows = cur.fetchall()

        # Recent five analyses
        cur.execute(
            """
            SELECT
                id,
                user_id,
                original_text,
                sentiment,
                primary_emotion,
                created_at,
                positive_score,
                negative_score,
                neutral_score,
                compound_score,
                analysis_metadata
            FROM analysis_results
            WHERE user_id = %s
            ORDER BY created_at DESC, id DESC
            LIMIT 5;
            """,
            (user_id,)
        )

        recent_rows = cur.fetchall()

    # Prepare recent analysis records
    recent_analyses = []

    for r in recent_rows:

        original_text = r["original_text"] or ""

        recent_analyses.append({
            "id": r["id"],
            "user_id": r["user_id"],

            "original_text": (
                original_text[:120]
                + ("..." if len(original_text) > 120 else "")
            ),

            "sentiment": r["sentiment"],
            "primary_emotion": r["primary_emotion"],
            "compound_score": float(r["compound_score"]),

            "created_at": str(r["created_at"])
            if r.get("created_at") else None,

            **_transformer_history_summary(
                r.get("analysis_metadata")
            )
        })

    # Prepare sentiment trend records
    sentiment_trends = [
        {
            "analysis_id": row["id"],

            "created_at": str(row["created_at"])
            if row.get("created_at") else None,

            "sentiment": row["sentiment"],
            "compound_score": float(row["compound_score"])
        }

        for row in reversed(trend_rows)
    ]

    return DashboardStatsResponse(
        total_analyses=total_analyses,
        most_frequent_emotion=most_frequent_emotion,
        sentiment_distribution=sentiment_dist,
        emotion_distribution=emotion_dist,

        detected_emotion_distribution=dict(
            sorted(detected_emotion_dist.items())
        ),

        sentiment_trends=sentiment_trends,
        recent_analyses=recent_analyses
    )


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=True
    )
