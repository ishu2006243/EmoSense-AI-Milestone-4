
import os
import json
import logging
import sqlite3
from contextlib import contextmanager
from typing import Generator, Any, Tuple, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger("emosense.database")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "emosense_db")

ACTIVE_DB_TYPE = "mysql"
_mysql_module = None

try:
    import mysql.connector
    from mysql.connector.errors import IntegrityError as MySQLIntegrityError
    _mysql_module = mysql.connector
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError, MySQLIntegrityError)
except ImportError:
    MySQLIntegrityError = None
    DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
    logger.warning(
        "mysql-connector-python is not installed. "
        "SQLite fallback will be used."
    )


def _get_sqlite_connection():
    """Create a local SQLite database connection."""
    db_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "database"
    )
    os.makedirs(db_dir, exist_ok=True)

    sqlite_path = os.path.join(db_dir, "emosense_local.db")

    conn = sqlite3.connect(
        sqlite_path,
        check_same_thread=False
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    return conn


def _init_sqlite_schema(conn: sqlite3.Connection):
    """Initialize SQLite tables."""

    with conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            original_text TEXT NOT NULL,
            processed_text TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            positive_score REAL NOT NULL DEFAULT 0.0,
            negative_score REAL NOT NULL DEFAULT 0.0,
            neutral_score REAL NOT NULL DEFAULT 0.0,
            compound_score REAL NOT NULL DEFAULT 0.0,
            primary_emotion TEXT NOT NULL,
            emotion_scores TEXT NOT NULL,
            recommendations TEXT NOT NULL,
            analysis_metadata TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE
        );
        """)

        # Add metadata column if it does not exist
        analysis_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(analysis_results);"
            ).fetchall()
        }

        if "analysis_metadata" not in analysis_columns:
            conn.execute("""
            ALTER TABLE analysis_results
            ADD COLUMN analysis_metadata TEXT;
            """)

        # Recommendation feedback table
        conn.execute("""
        CREATE TABLE IF NOT EXISTS recommendation_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            analysis_id INTEGER NOT NULL,
            recommendation_id TEXT NOT NULL,
            is_helpful INTEGER NOT NULL
                CHECK (is_helpful IN (0, 1)),
            rating INTEGER NOT NULL
                CHECK (rating BETWEEN 1 AND 5),
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (analysis_id)
                REFERENCES analysis_results(id) ON DELETE CASCADE
        );
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS pilot_evaluation_responses (
            response_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            emotion_analysis_relevance INTEGER NOT NULL
                CHECK (emotion_analysis_relevance BETWEEN 1 AND 5),
            recommendation_relevance INTEGER NOT NULL
                CHECK (recommendation_relevance BETWEEN 1 AND 5),
            recommendation_understandability INTEGER NOT NULL
                CHECK (recommendation_understandability BETWEEN 1 AND 5),
            recommendation_practicality INTEGER NOT NULL
                CHECK (recommendation_practicality BETWEEN 1 AND 5),
            recommendation_would_use_again INTEGER NOT NULL
                CHECK (recommendation_would_use_again BETWEEN 1 AND 5),
            ease_of_use INTEGER NOT NULL
                CHECK (ease_of_use BETWEEN 1 AND 5),
            interface_experience INTEGER NOT NULL
                CHECK (interface_experience BETWEEN 1 AND 5),
            overall_satisfaction INTEGER NOT NULL
                CHECK (overall_satisfaction BETWEEN 1 AND 5),
            written_feedback TEXT,
            suggestions TEXT,
            consent_given INTEGER NOT NULL
                CHECK (consent_given IN (0, 1)),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE
        );
        """)

        # Indexes
        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_users_email
        ON users(email);
        """)

        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_analysis_user_id
        ON analysis_results(user_id);
        """)

        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_analysis_created_at
        ON analysis_results(created_at);
        """)

        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_feedback_user_id
        ON recommendation_feedback(user_id);
        """)

        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_feedback_analysis_id
        ON recommendation_feedback(analysis_id);
        """)

        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_pilot_evaluation_created_at
        ON pilot_evaluation_responses(created_at);
        """)


class DatabaseManager:
    """Manages MySQL and SQLite database connections."""

    def __init__(self):
        self.db_type = "mysql"
        self._test_and_setup()

    def _test_and_setup(self):
        global ACTIVE_DB_TYPE

        # SQLite fallback if MySQL connector is unavailable
        if not _mysql_module:
            logger.info("Using SQLite database engine.")
            self.db_type = "sqlite"
            ACTIVE_DB_TYPE = "sqlite"

            conn = _get_sqlite_connection()
            _init_sqlite_schema(conn)
            conn.close()
            return

        # SQLite fallback if credentials are missing
        if not DB_USER:
            logger.warning(
                "DB_USER is not configured. "
                "Using local SQLite fallback."
            )
            self.db_type = "sqlite"
            ACTIVE_DB_TYPE = "sqlite"

            conn = _get_sqlite_connection()
            _init_sqlite_schema(conn)
            conn.close()
            return

        try:
            # Connect to MySQL server
            conn = _mysql_module.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                connect_timeout=3
            )

            cursor = conn.cursor()

            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
                "CHARACTER SET utf8mb4 "
                "COLLATE utf8mb4_unicode_ci;"
            )

            cursor.close()
            conn.close()

            # Connect to the selected database
            conn = _mysql_module.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                database=DB_NAME,
                connect_timeout=3
            )

            self._ensure_mysql_schema(conn)

            conn.close()

            self.db_type = "mysql"
            ACTIVE_DB_TYPE = "mysql"

            logger.info(
                f"Successfully connected to MySQL database "
                f"'{DB_NAME}' at {DB_HOST}:{DB_PORT}."
            )

        except Exception as e:
            logger.warning(
                f"MySQL connection failed ({type(e).__name__}: {e}). "
                "Switching to SQLite fallback."
            )

            self.db_type = "sqlite"
            ACTIVE_DB_TYPE = "sqlite"

            conn = _get_sqlite_connection()
            _init_sqlite_schema(conn)
            conn.close()

    def _ensure_mysql_schema(self, conn):
        """Create and update MySQL database tables."""

        cursor = conn.cursor()

        # Users table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_users_email (email)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        COLLATE=utf8mb4_unicode_ci;
        """)

        # Analysis results table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_results (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            original_text TEXT NOT NULL,
            processed_text TEXT NOT NULL,
            sentiment VARCHAR(50) NOT NULL,
            positive_score FLOAT NOT NULL DEFAULT 0.0,
            negative_score FLOAT NOT NULL DEFAULT 0.0,
            neutral_score FLOAT NOT NULL DEFAULT 0.0,
            compound_score FLOAT NOT NULL DEFAULT 0.0,
            primary_emotion VARCHAR(50) NOT NULL,
            emotion_scores JSON NOT NULL,
            recommendations JSON NOT NULL,
            analysis_metadata JSON NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_analysis_user
                FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE,
            INDEX idx_analysis_user_id (user_id),
            INDEX idx_analysis_created_at (created_at),
            INDEX idx_analysis_sentiment (sentiment),
            INDEX idx_analysis_primary_emotion (primary_emotion)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        COLLATE=utf8mb4_unicode_ci;
        """)

        # Ensure metadata column exists in older databases
        cursor.execute(
            "SHOW COLUMNS FROM analysis_results "
            "LIKE 'analysis_metadata';"
        )

        if not cursor.fetchone():
            cursor.execute("""
            ALTER TABLE analysis_results
            ADD COLUMN analysis_metadata JSON NULL;
            """)

        # Recommendation feedback table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS recommendation_feedback (
            feedback_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            analysis_id INT NOT NULL,
            recommendation_id VARCHAR(100) NOT NULL,
            is_helpful BOOLEAN NOT NULL,
            rating TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_feedback_user
                FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE,
            CONSTRAINT fk_feedback_analysis
                FOREIGN KEY (analysis_id)
                REFERENCES analysis_results(id) ON DELETE CASCADE,
            INDEX idx_feedback_user_id (user_id),
            INDEX idx_feedback_analysis_id (analysis_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        COLLATE=utf8mb4_unicode_ci;
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS pilot_evaluation_responses (
            response_id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL UNIQUE,
            emotion_analysis_relevance TINYINT NOT NULL
                CHECK (emotion_analysis_relevance BETWEEN 1 AND 5),
            recommendation_relevance TINYINT NOT NULL
                CHECK (recommendation_relevance BETWEEN 1 AND 5),
            recommendation_understandability TINYINT NOT NULL
                CHECK (recommendation_understandability BETWEEN 1 AND 5),
            recommendation_practicality TINYINT NOT NULL
                CHECK (recommendation_practicality BETWEEN 1 AND 5),
            recommendation_would_use_again TINYINT NOT NULL
                CHECK (recommendation_would_use_again BETWEEN 1 AND 5),
            ease_of_use TINYINT NOT NULL
                CHECK (ease_of_use BETWEEN 1 AND 5),
            interface_experience TINYINT NOT NULL
                CHECK (interface_experience BETWEEN 1 AND 5),
            overall_satisfaction TINYINT NOT NULL
                CHECK (overall_satisfaction BETWEEN 1 AND 5),
            written_feedback TEXT NULL,
            suggestions TEXT NULL,
            consent_given BOOLEAN NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_pilot_evaluation_user
                FOREIGN KEY (user_id)
                REFERENCES users(id) ON DELETE CASCADE,
            INDEX idx_pilot_evaluation_created_at (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        COLLATE=utf8mb4_unicode_ci;
        """)

        conn.commit()
        cursor.close()

    def get_raw_connection(self):
        """Get a connection to the active database."""

        if self.db_type == "mysql" and _mysql_module:
            try:
                return _mysql_module.connect(
                    host=DB_HOST,
                    port=DB_PORT,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    database=DB_NAME,
                    autocommit=False
                )

            except Exception as e:
                logger.error(
                    f"MySQL connection failed: {e}. "
                    "Switching to SQLite."
                )
                self.db_type = "sqlite"

        return _get_sqlite_connection()


db_manager = DatabaseManager()


class UnifiedCursor:
    """Provides a consistent cursor for MySQL and SQLite."""

    def __init__(self, raw_conn, is_sqlite=False):
        self.conn = raw_conn
        self.is_sqlite = is_sqlite

        if self.is_sqlite:
            self.cursor = self.conn.cursor()
        else:
            self.cursor = self.conn.cursor(dictionary=True)

    def execute(
        self,
        query: str,
        params: Optional[Tuple[Any, ...]] = None
    ):
        clean_query = query

        if self.is_sqlite:
            clean_query = clean_query.replace("%s", "?")

        if params is None:
            return self.cursor.execute(clean_query)

        formatted_params = []

        for p in params:
            if isinstance(p, (dict, list)):
                formatted_params.append(json.dumps(p))
            else:
                formatted_params.append(p)

        return self.cursor.execute(
            clean_query,
            tuple(formatted_params)
        )

    def fetchone(self) -> Optional[dict]:
        row = self.cursor.fetchone()

        if row is None:
            return None

        if self.is_sqlite:
            return dict(row)

        return row

    def fetchall(self) -> list[dict]:
        rows = self.cursor.fetchall()

        if self.is_sqlite:
            return [dict(row) for row in rows]

        return rows

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def close(self):
        self.cursor.close()


@contextmanager
def get_db_cursor() -> Generator[UnifiedCursor, None, None]:
    """Database cursor with automatic commit and rollback."""

    conn = db_manager.get_raw_connection()
    is_sqlite = db_manager.db_type == "sqlite"

    cursor = UnifiedCursor(
        conn,
        is_sqlite=is_sqlite
    )

    try:
        yield cursor
        conn.commit()

    except Exception as e:
        conn.rollback()
        logger.error(
            f"Database transaction error: {e}",
            exc_info=True
        )
        raise

    finally:
        cursor.close()
        conn.close()


def check_db_health() -> Tuple[bool, str]:
    """Check database connection health."""

    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT 1 AS ok;")
            row = cur.fetchone()

            if row:
                return (
                    True,
                    f"Active database engine: "
                    f"{db_manager.db_type.upper()}"
                )

        return False, "Query executed but returned no result."

    except Exception as ex:
        return False, str(ex)
