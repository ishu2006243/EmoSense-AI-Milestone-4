import sqlite3
import uuid

import database


def register_account(client, name, email):
    response = client.post(
        "/register",
        json={
            "name": name,
            "email": email,
            "password": "AdminTestPassword123!",
            "confirm_password": "AdminTestPassword123!",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def unique_email(label):
    return f"{label}-{uuid.uuid4().hex}@example.com"


def test_admin_endpoints_require_configured_database_user(client, monkeypatch):
    admin_email = unique_email("configured-admin")
    admin_headers = register_account(client, "Configured Admin", admin_email)
    normal_headers = register_account(
        client,
        "Ordinary User",
        unique_email("ordinary"),
    )
    monkeypatch.setenv("ADMIN_EMAILS", admin_email.upper())

    assert client.get("/admin/overview").status_code == 401
    assert client.get("/admin/overview", headers=normal_headers).status_code == 403
    assert client.get("/admin/overview", headers=admin_headers).status_code == 200
    assert client.get("/admin/users", headers=normal_headers).status_code == 403


def test_admin_user_search_pagination_and_sort_are_validated(client, monkeypatch):
    admin_email = unique_email("admin-users")
    admin_headers = register_account(client, "Directory Admin", admin_email)
    register_account(client, "Searchable Alpha", unique_email("alpha"))
    register_account(client, "Searchable Beta", unique_email("beta"))
    monkeypatch.setenv("ADMIN_EMAILS", admin_email)

    first_page = client.get(
        "/admin/users?page=1&page_size=1&search=Searchable&sort=asc",
        headers=admin_headers,
    )
    assert first_page.status_code == 200
    first_data = first_page.json()
    assert first_data["total"] == 2
    assert first_data["page"] == 1
    assert first_data["total_pages"] == 2
    assert first_data["items"][0]["name"] == "Searchable Alpha"
    assert "password_hash" not in first_data["items"][0]

    second_page = client.get(
        "/admin/users?page=2&page_size=1&search=Searchable&sort=asc",
        headers=admin_headers,
    )
    assert second_page.json()["items"][0]["name"] == "Searchable Beta"
    assert client.get(
        "/admin/users?page=0",
        headers=admin_headers,
    ).status_code == 422
    assert client.get(
        "/admin/users?sort=malicious",
        headers=admin_headers,
    ).status_code == 422


def test_admin_analytics_pilot_percentage_and_safe_csv_reports(client, monkeypatch):
    admin_email = unique_email("analytics-admin")
    admin_headers = register_account(client, "Analytics Admin", admin_email)
    participant_email = unique_email("pilot-participant")
    participant_headers = register_account(client, "Pilot Participant", participant_email)
    monkeypatch.setenv("ADMIN_EMAILS", admin_email)

    connection = database.db_manager.get_raw_connection()
    try:
        connection.execute("DELETE FROM recommendation_feedback")
        user = connection.execute(
            "SELECT id FROM users WHERE email = ?",
            (participant_email,),
        ).fetchone()
        user_id = user["id"]
        private_text = "private-original-analysis-content"
        cursor = connection.execute(
            """
            INSERT INTO analysis_results
            (
                user_id, original_text, processed_text, sentiment,
                positive_score, negative_score, neutral_score, compound_score,
                primary_emotion, emotion_scores, recommendations,
                analysis_metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                user_id,
                private_text,
                "processed private content",
                "positive",
                0.8,
                0.1,
                0.1,
                0.7,
                "joy",
                "{}",
                "[]",
                "{}",
            ),
        )
        analysis_id = cursor.lastrowid
        connection.execute(
            """
            INSERT INTO recommendation_feedback
            (user_id, analysis_id, recommendation_id, is_helpful, rating, comment)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                user_id,
                analysis_id,
                "recommendation-1",
                1,
                5,
                "private feedback comment",
            ),
        )
        connection.execute("DELETE FROM pilot_evaluation_responses")
        connection.commit()
    finally:
        connection.close()

    first_evaluation = {
        "emotion_analysis_relevance": 4,
        "recommendation_relevance": 4,
        "recommendation_understandability": 4,
        "recommendation_practicality": 4,
        "recommendation_would_use_again": 4,
        "ease_of_use": 4,
        "interface_experience": 4,
        "overall_satisfaction": 5,
        "written_feedback": "private pilot written response",
        "suggestions": "private pilot suggestion",
        "consent_given": True,
    }
    second_evaluation = dict(first_evaluation, overall_satisfaction=3)
    assert client.post(
        "/pilot-evaluation",
        json=first_evaluation,
        headers=participant_headers,
    ).status_code == 201

    second_headers = register_account(client, "Second Participant", unique_email("pilot-second"))
    assert client.post(
        "/pilot-evaluation",
        json=second_evaluation,
        headers=second_headers,
    ).status_code == 201

    overview = client.get("/admin/overview", headers=admin_headers).json()
    assert overview["total_analyses"] >= 1
    assert overview["total_feedback"] >= 1
    assert overview["total_pilot_submissions"] == 2
    assert overview["average_feedback_rating"] == 5
    assert overview["pilot_satisfaction_percentage"] == 50
    assert overview["pilot_satisfaction_target_met"] is False

    emotions = client.get("/admin/analytics/emotions", headers=admin_headers).json()
    assert emotions["most_frequent_emotion"] in {"joy", "happiness", "sadness", "anger", "fear", "surprise", "neutral"}
    assert sum(item["count"] for item in emotions["emotion_distribution"]) >= 1

    pilot = client.get(
        "/admin/pilot-evaluation/summary",
        headers=admin_headers,
    ).json()
    assert pilot["participant_count"] == 2
    assert pilot["rating_averages"]["overall_satisfaction"] == 4
    assert pilot["target_progress_percentage"] == 62.5
    assert "private pilot written response" not in str(pilot)

    report = client.get("/admin/reports/emotions", headers=admin_headers)
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/csv")
    assert private_text not in report.text

    feedback_report = client.get("/admin/reports/feedback", headers=admin_headers)
    assert feedback_report.status_code == 200
    assert "private feedback comment" not in feedback_report.text

    user_report = client.get("/admin/reports/users", headers=admin_headers)
    assert user_report.status_code == 200
    assert user_report.headers["content-type"].startswith("text/csv")
    assert "password_hash" not in user_report.text

    pilot_report = client.get(
        "/admin/reports/pilot-evaluation",
        headers=admin_headers,
    )
    assert pilot_report.status_code == 200
    assert "private pilot suggestion" not in pilot_report.text


def test_admin_analytics_return_explicit_empty_values(client, monkeypatch, tmp_path):
    database_path = str(tmp_path / "empty_admin.db")
    connection = sqlite3.connect(database_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    database._init_sqlite_schema(connection)
    connection.close()

    def get_empty_connection():
        empty_connection = sqlite3.connect(database_path, check_same_thread=False)
        empty_connection.row_factory = sqlite3.Row
        empty_connection.execute("PRAGMA foreign_keys = ON;")
        return empty_connection

    monkeypatch.setattr(
        database.db_manager,
        "get_raw_connection",
        get_empty_connection,
    )
    admin_email = unique_email("empty-admin")
    admin_headers = register_account(client, "Empty Dataset Admin", admin_email)
    monkeypatch.setenv("ADMIN_EMAILS", admin_email)

    overview = client.get("/admin/overview", headers=admin_headers).json()
    assert overview["total_analyses"] == 0
    assert overview["total_feedback"] == 0
    assert overview["total_pilot_submissions"] == 0
    assert overview["average_feedback_rating"] is None
    assert overview["pilot_satisfaction_percentage"] is None
    assert overview["pilot_satisfaction_target_met"] is None

    emotions = client.get("/admin/analytics/emotions", headers=admin_headers).json()
    sentiments = client.get("/admin/analytics/sentiment", headers=admin_headers).json()
    trends = client.get("/admin/analytics/trends", headers=admin_headers).json()
    feedback = client.get("/admin/feedback/analytics", headers=admin_headers).json()
    pilot = client.get(
        "/admin/pilot-evaluation/summary",
        headers=admin_headers,
    ).json()

    assert emotions["emotion_distribution"] == []
    assert emotions["most_frequent_emotion"] is None
    assert sentiments["sentiment_distribution"] == []
    assert trends["analysis_trends"] == []
    assert feedback["total_feedback"] == 0
    assert feedback["average_rating"] is None
    assert feedback["rating_distribution"] == {
        "1": 0,
        "2": 0,
        "3": 0,
        "4": 0,
        "5": 0,
    }
    assert pilot["participant_count"] == 0
    assert pilot["satisfaction_percentage"] is None
    assert pilot["satisfaction_target_met"] is None
    assert pilot["target_progress_percentage"] is None
