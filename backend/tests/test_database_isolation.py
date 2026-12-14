"""Unit and Integration Tests for Database Test Isolation and Default-Safe Infrastructure.

Verifies:
1. Valid test database URL for exact database 'aether_test_db' is accepted.
2. Development database 'aether_db' is rejected with DatabaseSafetyError.
3. Host PostgreSQL port 5432 is rejected with DatabaseSafetyError.
4. Non-5433 ports are rejected.
5. Absent/empty test database configuration fails safely (fail-closed).
6. Malformed or invalid test database URLs are rejected.
7. Unexpected database names (anything other than exact 'aether_test_db') are rejected.
8. Disallowed hosts (non-localhost) are rejected.
9. get_test_database_url environment variable resolution and fail-closed validation.
10. Live connection identity check verifies current_database() and port over the wire.
11. Central pytest guard blocks legacy get_db() calls without overrides from connecting to aether_db.
12. Central pytest guard blocks accidental independent sessions (SessionLocal) from connecting to aether_db.
13. FastAPI TestClient requests are safely routed to aether_test_db via dependency override.
14. Dependency overrides are restored and cleanly reset after test execution.
15. Transactional rollback strictly guarantees zero persistent records after test execution.
16. Normal non-pytest application configuration remains unchanged.
17. Cross-test isolation ensures records created in one test are never visible in subsequent tests.
"""

import pytest
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.engine import Engine

from backend.main import app
from backend.config import get_settings
from backend.database import get_db, SessionLocal, engine as dev_engine
from backend.database_safety import (
    DatabaseSafetyError,
    validate_test_database_url,
    get_test_database_url,
    assert_test_database_isolation,
    verify_live_database_connection,
)
from backend.models import Task, ExperimentalCondition


# ==============================================================================
# 1. URL Validation and Fail-Closed Safety Unit Tests
# ==============================================================================

def test_valid_test_database_url_accepted():
    """Verify that a properly formed URL targeting exact aether_test_db on port 5433 is accepted."""
    valid_url = "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/aether_test_db"
    result = validate_test_database_url(valid_url)
    assert result == valid_url

    valid_localhost = "postgresql+psycopg://aether_user:secret@localhost:5433/aether_test_db"
    assert validate_test_database_url(valid_localhost) == valid_localhost


def test_development_database_rejected():
    """Verify that any database URL targeting 'aether_db' is rejected with DatabaseSafetyError."""
    dev_url = "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/aether_db"
    with pytest.raises(DatabaseSafetyError) as exc_info:
        validate_test_database_url(dev_url)

    assert "CRITICAL SAFETY VIOLATION" in str(exc_info.value)
    assert "aether_db" in str(exc_info.value)


def test_host_port_5432_rejected():
    """Verify that port 5432 (host PostgreSQL instance) is rejected with DatabaseSafetyError."""
    host_port_url = "postgresql+psycopg://postgres:secret@127.0.0.1:5432/aether_test_db"
    with pytest.raises(DatabaseSafetyError) as exc_info:
        validate_test_database_url(host_port_url)

    assert "Port 5432 is the host PostgreSQL instance" in str(exc_info.value)
    assert "CRITICAL SAFETY VIOLATION" in str(exc_info.value)


def test_other_invalid_port_rejected():
    """Verify that ports other than 5433 are rejected."""
    wrong_port_url = "postgresql+psycopg://aether_user:secret@127.0.0.1:5434/aether_test_db"
    with pytest.raises(DatabaseSafetyError) as exc_info:
        validate_test_database_url(wrong_port_url)

    assert "dedicated port 5433" in str(exc_info.value)


def test_absent_test_database_configuration_fails_closed():
    """Verify that None, empty, or whitespace strings fail closed with DatabaseSafetyError."""
    for empty_val in [None, "", "   ", "\t\n"]:
        with pytest.raises(DatabaseSafetyError) as exc_info:
            validate_test_database_url(empty_val)
        assert "TEST_DATABASE_URL is missing, empty, or not configured" in str(exc_info.value)


def test_malformed_database_url_rejected():
    """Verify that completely unparseable or nonsensical strings are rejected safely."""
    for malformed in ["not_a_url", "http://not-postgres", ":::bad-url:::"]:
        with pytest.raises(DatabaseSafetyError):
            validate_test_database_url(malformed)


def test_unexpected_database_name_rejected():
    """Verify that any database name other than exact 'aether_test_db' is rejected."""
    unsafe_names = [
        "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/production",
        "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/benchmarking_results",
        "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/research_cache",
        "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/unit_test_db",
        "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/my_arbitrary_test_db",
    ]
    for url in unsafe_names:
        with pytest.raises(DatabaseSafetyError) as exc_info:
            validate_test_database_url(url)
        assert "Expected exact database name 'aether_test_db'" in str(exc_info.value)


def test_external_host_rejected():
    """Verify that non-localhost hosts are rejected to enforce local isolation."""
    external_url = "postgresql+psycopg://aether_user:secret@192.168.1.100:5433/aether_test_db"
    with pytest.raises(DatabaseSafetyError) as exc_info:
        validate_test_database_url(external_url)
    assert "Tests must run on localhost/127.0.0.1" in str(exc_info.value)


def test_get_test_database_url_env_resolution(monkeypatch):
    """Verify get_test_database_url resolves TEST_DATABASE_URL and validates it."""
    # When explicitly configured safely
    safe_url = "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/aether_test_db"
    monkeypatch.setenv("TEST_DATABASE_URL", safe_url)
    assert get_test_database_url() == safe_url

    # When pointing to unsafe database
    unsafe_url = "postgresql+psycopg://aether_user:secret@127.0.0.1:5433/aether_db"
    monkeypatch.setenv("TEST_DATABASE_URL", unsafe_url)
    with pytest.raises(DatabaseSafetyError):
        get_test_database_url()

    # When unset in both env and settings
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    mock_settings = type("MockSettings", (), {"TEST_DATABASE_URL": ""})()
    monkeypatch.setattr("backend.database_safety.get_settings", lambda: mock_settings)
    with pytest.raises(DatabaseSafetyError):
        get_test_database_url()


# ==============================================================================
# 2. Central Default-Safe Execution Guard Tests
# ==============================================================================

def test_legacy_get_db_blocked_under_pytest():
    """Verify that calling get_db() directly under pytest without override cannot connect to aether_db."""
    gen = get_db()
    db = next(gen)
    try:
        with pytest.raises(DatabaseSafetyError) as exc_info:
            db.execute(text("SELECT 1;"))
        assert "Direct connections to 'aether_db' during test execution are strictly blocked" in str(exc_info.value)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def test_accidental_independent_session_blocked():
    """Verify an accidental SessionLocal() or dev engine.connect() is blocked under pytest."""
    session = SessionLocal()
    try:
        with pytest.raises(DatabaseSafetyError) as exc_info:
            session.execute(text("SELECT 1;"))
        assert "Direct connections to 'aether_db' during test execution are strictly blocked" in str(exc_info.value)
    finally:
        session.close()


def test_fastapi_test_client_routed_to_test_db(test_client: TestClient, test_db_session: Session):
    """Verify that a FastAPI TestClient request resolves get_db to aether_test_db via dependency override."""
    assert get_db in app.dependency_overrides
    session_from_override = app.dependency_overrides[get_db]()
    assert session_from_override is test_db_session
    # Verify live connection identity on the overridden session
    ident = verify_live_database_connection(session_from_override)
    assert ident["database"] == "aether_test_db"
    assert ident["port"] == 5433


def test_dependency_overrides_restored_after_each_test():
    """Verify app.dependency_overrides is cleanly restored and empty outside of test_client."""
    assert len(app.dependency_overrides) == 0


def test_normal_application_config_unchanged():
    """Verify that non-pytest application settings and models are completely intact."""
    s = get_settings()
    assert s.DB_NAME == "aether_db"
    assert s.DB_PORT == 5433
    assert s.TEST_DB_NAME == "aether_test_db"
    assert "aether_db" in s.DATABASE_URL


def test_live_connection_identity_verification(test_db_session: Session):
    """Verify that verify_live_database_connection queries PostgreSQL over the wire and checks identity."""
    ident = verify_live_database_connection(test_db_session)
    assert ident["database"] == "aether_test_db"
    assert ident["port"] == 5433


# ==============================================================================
# 3. Database Transactional Rollback and Cross-Test Isolation Tests
# ==============================================================================

def test_transactional_rollback_preserves_clean_state(test_db_engine: Engine):
    """Verify that an outer transaction rollback completely clears inserted records from PostgreSQL."""
    conn = test_db_engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")

    try:
        # Insert test task
        task = Task(
            task_key=f"ROLLBACK-TASK-{uuid.uuid4().hex[:6]}",
            title="Rollback Test Task",
            prompt="Test prompt for transactional rollback verification.",
            category="RESEARCH",
            complexity_level=1,
            protocol_split="CALIBRATION",
            deterministic_constraints={"schema": "none"},
        )
        session.add(task)
        session.commit()  # Commits savepoint only

        # Inside transaction, record is visible
        count_inside = session.query(Task).filter_by(task_key=task.task_key).count()
        assert count_inside == 1
    finally:
        session.close()
        trans.rollback()
        conn.close()

    # Outside transaction on a fresh connection, verify record is completely gone
    with test_db_engine.connect() as fresh_conn:
        count_outside = fresh_conn.execute(
            text("SELECT count(*) FROM tasks WHERE task_key = :key"),
            {"key": task.task_key},
        ).scalar()
        assert count_outside == 0


class TestCrossTestIsolation:
    """Ordered test suite demonstrating that consecutive tests do not see each other's writes."""

    SHARED_TEST_KEY = "ISOLATION-CANARY-RECORD"

    def test_step_1_insert_and_commit(self, test_db_session: Session):
        """Step 1: Verify table does not contain canary record, insert it, and commit."""
        existing = test_db_session.query(Task).filter_by(task_key=self.SHARED_TEST_KEY).first()
        assert existing is None, "Test isolation failed: canary record already exists before Step 1"

        canary = Task(
            task_key=self.SHARED_TEST_KEY,
            title="Isolation Canary",
            prompt="Prompt",
            category="ANALYSIS",
            complexity_level=1,
            protocol_split="CALIBRATION",
            deterministic_constraints={},
        )
        test_db_session.add(canary)
        test_db_session.commit()

        # Canary exists within Step 1's test execution session
        assert test_db_session.query(Task).filter_by(task_key=self.SHARED_TEST_KEY).first() is not None

    def test_step_2_verify_previous_writes_vanished(self, test_db_session: Session):
        """Step 2: Verify that canary record inserted in Step 1 is completely invisible."""
        existing = test_db_session.query(Task).filter_by(task_key=self.SHARED_TEST_KEY).first()
        assert existing is None, "Test isolation failed: canary record leaked into Step 2"

        # Also verify that total count of tasks in test_db_session is 0
        total_tasks = test_db_session.query(Task).count()
        assert total_tasks == 0, f"Expected 0 tasks in clean test session, found {total_tasks}"
