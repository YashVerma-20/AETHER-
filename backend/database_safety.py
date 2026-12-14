"""Database Safety and Test Isolation Infrastructure for AETHER.

Enforces strict boundaries between production/development and test databases.
Prevents accidental mutation of 'aether_db' and enforces local cluster port 5433 isolation.
"""

import os
from typing import Optional, Set
from sqlalchemy import text
from sqlalchemy.engine import Engine, Connection, make_url
from sqlalchemy.engine.url import URL
from sqlalchemy.orm import Session

from backend.config import get_settings


class DatabaseSafetyError(RuntimeError):
    """Raised when database safety or test isolation rules are violated."""
    pass


EXPECTED_TEST_DATABASE: str = "aether_test_db"
FORBIDDEN_TEST_DATABASES: Set[str] = {"aether_db", "postgres", "template0", "template1"}
ALLOWED_PORTS: Set[int] = {5433}
FORBIDDEN_PORTS: Set[int] = {5432}
ALLOWED_HOSTS: Set[str] = {"127.0.0.1", "localhost"}


def validate_test_database_url(url: Optional[str]) -> str:
    """Validates that a database connection URL is strictly safe for test execution.

    Enforces:
    1. URL must not be None or empty.
    2. URL must be parseable by SQLAlchemy.
    3. Host must be localhost / 127.0.0.1.
    4. Port must strictly be 5433 (dedicated AETHER local cluster).
       Port 5432 (host PostgreSQL) is explicitly rejected with DatabaseSafetyError.
    5. Database name must NOT be in FORBIDDEN_TEST_DATABASES (especially 'aether_db').
    6. Database name must EXACTLY match 'aether_test_db'.

    Args:
        url: Database connection URL string.

    Returns:
        str: Validated URL string.

    Raises:
        DatabaseSafetyError: If any isolation invariant is violated.
    """
    if url is None or not isinstance(url, str) or not url.strip():
        raise DatabaseSafetyError(
            "Test database configuration error: TEST_DATABASE_URL is missing, empty, or not configured."
        )

    clean_url = url.strip()

    try:
        parsed: URL = make_url(clean_url)
    except Exception as exc:
        raise DatabaseSafetyError(f"Malformed test database URL: {exc}") from exc

    # 1. Validate database name existence, protection, and exact match
    db_name = parsed.database
    if not db_name:
        raise DatabaseSafetyError("Test database URL does not specify a database name.")

    db_lower = db_name.lower()
    if db_lower in FORBIDDEN_TEST_DATABASES or db_lower == "aether_db":
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Execution against protected database '{db_name}' is forbidden in tests. "
            f"Tests must use dedicated test database '{EXPECTED_TEST_DATABASE}'."
        )

    if db_lower != EXPECTED_TEST_DATABASE:
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Test database name '{db_name}' is not allowed. "
            f"Expected exact database name '{EXPECTED_TEST_DATABASE}'."
        )

    # 2. Validate host
    host = parsed.host
    if not host or host not in ALLOWED_HOSTS:
        raise DatabaseSafetyError(
            f"Test database host '{host}' is invalid. Tests must run on localhost/127.0.0.1."
        )

    # 3. Validate port
    port = parsed.port
    if port in FORBIDDEN_PORTS:
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Test database configured on port {port}. "
            "Port 5432 is the host PostgreSQL instance and must NEVER be accessed by AETHER tests. "
            "Use port 5433 exclusively."
        )

    if port not in ALLOWED_PORTS:
        raise DatabaseSafetyError(
            f"Test database port {port} is invalid. Tests must run on dedicated port 5433."
        )

    return clean_url


def verify_live_database_connection(target: object) -> dict:
    """Performs a live SQL query to verify the actual connected database identity and port over the wire.

    Distinguishes client-side URL string validation from actual runtime server-side identity.

    Args:
        target: SQLAlchemy Session, Connection, or Engine.

    Returns:
        dict: Verified runtime database identity info {'database': ..., 'port': ...}.

    Raises:
        DatabaseSafetyError: If connected to an unauthorized or protected database.
    """
    if isinstance(target, Session):
        conn = target.connection()
    elif isinstance(target, Connection):
        conn = target
    elif isinstance(target, Engine):
        with target.connect() as c:
            return verify_live_database_connection(c)
    else:
        raise DatabaseSafetyError(f"Cannot inspect live database identity for unknown target type: {type(target)}")

    try:
        row = conn.execute(
            text("SELECT current_database() AS live_db, inet_server_port() AS live_port;")
        ).mappings().first()
    except Exception as exc:
        raise DatabaseSafetyError(f"Failed to query live database connection identity: {exc}") from exc

    if not row:
        raise DatabaseSafetyError("Live database identity query returned empty response.")

    live_db = row["live_db"]
    live_port = row["live_port"]

    if live_db in FORBIDDEN_TEST_DATABASES or live_db == "aether_db":
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Live connection is connected to protected database '{live_db}'. "
            f"Expected '{EXPECTED_TEST_DATABASE}'."
        )

    if live_db != EXPECTED_TEST_DATABASE:
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Live connection is connected to unauthorized database '{live_db}'. "
            f"Expected '{EXPECTED_TEST_DATABASE}'."
        )

    if live_port in FORBIDDEN_PORTS:
        raise DatabaseSafetyError(
            f"CRITICAL SAFETY VIOLATION: Live connection is connected to host PostgreSQL port {live_port}. "
            "Port 5432 is strictly forbidden."
        )

    if live_port is not None and live_port not in ALLOWED_PORTS:
        raise DatabaseSafetyError(
            f"Live connection is connected to unauthorized server port {live_port}. Expected port 5433."
        )

    return {"database": live_db, "port": live_port}


def get_test_database_url() -> str:
    """Retrieves and validates the test database URL from environment or configuration.

    Fails closed if TEST_DATABASE_URL is not explicitly configured or is invalid.

    Returns:
        str: Validated test database URL.

    Raises:
        DatabaseSafetyError: If unconfigured, empty, or fails validation.
    """
    # 1. Check explicit environment variable
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        # 2. Check pydantic settings
        settings = get_settings()
        url = getattr(settings, "TEST_DATABASE_URL", None)

    if not url:
        raise DatabaseSafetyError(
            "Test database configuration error: TEST_DATABASE_URL is missing, empty, or not configured."
        )

    return validate_test_database_url(url)


def assert_test_database_isolation(target: object) -> None:
    """Verifies that an active SQLAlchemy Session, Connection, or Engine connects to an isolated test database.

    Enforces both client-side URL validation and live wire connection verification.

    Args:
        target: SQLAlchemy Session, Connection, or Engine.

    Raises:
        DatabaseSafetyError: If connected to an unsafe or production/development database.
    """
    if isinstance(target, Session):
        bind = target.get_bind()
        engine = bind.engine if isinstance(bind, Connection) else bind
    elif isinstance(target, Connection):
        engine = target.engine
    elif isinstance(target, Engine):
        engine = target
    else:
        raise DatabaseSafetyError(f"Cannot inspect database isolation for unknown target type: {type(target)}")

    # 1. Validate client-side configured URL
    url = engine.url
    validate_test_database_url(str(url))

    # 2. Validate live server-side connection identity
    verify_live_database_connection(target)
