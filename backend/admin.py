import csv
import io
from typing import Any, Dict, Iterable, List, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from auth import get_current_admin
from database import get_db_cursor


router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(get_current_admin)]
)

PILOT_RATING_FIELDS = (
    "emotion_analysis_relevance",
    "recommendation_relevance",
    "recommendation_understandability",
    "recommendation_practicality",
    "recommendation_would_use_again",
    "ease_of_use",
    "interface_experience",
    "overall_satisfaction",
)


def _pilot_validity_clause() -> str:
    return " AND ".join(
        f"{field} BETWEEN 1 AND 5"
        for field in PILOT_RATING_FIELDS
    )


def _date_value(value: Any) -> str:
    return str(value) if value is not None else ""


def _csv_cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _csv_response(
    filename: str,
    columns: Sequence[str],
    rows: Iterable[Sequence[Any]]
) -> StreamingResponse:
    def generate():
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(columns)
        yield buffer.getvalue()

        for row in rows:
            buffer.seek(0)
            buffer.truncate(0)
            writer.writerow([_csv_cell(value) for value in row])
            yield buffer.getvalue()

    return StreamingResponse(
        generate(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.get("/overview")
def get_admin_overview() -> Dict[str, Any]:
    with get_db_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM users;")
        total_users = int(cur.fetchone()["total"] or 0)

        cur.execute("SELECT COUNT(*) AS total FROM analysis_results;")
        total_analyses = int(cur.fetchone()["total"] or 0)

        cur.execute(
            """
            SELECT COUNT(*) AS total, AVG(rating) AS average_rating
            FROM recommendation_feedback;
            """
        )
        feedback = cur.fetchone()

        cur.execute(
            f"""
            SELECT
                COUNT(DISTINCT user_id) AS participants,
                COUNT(*) AS responses,
                SUM(CASE WHEN overall_satisfaction IN (4, 5) THEN 1 ELSE 0 END)
                    AS high_satisfaction
            FROM pilot_evaluation_responses
            WHERE consent_given = 1 AND {_pilot_validity_clause()};
            """
        )
        pilot = cur.fetchone()

    response_count = int(pilot["responses"] or 0)
    high_satisfaction_count = int(pilot["high_satisfaction"] or 0)
    satisfaction_percentage = (
        round(high_satisfaction_count / response_count * 100, 2)
        if response_count
        else None
    )

    return {
        "total_users": total_users,
        "total_analyses": total_analyses,
        "total_feedback": int(feedback["total"] or 0),
        "total_pilot_submissions": response_count,
        "pilot_participants": int(pilot["participants"] or 0),
        "average_feedback_rating": (
            round(float(feedback["average_rating"]), 2)
            if feedback["average_rating"] is not None
            else None
        ),
        "pilot_satisfaction_percentage": satisfaction_percentage,
        "pilot_satisfaction_target": 80,
        "pilot_satisfaction_target_met": (
            satisfaction_percentage >= 80
            if satisfaction_percentage is not None
            else None
        ),
    }


@router.get("/users")
def get_admin_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str = Query("", max_length=120),
    sort: str = Query("desc")
) -> Dict[str, Any]:
    if sort not in {"asc", "desc"}:
        raise HTTPException(status_code=422, detail="Sort must be 'asc' or 'desc'.")

    search_term = search.strip()
    search_clause = ""
    params: List[Any] = []
    if search_term:
        search_clause = "WHERE LOWER(u.name) LIKE LOWER(%s) OR LOWER(u.email) LIKE LOWER(%s)"
        wildcard = f"%{search_term}%"
        params.extend((wildcard, wildcard))

    with get_db_cursor() as cur:
        cur.execute(
            f"SELECT COUNT(*) AS total FROM users u {search_clause};",
            tuple(params)
        )
        total = int(cur.fetchone()["total"] or 0)
        cur.execute(
            f"""
            SELECT
                u.id,
                u.name,
                u.email,
                u.created_at,
                COUNT(a.id) AS analysis_count
            FROM users u
            LEFT JOIN analysis_results a ON a.user_id = u.id
            {search_clause}
            GROUP BY u.id, u.name, u.email, u.created_at
            ORDER BY u.created_at {sort.upper()}, u.id {sort.upper()}
            LIMIT %s OFFSET %s;
            """,
            tuple(params + [page_size, (page - 1) * page_size])
        )
        rows = cur.fetchall()

    return {
        "items": [
            {
                "id": row["id"],
                "name": row["name"],
                "email": row["email"],
                "created_at": _date_value(row["created_at"]),
                "analysis_count": int(row["analysis_count"] or 0),
            }
            for row in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "sort": sort,
    }


@router.get("/analytics/emotions")
def get_emotion_analytics() -> Dict[str, Any]:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT LOWER(primary_emotion) AS emotion, COUNT(*) AS total
            FROM analysis_results
            GROUP BY LOWER(primary_emotion)
            ORDER BY total DESC, emotion ASC;
            """
        )
        rows = cur.fetchall()

    distribution = [
        {"emotion": row["emotion"], "count": int(row["total"])}
        for row in rows
    ]
    return {
        "total_analyses": sum(row["count"] for row in distribution),
        "emotion_distribution": distribution,
        "most_frequent_emotion": distribution[0]["emotion"] if distribution else None,
    }


@router.get("/analytics/sentiment")
def get_sentiment_analytics() -> Dict[str, Any]:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT LOWER(sentiment) AS sentiment, COUNT(*) AS total
            FROM analysis_results
            GROUP BY LOWER(sentiment)
            ORDER BY sentiment ASC;
            """
        )
        rows = cur.fetchall()

    return {
        "sentiment_distribution": [
            {"sentiment": row["sentiment"], "count": int(row["total"])}
            for row in rows
        ]
    }


@router.get("/analytics/trends")
def get_analysis_trends() -> Dict[str, Any]:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT DATE(created_at) AS activity_date, COUNT(*) AS total
            FROM analysis_results
            GROUP BY DATE(created_at)
            ORDER BY activity_date ASC;
            """
        )
        rows = cur.fetchall()

    return {
        "analysis_trends": [
            {"date": _date_value(row["activity_date"]), "count": int(row["total"])}
            for row in rows
        ]
    }


@router.get("/feedback/analytics")
def get_admin_feedback_analytics() -> Dict[str, Any]:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total,
                AVG(rating) AS average_rating,
                SUM(CASE WHEN is_helpful = 1 THEN 1 ELSE 0 END) AS helpful,
                SUM(CASE WHEN is_helpful = 0 THEN 1 ELSE 0 END) AS not_helpful
            FROM recommendation_feedback;
            """
        )
        totals = cur.fetchone()
        cur.execute(
            """
            SELECT rating, COUNT(*) AS total
            FROM recommendation_feedback
            GROUP BY rating
            ORDER BY rating ASC;
            """
        )
        ratings = cur.fetchall()
        cur.execute(
            """
            SELECT DATE(created_at) AS feedback_date, COUNT(*) AS total
            FROM recommendation_feedback
            GROUP BY DATE(created_at)
            ORDER BY feedback_date ASC;
            """
        )
        trends = cur.fetchall()

    rating_distribution = {str(rating): 0 for rating in range(1, 6)}
    for row in ratings:
        if row["rating"] is not None:
            rating = int(row["rating"])
            if 1 <= rating <= 5:
                rating_distribution[str(rating)] = int(row["total"])

    total = int(totals["total"] or 0)
    helpful_count = int(totals["helpful"] or 0)
    not_helpful_count = int(totals["not_helpful"] or 0)
    return {
        "total_feedback": total,
        "average_rating": (
            round(float(totals["average_rating"]), 2)
            if totals["average_rating"] is not None
            else None
        ),
        "helpful_count": helpful_count,
        "not_helpful_count": not_helpful_count,
        "helpful_distribution": [
            {"label": "Helpful", "count": helpful_count},
            {"label": "Not helpful", "count": not_helpful_count},
        ],
        "rating_distribution": rating_distribution,
        "feedback_trends": [
            {"date": _date_value(row["feedback_date"]), "count": int(row["total"])}
            for row in trends
        ],
    }


@router.get("/pilot-evaluation/summary")
def get_admin_pilot_summary() -> Dict[str, Any]:
    valid_ratings = _pilot_validity_clause()
    with get_db_cursor() as cur:
        cur.execute(
            f"""
            SELECT
                COUNT(*) AS responses,
                COUNT(DISTINCT user_id) AS participants,
                {", ".join(f"AVG({field}) AS {field}" for field in PILOT_RATING_FIELDS)},
                SUM(CASE WHEN overall_satisfaction IN (4, 5) THEN 1 ELSE 0 END)
                    AS high_satisfaction
            FROM pilot_evaluation_responses
            WHERE consent_given = 1 AND {valid_ratings};
            """
        )
        stats = cur.fetchone()
        cur.execute(
            f"""
            SELECT DATE(created_at) AS response_date, COUNT(*) AS total,
                   AVG(overall_satisfaction) AS average_satisfaction
            FROM pilot_evaluation_responses
            WHERE consent_given = 1 AND {valid_ratings}
            GROUP BY DATE(created_at)
            ORDER BY response_date ASC;
            """
        )
        trends = cur.fetchall()

    response_count = int(stats["responses"] or 0)
    high_satisfaction = int(stats["high_satisfaction"] or 0)
    satisfaction = (
        round(high_satisfaction / response_count * 100, 2)
        if response_count
        else None
    )
    averages = {
        field: round(float(stats[field]), 2) if stats[field] is not None else None
        for field in PILOT_RATING_FIELDS
    }

    return {
        "participant_count": int(stats["participants"] or 0),
        "total_responses": response_count,
        "rating_averages": averages,
        "overall_satisfaction": averages["overall_satisfaction"],
        "high_satisfaction_count": high_satisfaction,
        "satisfaction_percentage": satisfaction,
        "satisfaction_target": 80,
        "satisfaction_target_met": satisfaction >= 80 if satisfaction is not None else None,
        "target_progress_percentage": (
            round(min(satisfaction / 80 * 100, 100), 2)
            if satisfaction is not None
            else None
        ),
        "response_trends": [
            {
                "date": _date_value(row["response_date"]),
                "count": int(row["total"]),
                "average_satisfaction": (
                    round(float(row["average_satisfaction"]), 2)
                    if row["average_satisfaction"] is not None
                    else None
                ),
            }
            for row in trends
        ],
    }


@router.get("/reports/users")
def export_admin_users() -> StreamingResponse:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT u.id, u.name, u.email, u.created_at, COUNT(a.id) AS analysis_count
            FROM users u
            LEFT JOIN analysis_results a ON a.user_id = u.id
            GROUP BY u.id, u.name, u.email, u.created_at
            ORDER BY u.created_at DESC, u.id DESC;
            """
        )
        rows = cur.fetchall()
    return _csv_response(
        "user_statistics.csv",
        ("user_id", "name", "email", "registered_at", "analysis_count"),
        (
            (row["id"], row["name"], row["email"], _date_value(row["created_at"]), row["analysis_count"])
            for row in rows
        )
    )


@router.get("/reports/emotions")
def export_admin_emotions() -> StreamingResponse:
    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT 'emotion' AS metric, LOWER(primary_emotion) AS category,
                   COUNT(*) AS total
            FROM analysis_results
            GROUP BY LOWER(primary_emotion)
            UNION ALL
            SELECT 'sentiment' AS metric, LOWER(sentiment) AS category,
                   COUNT(*) AS total
            FROM analysis_results
            GROUP BY LOWER(sentiment);
            """
        )
        distribution = cur.fetchall()
        cur.execute(
            """
            SELECT DATE(created_at) AS activity_date, COUNT(*) AS total
            FROM analysis_results
            GROUP BY DATE(created_at)
            ORDER BY activity_date ASC;
            """
        )
        trends = cur.fetchall()
    rows = [
        (row["metric"], row["category"], "", int(row["total"]))
        for row in distribution
    ]
    rows.extend(
        ("analysis_trend", "", _date_value(row["activity_date"]), int(row["total"]))
        for row in trends
    )
    return _csv_response(
        "emotion_analytics.csv",
        ("metric", "category", "date", "count"),
        rows
    )


@router.get("/reports/feedback")
def export_admin_feedback() -> StreamingResponse:
    analytics = get_admin_feedback_analytics()
    rows = [
        ("total_feedback", "", analytics["total_feedback"]),
        ("average_rating", "", analytics["average_rating"] or 0),
        ("helpful", "", analytics["helpful_count"]),
        ("not_helpful", "", analytics["not_helpful_count"]),
    ]
    rows.extend(
        ("rating", rating, count)
        for rating, count in analytics["rating_distribution"].items()
    )
    rows.extend(
        ("feedback_trend", _date_value(row["date"]), row["count"])
        for row in analytics["feedback_trends"]
    )
    return _csv_response(
        "feedback_analytics.csv",
        ("metric", "category_or_date", "value"),
        rows
    )


@router.get("/reports/pilot-evaluation")
def export_admin_pilot_evaluation() -> StreamingResponse:
    summary = get_admin_pilot_summary()
    rows = [
        ("participant_count", summary["participant_count"]),
        ("total_responses", summary["total_responses"]),
        ("overall_satisfaction", summary["overall_satisfaction"]),
        ("high_satisfaction_count", summary["high_satisfaction_count"]),
        ("satisfaction_percentage", summary["satisfaction_percentage"]),
        ("satisfaction_target", summary["satisfaction_target"]),
    ]
    rows.extend(
        (field, average)
        for field, average in summary["rating_averages"].items()
    )
    rows.extend(
        (f"response_trend_{row['date']}", row["count"])
        for row in summary["response_trends"]
    )
    return _csv_response(
        "pilot_evaluation_aggregate.csv",
        ("metric", "value"),
        rows
    )
