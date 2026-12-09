import uuid

import pytest

import database


@pytest.fixture(autouse=True)
def clear_pilot_responses():
    connection = database.db_manager.get_raw_connection()
    try:
        connection.execute("DELETE FROM pilot_evaluation_responses")
        connection.commit()
    finally:
        connection.close()


def register_user(client, label="participant"):
    email = f"{label}-{uuid.uuid4().hex}@example.com"
    response = client.post(
        "/register",
        json={
            "name": "Pilot User",
            "email": email,
            "password": "PilotPassword123!",
            "confirm_password": "PilotPassword123!",
        },
    )
    assert response.status_code == 201
    return email, {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


def evaluation_payload(rating=4, overall=4):
    return {
        "emotion_analysis_relevance": rating,
        "recommendation_relevance": rating,
        "recommendation_understandability": rating,
        "recommendation_practicality": rating,
        "recommendation_would_use_again": rating,
        "ease_of_use": rating,
        "interface_experience": rating,
        "overall_satisfaction": overall,
        "written_feedback": "The recommendations were clear.",
        "suggestions": "Keep the history easy to use.",
        "consent_given": True,
    }


def test_pilot_endpoints_require_authentication(client):
    assert client.get("/pilot-evaluation/status").status_code == 401
    assert client.post(
        "/pilot-evaluation",
        json=evaluation_payload(),
    ).status_code == 401
    assert client.get("/pilot-evaluation/summary").status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"overall_satisfaction": 0},
        {"recommendation_relevance": 6},
        {"consent_given": False},
        {"interface_experience": None},
    ],
)
def test_pilot_submission_rejects_invalid_ratings_and_consent(client, changes):
    _, headers = register_user(client)
    payload = evaluation_payload()
    payload.update(changes)

    response = client.post(
        "/pilot-evaluation",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_submission_is_unique_and_status_is_user_scoped(client):
    _, first_headers = register_user(client, "first")
    _, second_headers = register_user(client, "second")

    assert client.get(
        "/pilot-evaluation/status",
        headers=first_headers,
    ).json() == {"submitted": False}

    submitted = client.post(
        "/pilot-evaluation",
        json=evaluation_payload(),
        headers=first_headers,
    )
    assert submitted.status_code == 201
    assert submitted.json()["submitted"] is True

    assert client.get(
        "/pilot-evaluation/status",
        headers=first_headers,
    ).json() == {"submitted": True}
    assert client.get(
        "/pilot-evaluation/status",
        headers=second_headers,
    ).json() == {"submitted": False}

    duplicate = client.post(
        "/pilot-evaluation",
        json=evaluation_payload(),
        headers=first_headers,
    )
    assert duplicate.status_code == 409


def test_summary_is_allowlisted_aggregate_and_handles_empty_database(
    client,
    monkeypatch,
):
    email, headers = register_user(client, "evaluator")
    monkeypatch.setenv("PILOT_EVALUATION_ADMIN_EMAILS", email)

    response = client.get("/pilot-evaluation/summary", headers=headers)

    assert response.status_code == 200
    assert response.json()["participant_count"] == 0
    assert response.json()["valid_response_count"] == 0
    assert response.json()["satisfaction_percentage"] is None
    assert response.json()["satisfaction_target_met"] is None
    assert all(value is None for value in response.json()["rating_averages"].values())


def test_summary_requires_allowlisted_evaluator(client, monkeypatch):
    _, headers = register_user(client, "not-evaluator")
    monkeypatch.setenv(
        "PILOT_EVALUATION_ADMIN_EMAILS",
        "authorized-evaluator@example.com",
    )

    response = client.get("/pilot-evaluation/summary", headers=headers)

    assert response.status_code == 403


def test_summary_calculates_real_isolated_response_aggregates(client, monkeypatch):
    admin_email, admin_headers = register_user(client, "authorized")
    monkeypatch.setenv("PILOT_EVALUATION_ADMIN_EMAILS", admin_email)
    _, first_headers = register_user(client, "rated-four")
    _, second_headers = register_user(client, "rated-two")

    first = evaluation_payload(rating=4, overall=5)
    first["written_feedback"] = "The recommendations were clear."
    first["suggestions"] = "Keep the history easy to use."
    second = evaluation_payload(rating=2, overall=3)
    second["written_feedback"] = "The analysis needs more detail."
    second["suggestions"] = "Improve navigation."
    assert client.post(
        "/pilot-evaluation",
        json=first,
        headers=first_headers,
    ).status_code == 201
    assert client.post(
        "/pilot-evaluation",
        json=second,
        headers=second_headers,
    ).status_code == 201

    response = client.get(
        "/pilot-evaluation/summary",
        headers=admin_headers,
    )

    assert response.status_code == 200
    summary = response.json()
    assert summary["participant_count"] == 2
    assert summary["valid_response_count"] == 2
    assert summary["rating_averages"]["emotion_analysis_relevance"] == 3
    assert summary["rating_averages"]["recommendation_usefulness"] == 3
    assert summary["rating_averages"]["overall_satisfaction"] == 4
    assert summary["high_satisfaction_count"] == 1
    assert summary["satisfaction_percentage"] == 50
    assert summary["satisfaction_target_met"] is False
    assert "written_feedback" not in summary
    assert "suggestions" not in summary
    assert "The recommendations were clear." not in response.text
    assert admin_email not in response.text
