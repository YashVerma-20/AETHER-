"""Pytest Configuration and Database Test Isolation Fixtures.

Provides safe, isolated test database fixtures for all AETHER tests.
Enforces transactional rollback, fail-closed safety against 'aether_db',
and blocks any direct connections to the development engine under pytest.
"""

import pytest
from typing import Generator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.main import app
from backend.database import Base, get_db, engine as dev_engine
import backend.models  # Ensure all model definitions are registered in Base.metadata
from backend.database_safety import (
    DatabaseSafetyError,
    get_test_database_url,
    assert_test_database_isolation,
)


# ==============================================================================
# Central Safety Guard: Block Development Database Engine Under Pytest
# ==============================================================================

@event.listens_for(dev_engine, "do_connect")
def block_development_engine_under_pytest(dialect, conn_rec, cargs, cparams):
    """Intercepts and blocks any attempt by pytest to connect to the development database engine.

    Guarantees:
    - Tests cannot accidentally connect to 'aether_db' via get_db(), SessionLocal(), or engine.connect().
    - Legacy or new tests that fail to use test_db_session will immediately fail-closed.
    - Application runtime outside pytest (uvicorn) is unaffected because conftest.py is never imported.
    """
    raise DatabaseSafetyError(
        "CRITICAL SAFETY VIOLATION: Execution attempted to connect to the development "
        "database engine under pytest. Direct connections to 'aether_db' during test "
        "execution are strictly blocked. Use the 'test_db_session' fixture."
    )


# ==============================================================================
# Isolated Test Database Fixtures
# ==============================================================================

@pytest.fixture(scope="session")
def test_db_engine() -> Generator[Engine, None, None]:
    """Session-scoped SQLAlchemy engine bound strictly to the isolated test database.

    Guarantees:
    - Fails closed if TEST_DATABASE_URL is absent or does not target 'aether_test_db'.
    - Validates client-side URL and live server-side database identity.
    - Idempotently creates required foundation tables in the test database.
    - Disposes engine at test session conclusion.
    """
    url = get_test_database_url()
    engine = create_engine(
        url,
        pool_pre_ping=True,
    )

    # Verify isolation at engine level (URL + live query)
    assert_test_database_isolation(engine)

    # Ensure registered schema tables exist in the isolated test database
    Base.metadata.create_all(bind=engine)

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def test_db_session(test_db_engine: Engine) -> Generator[Session, None, None]:
    """Function-scoped database session wrapped in an outer transaction with savepoint rollback.

    Guarantees:
    - Runs entirely within an outer transaction on 'aether_test_db'.
    - Commits inside test code only advance nested savepoints (join_transaction_mode="create_savepoint").
    - Rolls back the entire outer transaction on test teardown, guaranteeing ZERO residual rows.
    - Prevents cross-test data pollution.
    """
    connection = test_db_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    # Runtime assertion ensuring connection identity is verified
    assert_test_database_isolation(session)

    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def test_client(test_db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient configured with explicit dependency override routing get_db to test_db_session.

    Guarantees that API requests write to 'aether_test_db' and automatically roll back on teardown.
    """
    app.dependency_overrides[get_db] = lambda: test_db_session
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def cleanup_dependency_overrides():
    """Autouse fixture guaranteeing FastAPI dependency overrides are clean before and after each test."""
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()
