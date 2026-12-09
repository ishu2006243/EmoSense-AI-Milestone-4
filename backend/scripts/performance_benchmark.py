import json
import os
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import database
import transformer_emotion
from main import app


CONTEXTS = [
    "At work, I have been",
    "During my studies, I felt",
    "After spending time with friends, I was",
    "This morning, I was",
    "At home this evening, I felt",
]
EMOTIONS = [
    "calm and hopeful about what comes next",
    "excited and grateful for good news",
    "anxious and uneasy about an uncertain deadline",
    "sad and lonely after missing an important person",
    "angry and frustrated about an unfair decision",
    "afraid that I will make a costly mistake",
    "surprised and curious about a sudden change",
    "peaceful and proud after completing a difficult task",
    "disappointed that a plan did not work out",
    "confused because I received conflicting advice",
]
COPING = [
    "I took slow breaths and wrote down my thoughts.",
    "I spoke honestly with someone I trust.",
    "I went outside for a short walk.",
    "I made a small plan and focused on the next step.",
    "I took a break and allowed myself to rest.",
]
ACTIONS = [
    "I plan to continue gently.",
    "I will ask for support if the feeling persists.",
]


def synthetic_entries(count=500):
    entries = []
    for index in range(count):
        text = (
            f"SYNTHETIC-BENCHMARK-{index + 1:04d}: "
            f"{CONTEXTS[index % len(CONTEXTS)]} "
            f"{EMOTIONS[index % len(EMOTIONS)]} "
            f"{COPING[(index // 10) % len(COPING)]} "
            f"{ACTIONS[index % len(ACTIONS)]}"
        )
        entries.append(text)
    return entries


def rss_mb(process):
    try:
        return process.memory_info().rss / (1024 * 1024)
    except Exception:
        return None


def percentile(values, fraction):
    ordered = sorted(values)
    position = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * fraction))))
    return ordered[position]


def configure_temp_database(path):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    database._init_sqlite_schema(conn)
    conn.close()

    def get_test_connection():
        test_conn = sqlite3.connect(path, check_same_thread=False)
        test_conn.row_factory = sqlite3.Row
        test_conn.execute("PRAGMA foreign_keys = ON;")
        return test_conn

    database.db_manager.db_type = "sqlite"
    database.ACTIVE_DB_TYPE = "sqlite"
    database.db_manager.get_raw_connection = get_test_connection


def run_benchmark():
    try:
        import psutil
        process = psutil.Process()
    except ImportError:
        process = None

    fd, db_path = tempfile.mkstemp(prefix="emosense-benchmark-", suffix=".db")
    os.close(fd)
    os.unlink(db_path)
    configure_temp_database(db_path)

    entries = synthetic_entries(500)
    timings = []
    failures = []
    successful = 0
    rss_samples = []

    try:
        with TestClient(app) as client:
            email = f"synthetic-benchmark-{os.getpid()}@example.com"
            registration = client.post(
                "/register",
                json={
                    "name": "Synthetic Benchmark User",
                    "email": email,
                    "password": "BenchmarkPassword123!",
                    "confirm_password": "BenchmarkPassword123!",
                },
            )
            if registration.status_code != 201:
                raise RuntimeError(
                    f"Synthetic benchmark registration failed: HTTP {registration.status_code}"
                )

            token = registration.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            start_memory = rss_mb(process) if process else None
            model_load_start = time.perf_counter()
            classifier = transformer_emotion._load_classifier()
            model_load_elapsed = time.perf_counter() - model_load_start
            if classifier is None:
                raise RuntimeError("The local emotion checkpoint could not be loaded.")

            total_start = time.perf_counter()
            for index, text in enumerate(entries, start=1):
                entry_start = time.perf_counter()
                response = client.post(
                    "/analyze",
                    json={"text": text, "consent": True},
                    headers=headers,
                )
                elapsed = time.perf_counter() - entry_start
                timings.append(elapsed)
                if process:
                    rss_samples.append(rss_mb(process))

                if response.status_code == 201:
                    payload = response.json()
                    metadata = payload.get("analysis_metadata", {})
                    if payload.get("primary_emotion") and "transformer" in metadata:
                        successful += 1
                    else:
                        failures.append({
                            "index": index,
                            "reason": "missing_primary_emotion_or_metadata",
                        })
                else:
                    failures.append({
                        "index": index,
                        "reason": f"HTTP {response.status_code}",
                    })

            total_elapsed = time.perf_counter() - total_start

            history = client.get("/analysis-history", headers=headers)
            health = client.get("/health")
            me = client.get("/me", headers=headers)

        conn = sqlite3.connect(db_path)
        row_count = conn.execute(
            "SELECT COUNT(*) FROM analysis_results"
        ).fetchone()[0]
        synthetic_count = conn.execute(
            "SELECT COUNT(*) FROM analysis_results "
            "WHERE original_text LIKE 'SYNTHETIC-BENCHMARK-%'"
        ).fetchone()[0]
        conn.close()
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)

    valid_rss = [value for value in rss_samples if value is not None]
    result = {
        "dataset_size": len(entries),
        "dataset_description": "500 synthetic benchmark entries with varied lengths and emotion categories",
        "success_count": successful,
        "failure_count": len(failures),
        "failures": failures,
        "total_elapsed_seconds": total_elapsed,
        "average_seconds": statistics.fmean(timings),
        "minimum_seconds": min(timings),
        "maximum_seconds": max(timings),
        "median_seconds": statistics.median(timings),
        "p95_seconds": percentile(timings, 0.95),
        "throughput_entries_per_second": len(entries) / total_elapsed,
        "model_load_or_warmup_seconds": model_load_elapsed,
        "cold_end_to_end_seconds": model_load_elapsed + total_elapsed,
        "cold_end_to_end_target_achieved": (model_load_elapsed + total_elapsed) < 120,
        "start_rss_mb": start_memory,
        "peak_rss_mb": max(valid_rss) if valid_rss else None,
        "target_achieved": total_elapsed < 120,
        "history_status": history.status_code,
        "history_count": len(history.json()) if history.status_code == 200 else None,
        "health_status": health.status_code,
        "me_status": me.status_code,
        "isolated_sqlite_row_count": row_count,
        "isolated_synthetic_row_count": synthetic_count,
        "database_removed": not os.path.exists(db_path),
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    run_benchmark()
