# Phase 5 — Database Test Isolation & Default-Safe Safety Infrastructure

**Document ID:** `AETHER-PH5-DOC-20`  
**Tasks:** Task 5.4.1 & Task 5.4.1.2 — Database Test Isolation & Default-Safe Enforcement  
**Baseline Git Commit:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`  
**Status:** IMPLEMENTED, MIGRATED & EMPIRICALLY VERIFIED (72/72 Tests Passing)  

---

## 1. Executive Summary & Purpose

Tasks 5.4.1 and 5.4.1.2 establish a default-safe, fail-closed database isolation boundary for all automated tests in AETHER.

In earlier development phases (Phases 3 and 4), test runs executed directly against the development database (`aether_db`), leaving behind residual records. While initial Task 5.4.1 implementation provided an isolated test database (`aether_test_db`) and opt-in transactional rollback fixtures, an independent audit revealed that:
1. Existing legacy tests (`test_foundation.py` and `test_baseline_pipeline.py`) called `get_db()` directly, bypassing the opt-in fixtures and connecting to `aether_db`.
2. Any newly authored test that forgot to declare `test_db_session` would silently fall back to `aether_db`.
3. Validating client-side URL strings did not guarantee actual connected server-side identity over the wire.

Task 5.4.1.2 eliminates these failure modes completely:
- **Central Default-Safe Guard:** Attaches a connection listener to `backend.database.engine` under pytest that instantly traps and rejects any connection to `aether_db` with `DatabaseSafetyError`.
- **Exact Database Name Validation:** Requires exact target database name `aether_test_db`, eliminating loose substring matching.
- **Live Server-Side Identity Check:** Executes `SELECT current_database(), inet_server_port()` over the wire to verify server-side connection identity.
- **FastAPI Override Hygiene:** Implements `test_client` and autouse cleanup fixtures, cleanly routing FastAPI requests to `aether_test_db` and rolling back automatically.
- **Complete Legacy Test Migration:** Migrated all 18 legacy tests in Phase 3 and Phase 4 to use `test_db_session` and `test_client`. All 72 backend tests now execute against `aether_test_db` with zero residual records and zero access to `aether_db`.

---

## 2. Threat Model & Multi-Tier Safety Invariants

| Risk / Threat | Vulnerability Mechanism | Implemented Multi-Tier Safety Guard |
| :--- | :--- | :--- |
| **Development DB Contamination** | Tests defaulting to `DATABASE_URL` (`aether_db`). | **Central Pytest Guard:** `block_development_engine_under_pytest` aborts `do_connect` on `dev_engine` immediately with `DatabaseSafetyError`. |
| **Silent Fixture Omission** | New or legacy tests omitting `test_db_session` and calling `get_db()`. | Calling `get_db()` invokes `SessionLocal()`, which hits `dev_engine` and triggers the central pytest guard. |
| **Host System Interference** | Tests accidentally targeting host PostgreSQL service on port 5432. | `validate_test_database_url` and `verify_live_database_connection` strictly forbid port 5432. |
| **Silent Misconfiguration** | Unset `TEST_DATABASE_URL` falling back to production/dev database. | `get_test_database_url` fails closed: raises `DatabaseSafetyError` if unconfigured or empty. |
| **Database Substitution** | Connecting to arbitrary non-test databases on port 5433. | Enforces that target database name must **exactly match** `aether_test_db`. |
| **Cross-Test Pollution** | Records inserted by Test A being queried or asserted by Test B. | `test_db_session` fixture uses outer transaction rollback with savepoint semantics (`join_transaction_mode="create_savepoint"`). |
| **Dependency Override Leaks** | FastAPI `app.dependency_overrides` persisting across tests. | Autouse fixture `cleanup_dependency_overrides` clears overrides before and after every test. |
| **Network Leakage** | Connecting to non-local or remote database hosts. | Restricts connections strictly to `127.0.0.1` and `localhost`. |

---

## 3. Architecture & Implementation

### 3.1 Dedicated Test Database Configuration
- **Cluster Port:** `5433` (Dedicated AETHER local cluster at `D:\AETHER\data\postgres`).
- **Target Database Name:** `aether_test_db` (exact match enforced).
- **Database Owner:** `aether_user` (granted `CREATEDB` to permit automated test lifecycle management).
- **Authentication:** `scram-sha-256` matching local development security policy.
- **Table Initialization:** Initialized with the 8 foundation research schema tables via `Base.metadata.create_all(bind=engine)` during test engine startup.

### 3.2 Dual-Layer Validation Module (`backend/database_safety.py`)

#### Tier 1: Client-Side URL Validation (`validate_test_database_url`)
Parses the connection URL via SQLAlchemy's `make_url()` and enforces:
1. URL is not None, empty, or whitespace.
2. Scheme is valid PostgreSQL.
3. Host is strictly `127.0.0.1` or `localhost`.
4. Port is strictly `5433`. Port 5432 is explicitly rejected with `DatabaseSafetyError`.
5. Database name is strictly and exactly `aether_test_db` (rejects `aether_db`, `postgres`, `template*`, and non-exact names like `unit_test_db`).

#### Tier 2: Live Wire Connection Verification (`verify_live_database_connection`)
Executes live SQL query over active connection:
```sql
SELECT current_database() AS live_db, inet_server_port() AS live_port;
```
Verifies server-side return values:
- `live_db == "aether_test_db"`
- `live_port == 5433`
- Never exposes passwords or credentials in exception messages or logs.

### 3.3 Central Pytest Engine Interception (`backend/tests/conftest.py`)
To prevent tests from silently touching `aether_db`, a SQLAlchemy event listener is registered on `backend.database.engine`:

```python
@event.listens_for(dev_engine, "do_connect")
def block_development_engine_under_pytest(dialect, conn_rec, cargs, cparams):
    raise DatabaseSafetyError(
        "CRITICAL SAFETY VIOLATION: Execution attempted to connect to the development "
        "database engine under pytest. Direct connections to 'aether_db' during test "
        "execution are strictly blocked. Use the 'test_db_session' fixture."
    )
```

**Why this is safe and robust:**
- `conftest.py` is loaded **only** by `pytest`. Normal application runtime (`uvicorn backend.main:app`) never imports `conftest.py` and continues using `aether_db` unhindered.
- Under `pytest`, any invocation of `get_db()`, `SessionLocal()`, or `dev_engine.connect()` without an explicit dependency override triggers `do_connect` and immediately fails closed.

### 3.4 Fixture Architecture & Transactional Rollback

```
+-----------------------------------------------------------+
|               test_db_engine (Session Scope)              |
|  - Validates URL & live identity (aether_test_db:5433)    |
|  - Creates foundation tables via Base.metadata.create_all |
+-----------------------------+-----------------------------+
                              |
                              v
+-----------------------------------------------------------+
|              test_db_session (Function Scope)             |
|  - connection = test_db_engine.connect()                  |
|  - transaction = connection.begin()                       |
|  - session = Session(bind=conn, join_transaction_mode=    |
|                      "create_savepoint")                  |
|  - Runs test code (session.commit() releases savepoints)   |
|  - TEARDOWN: transaction.rollback() (zero residual rows)  |
+-----------------------------+-----------------------------+
                              |
                              v
+-----------------------------------------------------------+
|                test_client (Function Scope)               |
|  - Sets app.dependency_overrides[get_db] =                |
|         lambda: test_db_session                           |
|  - TestClient(app) routes API endpoints to aether_test_db |
|  - TEARDOWN: restores app.dependency_overrides            |
+-----------------------------------------------------------+
```

### 3.5 Rollback Scope & Limitations
- **Covered:** Any code executing within `test_db_session`, including ORM operations and FastAPI endpoints invoked via `test_client`. Application `session.commit()` calls advance only savepoints; the outer transaction rollback purges 100% of rows at test teardown.
- **Not Covered (Bypass Boundaries):** If test code instantiates an independent connection (`test_db_engine.connect()`), creates a standalone session without binding to the outer transaction connection, or spawns an asynchronous background worker process with its own database connection, those writes bypass savepoint tracking and will persist. All tests must strictly use `test_db_session` or `test_client`.

---

## 4. Legacy Test Migration Summary

All legacy tests in `backend/tests/` were updated to use the isolated test database:

1. **`backend/tests/test_foundation.py` (7 tests):**
   - `test_database_health_endpoint`: Monkeypatches `check_database_connection` to probe `test_db_engine`, asserting `database == "aether_test_db"` on port 5433.
   - `test_database_session_creation_and_cleanup`: Migrated from `get_db()` to `test_db_session`.
   - `test_models_and_relationship_validity`: Migrated from `get_db()` to `test_db_session`.
   - `test_experimental_runs_uniqueness_enforcement`: Migrated from `get_db()` to `test_db_session`.
   - API endpoints (`/openapi.json`, `/health`): Migrated to `test_client`.

2. **`backend/tests/test_baseline_pipeline.py` (11 tests):**
   - `test_api_request_validation`: Migrated to `test_client`.
   - `test_api_execute_task_endpoint_success`: Migrated to `test_client`.
   - `test_api_database_persistence_integrity`: Migrated to `test_client` and `test_db_session`.
   - `test_phase3_health_endpoints_regression`: Migrated to `test_client` with `test_db_engine`.

---

## 5. Verification & Test Suite Results

The complete test suite was executed against the isolated infrastructure:

```powershell
.venv\Scripts\pytest.exe backend\tests -v
```

### 5.1 Test Breakdown by Suite (72 Total Tests)
| Test Suite | Purpose | Tests | Status |
| :--- | :--- | :---: | :---: |
| `backend/tests/test_database_isolation.py` | URL safety, exact DB name, port 5432 block, central pytest guard, savepoint rollback, live identity, cross-test isolation | 18 | **PASSED** |
| `backend/tests/test_evaluation_unit.py` | Pure evaluator unit tests (M-01 to M-08, constraints, rubrics, synthesizer, mock judge) | 36 | **PASSED** |
| `backend/tests/test_foundation.py` | FastAPI startup, health, live DB ping, model cascades, uniqueness constraint | 7 | **PASSED** |
| `backend/tests/test_baseline_pipeline.py` | LangGraph fixed execution, parsing, error handling, API validation, Group A persistence | 11 | **PASSED** |
| **Total** | | **72** | **100% PASSED (0.41s)** |

### 5.2 Specific Section E Safety Verification Tests
1. `test_legacy_get_db_blocked_under_pytest`: Calling `get_db()` directly raises `DatabaseSafetyError`. (**PASSED**)
2. `test_accidental_independent_session_blocked`: Calling `SessionLocal()` raises `DatabaseSafetyError`. (**PASSED**)
3. `test_fastapi_test_client_routed_to_test_db`: `test_client` resolves `get_db` to `test_db_session` bound to `aether_test_db`. (**PASSED**)
4. `test_dependency_overrides_restored_after_each_test`: `app.dependency_overrides` is clean and empty outside `test_client`. (**PASSED**)
5. `test_unexpected_database_name_rejected`: Rejects any DB name other than exact `aether_test_db`. (**PASSED**)
6. `test_absent_test_database_configuration_fails_closed`: Empty/None configuration fails closed. (**PASSED**)
7. `test_transactional_rollback_preserves_clean_state`: Rolled-back records leave 0 rows in PostgreSQL. (**PASSED**)
8. `test_normal_application_config_unchanged`: Non-pytest configuration (`aether_db`, port 5433) is completely intact. (**PASSED**)
9. `test_live_connection_identity_verification`: Server-side `current_database()` returns `aether_test_db`. (**PASSED**)

### 5.3 Database State Integrity Audit
Following test execution, row counts across both databases were queried:
- **`aether_db` (Development Database):**
  - `tasks`: 5
  - `experimental_runs`: 5
  - `experimental_conditions`: 3
  - *Result:* **Completely untouched. Zero modification or contamination.**
- **`aether_test_db` (Isolated Test Database):**
  - `tasks`: 0
  - `experimental_runs`: 0
  - `experimental_conditions`: 0
  - *Result:* **Completely clean. 100% rollback verified.**

---

## 6. How to Configure & Execute Safe Tests

### Environment Configuration (`.env`)
```bash
# Dedicated Test Database Configuration (Strictly port 5433, exact match required)
TEST_DB_NAME=aether_test_db
TEST_DATABASE_URL=postgresql+psycopg://aether_user:<password>@127.0.0.1:5433/aether_test_db
```

### Safe Test Commands
```powershell
# Run entire test suite safely (100% isolated)
.venv\Scripts\pytest.exe backend\tests -v

# Run isolation tests only
.venv\Scripts\pytest.exe backend\tests\test_database_isolation.py -v

# Run pure evaluator unit tests only (zero DB access)
.venv\Scripts\pytest.exe backend\tests\test_evaluation_unit.py -v
```

---

## 7. Scope Boundary Compliance

- **No evaluation database tables created:** Deferred to Task 5.4.2.
- **No Alembic migrations created or executed:** Alembic revision tree untouched.
- **No evaluation persistence or aggregation implemented:** Deferred to Task 5.4.2.
- **No modifications to Group A/B/C research rules or Phase 4 pipeline logic:** Preserved.
- **Documents 12–18:** Strictly preserved and untouched.
- **No records deleted in `aether_db`:** All historical development records remain preserved.
- **No Git staging or commits:** All changes remain in the working tree awaiting owner inspection.
