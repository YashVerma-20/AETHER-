"""Analysis & Critique benchmark tasks (N=15: 10 Calibration, 5 Held-Out)."""

from typing import List
from scripts.catalog_data.common import BenchmarkTask, create_task

def get_analysis_critique_tasks() -> List[BenchmarkTask]:
    tasks: List[BenchmarkTask] = []

    # =========================================================================
    # CELL 10: Analysis & Critique - Low Complexity (Level 1)
    # Calibration: Tasks 31, 32, 33 | Held-Out: Tasks 56, 57
    # =========================================================================

    tasks.append(create_task(
        task_index=31,
        domain="Analysis & Critique",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Code Review Critique: Unclosed Database Connection Pool Leak",
        prompt="Critique the provided Python database query function submitted in a pull request. Identify the critical resource leak vulnerability, explain the exact execution path under which the leak manifests, and provide a refactored version adhering to Python best practices using context managers.",
        input_material=(
            "```python\n"
            "def fetch_user_profile(user_id: str, db_pool):\n"
            "    conn = db_pool.get_connection()\n"
            "    cursor = conn.cursor()\n"
            "    cursor.execute('SELECT email, role, status FROM users WHERE id = %s', (user_id,))\n"
            "    row = cursor.fetchone()\n"
            "    if not row:\n"
            "        raise ValueError(f'User {user_id} not found')\n"
            "    profile = {'email': row[0], 'role': row[1], 'status': row[2]}\n"
            "    cursor.close()\n"
            "    conn.close()\n"
            "    return profile\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Vulnerability Diagnosis', '### Leak Execution Path', and '### Refactored Implementation'.",
        reference_answer=(
            "### Vulnerability Diagnosis\n"
            "The function contains a critical resource leak vulnerability: database connections and cursors are not released if an exception is raised during execution. Specifically, when `user_id` does not exist (`if not row:`), the function raises a `ValueError` before reaching `cursor.close()` and `conn.close()`. Similarly, any SQL execution error or network disconnect leaves the underlying physical socket checked out of `db_pool`, eventually exhausting the connection pool and causing complete service outage.\n\n"
            "### Leak Execution Path\n"
            "1. Client requests non-existent user `user_id='9999'`.\n"
            "2. `conn = db_pool.get_connection()` acquires an active slot from the pool.\n"
            "3. `cursor.fetchone()` returns `None`.\n"
            "4. `raise ValueError(...)` triggers immediately. Control jumps out of the function scope.\n"
            "5. Lines `cursor.close()` and `conn.close()` are bypassed.\n"
            "6. Repeated requests consume all pool connections until `db_pool.get_connection()` blocks indefinitely.\n\n"
            "### Refactored Implementation\n"
            "```python\n"
            "def fetch_user_profile(user_id: str, db_pool):\n"
            "    with db_pool.get_connection() as conn:\n"
            "        with conn.cursor() as cursor:\n"
            "            cursor.execute('SELECT email, role, status FROM users WHERE id = %s', (user_id,))\n"
            "            row = cursor.fetchone()\n"
            "            if not row:\n"
            "                raise ValueError(f'User {user_id} not found')\n"
            "            return {'email': row[0], 'role': row[1], 'status': row[2]}\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Vulnerability Diagnosis", "### Leak Execution Path", "### Refactored Implementation"],
            "max_words": 600,
            "min_words": 120,
            "forbidden_terms": ["looks good to me", "LGTM"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies unhandled exception bypass of conn.close(), specifically in the `if not row: raise ValueError` branch, and provides correct context manager (`with`) implementation.",
            "completeness": "Covers diagnosis, step-by-step trace of failure, and complete working refactored code.",
            "coherence": "Structured code review feedback.",
            "relevance": "Direct focus on resource lifecycle management."
        },
        constraints_and_assumptions="Assume standard DB-API 2.0 / connection pool interfaces supporting context managers.",
        complexity_rationale="Low complexity (Level 1): Direct code review identifying an unhandled exception path bypassing cleanup in standard procedural Python.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=32,
        domain="Analysis & Critique",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Unit Test Suite Critique: Tautological Assertions and Mock Pollution",
        prompt="Critique the provided unit test suite written in Python `unittest.mock`. Identify two severe testing anti-patterns (tautological/vacuous assertions and mock pollution), explain why this test provides false positive confidence, and rewrite the test to assert genuine functional behavior.",
        input_material=(
            "```python\n"
            "from unittest.mock import MagicMock\n"
            "from service import DiscountCalculator\n\n"
            "def test_calculate_discount():\n"
            "    calc = DiscountCalculator()\n"
            "    calc.apply_coupon = MagicMock(return_value=80.0)\n"
            "    \n"
            "    # Execute\n"
            "    result = calc.apply_coupon('SPRING20', 100.0)\n"
            "    \n"
            "    # Assertions\n"
            "    calc.apply_coupon.assert_called_once_with('SPRING20', 100.0)\n"
            "    assert result == 80.0\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Anti-Pattern Diagnosis', '### False Confidence Analysis', and '### Remediated Test Suite'.",
        reference_answer=(
            "### Anti-Pattern Diagnosis\n"
            "1. Tautological / Vacuous Assertion: The test asserts `assert result == 80.0`, but `80.0` was hardcoded as the return value of `MagicMock(return_value=80.0)` directly on the tested method! The test is simply asserting that the mock returns what the test told it to return, verifying zero actual calculation logic.\n"
            "2. Mocking the System Under Test (SUT): The method being tested (`apply_coupon`) is mocked out entirely (`calc.apply_coupon = MagicMock(...)`). By replacing the target method with a mock, the actual implementation of `apply_coupon` inside `DiscountCalculator` is never executed or tested.\n\n"
            "### False Confidence Analysis\n"
            "If a developer introduces a catastrophic bug in `apply_coupon` (e.g. dividing by zero, calculating negative discounts, or ignoring coupon expiration), this test will STILL pass with 100% green status. It creates dangerous illusion of test coverage while exercising 0 lines of business logic.\n\n"
            "### Remediated Test Suite\n"
            "```python\n"
            "import pytest\n"
            "from service import DiscountCalculator\n\n"
            "def test_calculate_discount_valid_percentage():\n"
            "    calc = DiscountCalculator()\n"
            "    # Test real business logic without mocking the method under test\n"
            "    result = calc.apply_coupon('SPRING20', 100.0)\n"
            "    assert result == 80.0\n"
            "\n"
            "def test_calculate_discount_invalid_coupon():\n"
            "    calc = DiscountCalculator()\n"
            "    with pytest.raises(ValueError, match='Invalid coupon'):\n"
            "        calc.apply_coupon('INVALID_CODE', 100.0)\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Anti-Pattern Diagnosis", "### False Confidence Analysis", "### Remediated Test Suite"],
            "max_words": 600,
            "min_words": 120,
            "forbidden_terms": ["great test", "sufficient coverage"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies mocking the method under test and tautological return_value assertions, explains why bugs would pass undetected, and provides real unit test exercising genuine implementation.",
            "completeness": "Covers both anti-patterns, false confidence diagnosis, and working remediated code.",
            "coherence": "Structured testing methodology critique.",
            "relevance": "Direct focus on unit testing anti-patterns."
        },
        constraints_and_assumptions="Assume DiscountCalculator is a pure in-memory calculation service without external network dependencies.",
        complexity_rationale="Low complexity (Level 1): Direct critique of classic unit testing anti-patterns (mocking the SUT).",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=33,
        domain="Analysis & Critique",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="REST API Design Critique: Non-Idempotent HTTP Verb Misuse",
        prompt="Critique the provided OpenAPI / REST API route specification. Identify violations of RFC 9110 HTTP semantics regarding verb idempotency, safety, cacheability, and query-string parameter pollution. Provide the compliant, REST-idiomatic refactored endpoints.",
        input_material=(
            "Proposed API Routes:\n"
            "1. `GET /api/users/delete?userId=1042` - Deletes a user account.\n"
            "2. `POST /api/items/search?query=laptops` - Searches catalog items and returns matching results.\n"
            "3. `POST /api/users/1042/update-email` - Updates user email address; payload: `{'email': 'new@example.com'}`."
        ),
        expected_output_format="Markdown document with sections: '### Semantic RFC Violations', '### Operational and Caching Hazards', and '### Compliant API Specification'.",
        reference_answer=(
            "### Semantic RFC Violations\n"
            "1. Route 1 (`GET /api/users/delete?userId=...`): Severe violation of RFC 9110 §9.2.1. HTTP `GET` must be safe (read-only) and idempotent. Using `GET` to mutate or delete persistent state breaks the core semantic contract of the Web.\n"
            "2. Route 2 (`POST /api/items/search`): HTTP `GET` is the standard verb for safe queries. Using `POST` for search prevents standard HTTP response caching at edge CDNs and browser caches, and prevents bookmarking or link sharing.\n"
            "3. Route 3 (`POST /api/users/1042/update-email`): RPC-style action path ('update-email'). RESTful design operates on resources and standard HTTP verbs (`PATCH` for partial updates or `PUT` for complete resource replacement).\n\n"
            "### Operational and Caching Hazards\n"
            "- Route 1 Hazard: Web crawlers, search indexing bots, and browser prefetching mechanisms trigger `GET` requests automatically. A crawler indexing this link will inadvertently purge customer accounts!\n"
            "- Route 2 Hazard: Every repeated catalog search bypasses reverse-proxy caches (e.g. Varnish, Cloudflare), forcing redundant compute load on backend databases.\n\n"
            "### Compliant API Specification\n"
            "1. `DELETE /api/users/{userId}`: Idiomatic resource deletion; idempotent.\n"
            "2. `GET /api/items?query=laptops`: Safe, cacheable search query.\n"
            "3. `PATCH /api/users/{userId}` with payload `{'email': 'new@example.com'}`: Idempotent partial update to user entity."
        ),
        deterministic_constraints={
            "required_sections": ["### Semantic RFC Violations", "### Operational and Caching Hazards", "### Compliant API Specification"],
            "max_words": 600,
            "min_words": 120,
            "forbidden_terms": ["all verbs are fine", "it doesn't matter"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies GET state mutation hazards (crawler deletion), POST search caching issues, and RPC path antipattern, providing DELETE, GET, and PATCH/PUT corrections.",
            "completeness": "Critiques all three routes against RFC 9110 principles with concrete operational risks.",
            "coherence": "Structured REST architectural critique.",
            "relevance": "Direct focus on HTTP protocol semantics."
        },
        constraints_and_assumptions="Conform to RFC 9110 HTTP Semantics.",
        complexity_rationale="Low complexity (Level 1): Evaluation of API interface design against established RFC standards.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=56,
        domain="Analysis & Critique",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Web Security Critique: Permissive CORS and Insecure JWT Header Validation",
        prompt="Critique the provided web middleware implementation handling Cross-Origin Resource Sharing (CORS) and JSON Web Token (JWT) verification. Identify two critical security vulnerabilities, explain the concrete attack vectors (CORS credential theft and JWT 'alg: none' / key confusion), and provide hardened production code.",
        input_material=(
            "```python\n"
            "# Middleware configuration\n"
            "def handle_cors(request, response):\n"
            "    # Echo origin to support cross-origin requests\n"
            "    origin = request.headers.get('Origin', '*')\n"
            "    response.headers['Access-Control-Allow-Origin'] = origin\n"
            "    response.headers['Access-Control-Allow-Credentials'] = 'true'\n"
            "\n"
            "def verify_jwt_token(token_string):\n"
            "    # Decode header without verification to determine algorithm\n"
            "    header = jwt.get_unverified_header(token_string)\n"
            "    alg = header.get('alg', 'none')\n"
            "    if alg.lower() == 'none':\n"
            "        return jwt.decode(token_string, options={'verify_signature': False})\n"
            "    return jwt.decode(token_string, PUBLIC_KEY, algorithms=[alg])\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Security Vulnerability Analysis', '### Exploitation Scenario Walkthrough', and '### Hardened Implementation'.",
        reference_answer=(
            "### Security Vulnerability Analysis\n"
            "1. Permissive CORS Origin Reflection with Credentials: The middleware dynamically echoes back the incoming `Origin` header (`response.headers['Access-Control-Allow-Origin'] = origin`) while simultaneously setting `Access-Control-Allow-Credentials = 'true'`. This completely invalidates the Same-Origin Policy (SOP). Any malicious website visited by an authenticated user can read private API responses containing sensitive user data.\n"
            "2. JWT 'alg: none' / Arbitrary Algorithm Acceptance: The token verifier explicitly permits `alg: 'none'` with `verify_signature: False`. An attacker can forge an arbitrary token payload (e.g., `{'role': 'admin'}`) with `alg: none` and bypass authentication completely without possessing any cryptographic key.\n\n"
            "### Exploitation Scenario Walkthrough\n"
            "- CORS Attack: Malicious site `evil.com` embeds `fetch('https://target.com/api/account', {credentials: 'include'})`. The server echoes `evil.com` and credentials=true; `evil.com`'s script reads user profile, emails, and balances.\n"
            "- JWT Attack: Attacker crafts base64 header `{\"alg\": \"none\", \"typ\": \"JWT\"}` and claims `{\"sub\": \"admin\", \"role\": \"superadmin\"}`. The verifier skips signature checking and grants root privileges.\n\n"
            "### Hardened Implementation\n"
            "```python\n"
            "ALLOWED_ORIGINS = {'https://app.example.com', 'https://admin.example.com'}\n"
            "\n"
            "def handle_cors(request, response):\n"
            "    origin = request.headers.get('Origin')\n"
            "    if origin in ALLOWED_ORIGINS:\n"
            "        response.headers['Access-Control-Allow-Origin'] = origin\n"
            "        response.headers['Access-Control-Allow-Credentials'] = 'true'\n"
            "\n"
            "def verify_jwt_token(token_string):\n"
            "    # Strictly enforce expected asymmetric algorithm and public key\n"
            "    return jwt.decode(\n"
            "        token_string,\n"
            "        PUBLIC_KEY,\n"
            "        algorithms=['RS256'],\n"
            "        options={'verify_signature': True, 'require': ['exp', 'sub']}\n"
            "    )\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Security Vulnerability Analysis", "### Exploitation Scenario Walkthrough", "### Hardened Implementation"],
            "max_words": 650,
            "min_words": 150,
            "forbidden_terms": ["secure enough", "harmless"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies CORS origin-reflection + credentials vulnerability and JWT alg:none signature bypass, details realistic exploit scenarios, and writes hardened code enforcing explicit origin allowlists and algorithms=['RS256'].",
            "completeness": "Covers both vulnerabilities, exploitation mechanics, and remediated code.",
            "coherence": "Structured application security audit format.",
            "relevance": "Direct focus on web security protocols."
        },
        constraints_and_assumptions="Assume production environment with authenticated session cookies and JWT bearer tokens.",
        complexity_rationale="Low complexity (Level 1): Identification of standard, well-documented web application security vulnerabilities.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=57,
        domain="Analysis & Critique",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Database Query Plan Critique: Missing Composite Index Full Table Scan",
        prompt="Critique the provided PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` execution plan for a slow query. Identify the physical scan bottleneck, analyze why an existing single-column index on `created_at` was ignored or ineffective, and propose the optimal composite B-Tree index to convert the plan to an index-only or index scan.",
        input_material=(
            "Query:\n"
            "SELECT id, user_id, amount, status FROM transactions\n"
            "WHERE organization_id = '8a7f2e1a-33b4-49c7-8199-112233445566'\n"
            "  AND status = 'PENDING'\n"
            "ORDER BY created_at DESC\n"
            "LIMIT 20;\n\n"
            "Execution Plan Output:\n"
            "Limit (cost=45210.12..45210.17 rows=20 width=64) (actual time=842.112..842.118 rows=20 loops=1)\n"
            "  Buffers: shared hit=12140 read=32800\n"
            "  -> Sort (cost=45210.12..45218.45 rows=3330 width=64) (actual time=842.110..842.114 rows=20 loops=1)\n"
            "        Sort Key: created_at DESC\n"
            "        Sort Method: top-N heapsort Memory: 28kB\n"
            "        -> Seq Scan on transactions (cost=0.00..45080.00 rows=3330 width=64) (actual time=12.450..839.210 rows=3410 loops=1)\n"
            "              Filter: ((status = 'PENDING'::text) AND (organization_id = '8a7f2e1a-33b4-49c7-8199-112233445566'::uuid))\n"
            "              Rows Removed by Filter: 996590\n"
            "              Buffers: shared hit=12140 read=32800"
        ),
        expected_output_format="Markdown document with sections: '### Query Plan Diagnosis', '### Index Inefficacy Rationale', and '### Remediation DDL and Projected Plan'.",
        reference_answer=(
            "### Query Plan Diagnosis\n"
            "The execution plan reveals a catastrophic performance bottleneck: a full Sequential Scan (`Seq Scan on transactions`) scanning 1,000,000 rows (reading 44,940 buffer pages from disk/cache) and filtering out 996,590 rows to find only 3,410 matching records, taking 839 ms. This is followed by an expensive Top-N in-memory sort on `created_at DESC`.\n\n"
            "### Index Inefficacy Rationale\n"
            "An index on `created_at` alone is useless because the query filters strictly on `organization_id` and `status`. If the planner scanned the `created_at` index backwards, it would have to fetch table rows for every historical transaction across all organizations to check if they match the filter, which is slower than a sequential scan.\n\n"
            "### Remediation DDL and Projected Plan\n"
            "Create a composite B-Tree index following the Equality-Equality-Range/Sort pattern:\n"
            "```sql\n"
            "CREATE INDEX idx_transactions_org_status_created \n"
            "ON transactions (organization_id, status, created_at DESC);\n"
            "```\n"
            "Impact of Remediation:\n"
            "1. Fast B-Tree Traversal: Directly seeks to `(org_id, 'PENDING')` in O(log N) page reads.\n"
            "2. Avoids Sorting: Because index keys are ordered by `created_at DESC`, the planner walks the first 20 matching index tuples and halts (`Limit`).\n"
            "3. Projected Runtime: Drops from ~842 ms to < 1.0 ms with ~4 buffer page reads."
        ),
        deterministic_constraints={
            "required_sections": ["### Query Plan Diagnosis", "### Index Inefficacy Rationale", "### Remediation DDL and Projected Plan"],
            "max_words": 650,
            "min_words": 150,
            "forbidden_terms": ["add more RAM", "hardware upgrade"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies Seq Scan filtering 996k rows as root cause, explains why single-column index failed, specifies correct composite index `(organization_id, status, created_at DESC)`, and explains index-ordered limit elimination of sort.",
            "completeness": "Covers plan diagnosis, index reasoning, exact DDL, and projected performance improvement.",
            "coherence": "Structured database tuning analysis.",
            "relevance": "Direct focus on relational indexing internals."
        },
        constraints_and_assumptions="Assume standard PostgreSQL B-Tree indexing behavior.",
        complexity_rationale="Low complexity (Level 1): Execution plan performance triage and composite index recommendation.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 11: Analysis & Critique - Moderate Complexity (Level 2)
    # Calibration: Tasks 34, 35, 36, 37 | Held-Out: Task 58
    # =========================================================================

    tasks.append(create_task(
        task_index=34,
        domain="Analysis & Critique",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Cascading Outage Root-Cause Analysis: Unbounded Retries and Thundering Herd",
        prompt="Perform a root-cause systems analysis of a catastrophic cascading outage in a distributed microservices network following a transient 5-second database network blip. Critique the client retry policies, connection pool sizing, and circuit breaker configurations that transformed a brief glitch into a 45-minute self-inflicted DDoS. Formulate a resilient systems remediation blueprint.",
        input_material=(
            "System Architecture & Incident Telemetry:\n"
            "- Architecture: 200 frontend API pods calling `OrderService`, which calls Primary PostgreSQL.\n"
            "- Incident Timeline:\n"
            "  * 10:00:00 - Switch failover causes 5-second network drop between OrderService and DB.\n"
            "  * 10:00:03 - In-flight queries fail with ConnectionTimeout. All 200 API pods execute immediate, un-jittered retries (3 retries per request with 100ms fixed backoff).\n"
            "  * 10:00:06 - DB network restores. However, 200 pods * 50 workers = 10,000 concurrent connection requests hit PostgreSQL simultaneously (Max connections = 1,000).\n"
            "  * 10:00:10 - Postgres CPU spikes to 100% due to OS process fork/context switching contention. Query latency surges to 15s.\n"
            "  * 10:00:15 - Upstream client timeouts fire at 10s, but OrderService keeps executing the backend queries to completion, wasting CPU.\n"
            "  * 10:45:00 - Outage persists until engineers manually rate-limit incoming ingress traffic to 10% capacity."
        ),
        expected_output_format="Markdown document with sections: '### Cascading Failure Dynamics Diagnosis', '### Architectural Anti-Patterns Identified', and '### Resilient Systems Remediation Blueprint'.",
        reference_answer=(
            "### Cascading Failure Dynamics Diagnosis\n"
            "The outage was a textbook Thundering Herd / Retry Storm failure cascade:\n"
            "1. Amplification Factor: Immediate retries multiplied request volume by 4x during the fault. Because backoff was fixed (100ms) with zero jitter, retries arrived in synchronized lockstep bursts, transforming a transient network glitch into a massive self-inflicted Denial of Service.\n"
            "2. Queue Saturation & Context Thrashing: 10,000 simultaneous connections inundated a database sized for 1,000. PostgreSQL processes connections via dedicated OS backend processes; context switching overhead paralyzed the CPU.\n"
            "3. Work Wastage (Orphaned Queries): Upstream clients timed out at 10s and closed their sockets, but `OrderService` lacked context cancellation. The database spent 100% of its CPU processing expensive dead queries whose callers had already abandoned the request.\n\n"
            "### Architectural Anti-Patterns Identified\n"
            "- Synchronized Fixed Retries: Lack of exponential backoff and randomized full jitter.\n"
            "- Missing Client-Side Concurrency Throttling: Absence of circuit breakers to fail-fast during database distress.\n"
            "- Unbuffered Database Ingestion: Absence of a connection pooling proxy (PgBouncer) between application pods and database cores.\n"
            "- Missing End-to-End Context Cancellation: Requests continued processing after client abandonment.\n\n"
            "### Resilient Systems Remediation Blueprint\n"
            "1. Exponential Backoff with Full Jitter: Implement Decorrelated Full Jitter (`sleep = random(0, min(cap, base * 2^attempt))`).\n"
            "2. Connection Pooling Tier: Deploy PgBouncer in transaction-pooling mode to cap database connections to a stable pool of 100-200 active connections regardless of frontend pod counts.\n"
            "3. Distributed Circuit Breakers: Configure Netflix Hystrix / Resilience4j circuit breakers: trip open when 5xx errors exceed 20% over 5s, failing fast without hitting the database.\n"
            "4. Context Propagation: Enforce OpenTelemetry / HTTP cancellation token propagation (`request.ctx.done()`) to abort downstream SQL queries the instant an upstream HTTP client disconnects."
        ),
        deterministic_constraints={
            "required_sections": ["### Cascading Failure Dynamics Diagnosis", "### Architectural Anti-Patterns Identified", "### Resilient Systems Remediation Blueprint"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["restart the database repeatedly", "bad luck"],
        },
        rubric_criteria={
            "correctness": "Accurately details retry storm amplification, fixed backoff synchronization, context-switching collapse, dead/orphaned query CPU wastage, and prescribes full jitter, PgBouncer, circuit breakers, and context cancellation.",
            "completeness": "Covers failure mechanics, anti-pattern taxonomy, and comprehensive systems remediation.",
            "coherence": "Structured distributed systems reliability post-mortem analysis.",
            "relevance": "Direct focus on distributed systems resilience."
        },
        constraints_and_assumptions="Assume standard microservice architecture and PostgreSQL backend.",
        complexity_rationale="Moderate complexity (Level 2): Multi-tier distributed systems failure analysis evaluating cascading dynamics, queueing theory, and feedback loops.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=35,
        domain="Analysis & Critique",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Concurrency Race Condition Critique: Go Sync.WaitGroup and Channel Closure",
        prompt="Critique the provided concurrent Go pipeline implementation. Identify two critical concurrency bugs (data race on shared closure and panic on channel double-close / send to closed channel), explain how they violate Go's memory model, and provide a race-free, idiomatic refactored pipeline.",
        input_material=(
            "```go\n"
            "func ProcessTasks(tasks []string) []string {\n"
            "    var wg sync.WaitGroup\n"
            "    resultsChan := make(chan string, len(tasks))\n"
            "    \n"
            "    for _, task := range tasks {\n"
            "        wg.Add(1)\n"
            "        go func() {\n"
            "            defer wg.Done()\n"
            "            // Process task\n"
            "            res := strings.ToUpper(task)\n"
            "            resultsChan <- res\n"
            "        }()\n"
            "    }\n"
            "    \n"
            "    wg.Wait()\n"
            "    close(resultsChan)\n"
            "    \n"
            "    var out []string\n"
            "    for r := range resultsChan {\n"
            "        out = append(out, r)\n"
            "    }\n"
            "    return out\n"
            "}\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Concurrency Bug Diagnosis', '### Memory Model Violation Mechanics', and '### Idiomatic Go Implementation'.",
        reference_answer=(
            "### Concurrency Bug Diagnosis\n"
            "1. Loop Variable Capture Race: In the loop `for _, task := range tasks`, the goroutine closure captures the variable `task` by reference, not by value. Because `task` is mutated on each loop iteration while spawned goroutines run concurrently, all goroutines race to read `task`, frequently resulting in duplicate processing of the final element and missed inputs.\n"
            "2. Buffer/Channel Deadlock Risk: While `resultsChan` is buffered to `len(tasks)`, in realistic pipelines with large inputs or unbounded slices, buffering to `len(tasks)` risks massive memory allocation. If the buffer is undersized, `resultsChan <- res` blocks before `wg.Wait()` completes, causing a circular deadlock.\n\n"
            "### Memory Model Violation Mechanics\n"
            "Under the Go Memory Model, an unsynchronized read of a variable being actively written by another goroutine is a data race with undefined behavior. The loop assigns to the single memory address of `task` while concurrent goroutines execute `strings.ToUpper(task)`. Detecting this with `go test -race` triggers a `DATA RACE` warning.\n\n"
            "### Idiomatic Go Implementation\n"
            "```go\n"
            "func ProcessTasks(tasks []string) []string {\n"
            "    resultsChan := make(chan string, len(tasks))\n"
            "    var wg sync.WaitGroup\n"
            "    \n"
            "    for _, task := range tasks {\n"
            "        wg.Add(1)\n"
            "        // Pass task as explicit function parameter to bind by value\n"
            "        go func(t string) {\n"
            "            defer wg.Done()\n"
            "            resultsChan <- strings.ToUpper(t)\n"
            "        }(task)\n"
            "    }\n"
            "    \n"
            "    // Close channel once all workers finish\n"
            "    wg.Wait()\n"
            "    close(resultsChan)\n"
            "    \n"
            "    out := make([]string, 0, len(tasks))\n"
            "    for r := range resultsChan {\n"
            "        out = append(out, r)\n"
            "    }\n"
            "    return out\n"
            "}\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Concurrency Bug Diagnosis", "### Memory Model Violation Mechanics", "### Idiomatic Go Implementation"],
            "max_words": 650,
            "min_words": 150,
            "forbidden_terms": ["time.Sleep", "add mutex everywhere"],
        },
        rubric_criteria={
            "correctness": "Accurately diagnoses loop variable capture closure bug and channel synchronization, explains Go memory model data race, and refactors by passing `task` as value argument to goroutine.",
            "completeness": "Covers both bug analysis, memory model formal semantics, and working corrected Go code.",
            "coherence": "Structured systems concurrency analysis.",
            "relevance": "Direct focus on Go runtime concurrency patterns."
        },
        constraints_and_assumptions="Assume Go 1.21 or earlier semantics (note Go 1.22 changes loop variable scoping, but passing parameter remains standard best practice).",
        complexity_rationale="Moderate complexity (Level 2): Concurrency analysis of memory model invariants, variable escape/capture semantics, and channel synchronization in Go.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=36,
        domain="Analysis & Critique",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Machine Learning Evaluation Critique: Target Leakage and Inappropriate Metrics",
        prompt="Critique the evaluation methodology of an enterprise customer churn prediction model. Identify a critical target data leakage flaw in feature engineering, evaluate why reporting 96% ROC-AUC creates a deceptive illusion of performance on a 1% imbalanced dataset, and recommend appropriate evaluation metrics and split validation protocols.",
        input_material=(
            "Model Development Report:\n"
            "- Dataset: 500,000 customer records. Target: `churned` (0 = active, 1 = churned within next 30 days). Positive class prevalence = 1.0% (5,000 churn events).\n"
            "- Feature Engineering: Engineers added feature `support_tickets_last_30_days` and `account_cancellation_survey_score`.\n"
            "- Preprocessing: Standard Scaler fitted on the entire dataset prior to 80/20 train/test random split.\n"
            "- Reported Results: XGBoost achieved 96.5% ROC-AUC and 98.9% Accuracy on the test set."
        ),
        expected_output_format="Markdown document with sections: '### Target Leakage and Preprocessing Contamination', '### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)', and '### Rigorous Evaluation Protocol Recommendation'.",
        reference_answer=(
            "### Target Leakage and Preprocessing Contamination\n"
            "1. Direct Target Leakage: The feature `account_cancellation_survey_score` is collected only after a user initiates cancellation. Including a post-churn action as a predictive feature gives the model hindsight knowledge of the target, guaranteeing near-perfect training scores that collapse in production.\n"
            "2. Data Leakage via Preprocessing: Fitting `StandardScaler` across the entire 500,000 records before splitting leaks test set distribution statistics (mean and variance) into the training fold, violating train/test isolation.\n\n"
            "### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)\n"
            "1. Accuracy Deception: In a dataset with 1% churn, a trivial dummy model that predicts `churned = 0` for every user achieves 99.0% Accuracy while catching zero churners.\n"
            "2. ROC-AUC Distortion: ROC-AUC evaluates True Positive Rate vs False Positive Rate ($FPR = FP / (FP + TN)$). Because the negative class is massive ($TN = 99\\%$ of data), the denominator of FPR is huge. A model producing thousands of False Positives still reports an artificially microscopic FPR, driving ROC-AUC to 96% while precision remains dismally low (< 10%).\n\n"
            "### Rigorous Evaluation Protocol Recommendation\n"
            "1. Metric Realignment: Discard ROC-AUC as primary metric; adopt Precision-Recall AUC (PR-AUC / Average Precision) and evaluate F_beta score at operational decision thresholds.\n"
            "2. Temporal Validation Split: Random splitting leaks temporal trends; use strict Out-Of-Time (OOT) validation (train on Months 1-6, evaluate on Month 7).\n"
            "3. Feature Auditing: Restrict features strictly to telemetry generated prior to the start of the prediction window."
        ),
        deterministic_constraints={
            "required_sections": ["### Target Leakage and Preprocessing Contamination", "### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)", "### Rigorous Evaluation Protocol Recommendation"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["accuracy is fine", "auc proves model is good"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies post-churn survey target leakage, scaler pre-split leakage, explains why high TN inflates ROC-AUC on 1% imbalanced data, and prescribes PR-AUC with temporal split validation.",
            "completeness": "Covers leakage analysis, mathematical metric critique, and concrete remediation protocol.",
            "coherence": "Structured statistical learning critique.",
            "relevance": "Direct focus on empirical machine learning methodology."
        },
        constraints_and_assumptions="Assume standard binary classification evaluation theory.",
        complexity_rationale="Moderate complexity (Level 2): Applied machine learning critique synthesizing data leakage mechanisms with statistical metric failure modes under severe class imbalance.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=37,
        domain="Analysis & Critique",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Cloud Security Architecture Critique: Over-Permissioned AWS IAM Wildcard Policies",
        prompt="Critique the provided AWS IAM Policy attached to an automated CI/CD deployment role. Identify violations of the Principle of Least Privilege, evaluate privilege escalation vectors (`iam:PassRole`, `sts:AssumeRole`), and draft a hardened, least-privilege IAM policy document in valid JSON.",
        input_material=(
            "```json\n"
            "{\n"
            "  \"Version\": \"2012-10-17\",\n"
            "  \"Statement\": [\n"
            "    {\n"
            "      \"Sid\": \"AllowDeploymentActions\",\n"
            "      \"Effect\": \"Allow\",\n"
            "      \"Action\": [\n"
            "        \"s3:*\",\n"
            "        \"lambda:*\",\n"
            "        \"iam:PassRole\"\n"
            "      ],\n"
            "      \"Resource\": \"*\"\n"
            "    }\n"
            "  ]\n"
            "}\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### IAM Privilege Escalation Critique', '### Blast Radius Assessment', and '### Hardened IAM Policy JSON'.",
        reference_answer=(
            "### IAM Privilege Escalation Critique\n"
            "1. Unrestricted `iam:PassRole` on Resource `*`: This is a critical privilege escalation vector. An attacker or compromised CI/CD pipeline script can pass ANY high-privilege IAM role (including full `AdministratorAccess`) to a new Lambda function, and then invoke the Lambda function to execute arbitrary commands with full AWS root-equivalent administrative permissions.\n"
            "2. Wildcard Actions (`s3:*`, `lambda:*`): Grants destructive administrative privileges, including deleting all S3 buckets, purging customer backups, deleting KMS encryption keys, and disabling security logging.\n"
            "3. Global Resource Wildcard (`Resource: *`): Removes all boundary scoping, allowing the CI/CD job to tamper with infrastructure outside its designated project or environment.\n\n"
            "### Blast Radius Assessment\n"
            "If CI/CD credentials (e.g. GitHub Actions runner token) leak, the blast radius is total AWS account compromise. The attacker can exfiltrate all company S3 data and elevate themselves to permanent account superadmin via Lambda role assumption.\n\n"
            "### Hardened IAM Policy JSON\n"
            "```json\n"
            "{\n"
            "  \"Version\": \"2012-10-17\",\n"
            "  \"Statement\": [\n"
            "    {\n"
            "      \"Sid\": \"ScopedS3Deployment\",\n"
            "      \"Effect\": \"Allow\",\n"
            "      \"Action\": [\n"
            "        \"s3:PutObject\",\n"
            "        \"s3:GetObject\",\n"
            "        \"s3:ListBucket\"\n"
            "      ],\n"
            "      \"Resource\": [\n"
            "        \"arn:aws:s3:::prod-app-assets-bucket\",\n"
            "        \"arn:aws:s3:::prod-app-assets-bucket/*\"\n"
            "      ]\n"
            "    },\n"
            "    {\n"
            "      \"Sid\": \"ScopedLambdaUpdate\",\n"
            "      \"Effect\": \"Allow\",\n"
            "      \"Action\": [\n"
            "        \"lambda:UpdateFunctionCode\",\n"
            "        \"lambda:UpdateFunctionConfiguration\"\n"
            "      ],\n"
            "      \"Resource\": \"arn:aws:lambda:us-east-1:123456789012:function:prod-order-service\"\n"
            "    },\n"
            "    {\n"
            "      \"Sid\": \"ConstrainedPassRole\",\n"
            "      \"Effect\": \"Allow\",\n"
            "      \"Action\": \"iam:PassRole\",\n"
            "      \"Resource\": \"arn:aws:iam::123456789012:role/prod-order-service-execution-role\",\n"
            "      \"Condition\": {\n"
            "        \"StringEquals\": {\n"
            "          \"iam:PassedToService\": \"lambda.amazonaws.com\"\n"
            "        }\n"
            "      }\n"
            "    }\n"
            "  ]\n"
            "}\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### IAM Privilege Escalation Critique", "### Blast Radius Assessment", "### Hardened IAM Policy JSON"],
            "max_words": 750,
            "min_words": 150,
            "forbidden_terms": ["wildcards are safe", "developer convenience"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies iam:PassRole wildcard privilege escalation, explains Lambda role assumption exploit, scopes down S3/Lambda actions, and restricts PassRole with `iam:PassedToService` condition in valid JSON.",
            "completeness": "Covers vulnerability diagnosis, blast radius, and syntactically valid JSON policy.",
            "coherence": "Structured cloud security assessment conforming to CIS AWS Foundations Benchmark.",
            "relevance": "Direct focus on AWS IAM security architecture."
        },
        constraints_and_assumptions="Assume standard AWS IAM policy syntax.",
        complexity_rationale="Moderate complexity (Level 2): Cloud security architecture critique analyzing privilege escalation primitives and least-privilege policy engineering.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=58,
        domain="Analysis & Critique",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Containerized JVM Memory Architecture Critique: OOMKilled Container Failure",
        prompt="Perform a forensic diagnostic critique of a Java microservice repeatedly terminated by the Linux Out-Of-Memory Killer (`Exit Code 137 / OOMKilled`) in a Kubernetes cluster. Critique the interaction between JVM Heap (`-Xmx`), Non-Heap memory (Metaspace, Thread stacks, Direct ByteBuffers, JVM C++ internals), and the Linux Cgroup memory limits.",
        input_material=(
            "Cluster and Pod Configuration:\n"
            "- Kubernetes Pod spec: `resources.limits.memory: '4Gi'`\n"
            "- JVM startup flags: `-Xms3500m -Xmx3500m -XX:+UseG1GC`\n"
            "- Runtime metrics before termination:\n"
            "  * Heap utilization: 2.1 GB used (out of 3.5 GB allocated max heap)\n"
            "  * Active worker threads: 450 threads (`-Xss1m` default thread stack size)\n"
            "  * Metaspace: 180 MB\n"
            "  * Netty off-heap DirectByteBuffers: 500 MB\n"
            "  * Linux cgroup memory usage: 4,294,967,296 bytes (4.00 GiB)\n"
            "  * Kubernetes event: `OOMKilled: The container was terminated by Linux kernel OOM killer`."
        ),
        expected_output_format="Markdown document with sections: '### Forensic Memory Accounting', '### Root Cause Analysis', and '### Remediated JVM Container Configuration'.",
        reference_answer=(
            "### Forensic Memory Accounting\n"
            "Total JVM process RSS memory is the sum of Heap and all Non-Heap regions:\n"
            "$$\\text{Total Memory} = \\text{Heap} + \\text{Thread Stacks} + \\text{Metaspace} + \\text{Direct Off-Heap} + \\text{JVM Internals (CodeCache, GC)}$$\n"
            "1. Committed Heap: `-Xms3500m` pre-commits 3,500 MiB immediately upon boot.\n"
            "2. Thread Stacks: 450 threads * 1 MiB (`-Xss`) = 450 MiB.\n"
            "3. Metaspace: 180 MiB.\n"
            "4. Netty Direct ByteBuffers: 500 MiB.\n"
            "5. Total Required Memory = 3,500 + 450 + 180 + 500 = 4,630 MiB (~4.52 GiB).\n\n"
            "### Root Cause Analysis\n"
            "The Kubernetes container memory ceiling is strictly enforced by the Linux kernel Cgroup controller at 4.0 GiB (4,096 MiB). Developers mistakenly assumed that setting `-Xmx3500m` on a 4 GiB container left 596 MiB of headroom. However, off-heap buffers (500 MiB) and 450 thread stacks (450 MiB) alone push total RSS to 4.52 GiB. As soon as the JVM touches committed memory exceeding 4,096 MiB, the Linux kernel invokes the OOM killer (`kill_process`) and sends SIGKILL (exit code 137). Notice that Heap was only 2.1 GB used—the process was killed for exceeding Cgroup limits off-heap, not for a Java `OutOfMemoryError`!\n\n"
            "### Remediated JVM Container Configuration\n"
            "1. Allocate 25-30% buffer for off-heap allocations: Set `-Xmx2500m` (leaving ~1.5 GiB for non-heap).\n"
            "2. Enable Cgroup awareness: Use `-XX:+UseContainerSupport -XX:MaxRAMPercentage=65.0`.\n"
            "3. Bound Thread Stack and Direct Memory:\n"
            "   `-Xss512k -XX:MaxDirectMemorySize=512m`\n"
            "4. Total Memory Budget: 2,500 MiB (Heap) + 225 MiB (450*512k Stacks) + 200 MiB (Metaspace) + 512 MiB (Direct) = ~3,437 MiB, operating comfortably within the 4,096 MiB Cgroup limit."
        ),
        deterministic_constraints={
            "required_sections": ["### Forensic Memory Accounting", "### Root Cause Analysis", "### Remediated JVM Container Configuration"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["increase container to 32GB", "pure coincidence"],
        },
        rubric_criteria={
            "correctness": "Accurately calculates total memory demand (3500 + 450 + 180 + 500 = 4630 MiB), explains Cgroup SIGKILL 137 vs Java heap OutOfMemoryError distinction, and provides valid JVM container configuration with MaxRAMPercentage or bounded heap.",
            "completeness": "Covers exact memory arithmetic, forensic root cause, and concrete configuration remedy.",
            "coherence": "Structured systems diagnostics.",
            "relevance": "Direct focus on JVM internals and Linux Cgroups."
        },
        constraints_and_assumptions="Assume standard 64-bit Linux kernel Cgroups v1/v2 and OpenJDK 17.",
        complexity_rationale="Moderate complexity (Level 2): Systems performance triage evaluating operating system kernel cgroups, JVM memory architecture, and container execution lifecycles.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 12: Analysis & Critique - High Complexity (Level 3)
    # Calibration: Tasks 38, 39, 40 | Held-Out: Tasks 59, 60
    # =========================================================================

    tasks.append(create_task(
        task_index=38,
        domain="Analysis & Critique",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Distributed Consensus Failure Critique: Multi-Paxos Master Lease Expiration Under Partition",
        prompt="Critique a distributed key-value storage engine implementation that utilizes Multi-Paxos with master leases for low-latency read optimization. Analyze a critical safety violation where clock drift and asymmetric network partitions cause two nodes to believe they hold a valid master lease simultaneously. Formulate a rigorous proof demonstrating how linearizability is violated, and propose a provably safe lease renewal and read-index protocol.",
        input_material=(
            "Cluster Protocol Specification:\n"
            "- Multi-Paxos with Master Lease: The elected leader L1 acquires a 5-second lease by achieving consensus from a majority of nodes at time t0 (local clock). L1 serves local reads without running Paxos rounds during [t0, t0 + 5s].\n"
            "- Network Topology: 5 nodes (L1, N2, N3, N4, N5). Quorum size = 3.\n"
            "- Failure Event:\n"
            "  * At t=0, L1 renews lease until t=5.0s on L1's local clock. Majority nodes (N2, N3) acknowledge lease grant until their local clock t=5.0s.\n"
            "  * At t=2.0s, network partitions L1 from all other nodes. L1 experiences severe clock drift (local oscillator slows down or NTP step adjustment occurs, so L1's clock reads t=3.5s when physical time is t=6.5s).\n"
            "  * Meanwhile, N2, N3, N4 time out at physical time t=5.1s, elect N2 as new leader, grant N2 a new lease, and N2 commits write X = 'v2'.\n"
            "  * At physical time t=6.5s, a client queries L1 for key X."
        ),
        expected_output_format="Markdown document with sections: '### Protocol Safety Failure Breakdown', '### Linearizability Violation Proof', and '### Safe Lease Mechanics and Read-Index Protocol'.",
        reference_answer=(
            "### Protocol Safety Failure Breakdown\n"
            "The catastrophic protocol failure arises from assuming that local physical clocks can substitute for consensus without bounded drift guarantees:\n"
            "1. Dual Master State (Split-Lease): Due to clock drift, L1's local clock at physical time t=6.5s reads t=3.5s. L1 believes its 5-second lease is still valid ($3.5s < 5.0s$). Meanwhile, surviving nodes N2-N5 have legitimately advanced past t=5.0s on their clocks, expired L1's lease, formed a majority quorum, elected N2, and granted N2 a new master lease.\n"
            "2. Asymmetric Information: Two leaders (L1 and N2) believe they hold exclusive read leases simultaneously.\n\n"
            "### Linearizability Violation Proof\n"
            "Linearizability requires that if operation $B$ starts after operation $A$ completes in real physical time, $B$ must observe the state resulting from $A$ (or later):\n"
            "- At physical time t=5.5s, Client 1 writes $X = 'v2'$ through new leader N2. N2 achieves consensus across N2, N3, N4 and acknowledges commit to Client 1 ($A$ completes).\n"
            "- At physical time t=6.5s, Client 2 reads $X$ from L1. Because L1 believes its local lease is valid, it serves the read locally from memory and returns stale value $X = 'v1'$ ($B$ starts after $A$ finishes, but returns state prior to $A$).\n"
            "This directly violates linearizability (stale read anomaly) and breaks external consistency.\n\n"
            "### Safe Lease Mechanics and Read-Index Protocol\n"
            "1. TrueTime / Monotonic Clock Drift Bounding: If using physical leases, lease expiration must incorporate the maximum clock drift rate $\\epsilon$: Leader's lease duration is calculated as $T_{lease} \\cdot (1 - \\epsilon)$, while followers grant for $T_{lease} \\cdot (1 + \\epsilon)$. Furthermore, leases must query monotonic clocks (`CLOCK_MONOTONIC_RAW`) to prevent NTP step adjustments.\n"
            "2. Read-Index Protocol (Alternative with Zero Clock Assumptions): Eliminate master leases. When a leader receives a read, it records its current commit index (`read_index`), sends a fast heartbeat to a majority quorum to confirm it is still the legitimate leader, waits for its state machine to apply up to `read_index`, and then returns the read. This achieves strictly linearizable reads without relying on physical clock synchrony."
        ),
        deterministic_constraints={
            "required_sections": ["### Protocol Safety Failure Breakdown", "### Linearizability Violation Proof", "### Safe Lease Mechanics and Read-Index Protocol"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["trivial problem", "clocks never drift"],
        },
        rubric_criteria={
            "correctness": "Accurately details dual master state arising from clock drift/partition, constructs formal real-time linearizability violation proof (Client 2 reads stale v1 after Client 1 committed v2), and specifies drift-bounded leases or Raft/Paxos Read-Index protocol.",
            "completeness": "Covers protocol breakdown, formal proof, and robust consensus remediation.",
            "coherence": "Rigorous distributed systems theory conforming to Lamport and Spanner literature.",
            "relevance": "Strict focus on consensus safety and linearizability."
        },
        constraints_and_assumptions="Assume asynchronous network model with non-synchronized physical clocks.",
        complexity_rationale="High complexity (Level 3): Formal distributed consensus critique requiring linearizability violation proof under concurrent clock drift and network partition anomalies.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=39,
        domain="Analysis & Critique",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Cryptographic Protocol Flaw Critique: Bleichenbacher RSA PKCS#1 v1.5 Padding Oracle",
        prompt="Perform a deep cryptographic audit of an SSL/TLS server implementation that utilizes RSA decryption with PKCS#1 v1.5 padding. Critique the server's error response handling, explain the mathematical foundation of Bleichenbacher's Million Message Attack (chosen ciphertext attack), and prescribe the exact constant-time countermeasures required by RFC 5246 and modern TLS 1.3 standards.",
        input_material=(
            "Server Decryption Routine:\n"
            "```python\n"
            "def decrypt_pre_master_secret(ciphertext, private_key):\n"
            "    plaintext = rsa_raw_decrypt(ciphertext, private_key)\n"
            "    # Check PKCS#1 v1.5 padding: starts with 0x00 0x02\n"
            "    if plaintext[0] != 0x00 or plaintext[1] != 0x02:\n"
            "        return send_error_response('ERR_INVALID_PKCS_PADDING')\n"
            "    # Find 0x00 delimiter\n"
            "    sep_idx = plaintext.find(b'\\x00', 2)\n"
            "    if sep_idx == -1:\n"
            "        return send_error_response('ERR_INVALID_FORMAT')\n"
            "    pre_master_secret = plaintext[sep_idx + 1:]\n"
            "    if len(pre_master_secret) != 48:\n"
            "        return send_error_response('ERR_BAD_LENGTH')\n"
            "    return compute_master_secret(pre_master_secret)\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Padding Oracle Vulnerability Mechanism', '### Bleichenbacher Mathematical Attack Walkthrough', and '### Constant-Time Defense and Protocol Deprecation'.",
        reference_answer=(
            "### Padding Oracle Vulnerability Mechanism\n"
            "The implementation provides an active chosen-ciphertext padding oracle. By returning distinct error messages (`ERR_INVALID_PKCS_PADDING`, `ERR_INVALID_FORMAT`, `ERR_BAD_LENGTH`) or exhibiting observable timing discrepancies during validation, the server informs an external adversary whether an arbitrarily chosen ciphertext decrypts to a plaintext conforming to the PKCS#1 v1.5 structure ($0x00 || 0x02 || PS || 0x00$).\n\n"
            "### Bleichenbacher Mathematical Attack Walkthrough\n"
            "Let RSA public key be $(e, n)$ with $k$-byte modulus. A plaintext $m$ is 'PKCS conforming' if $2 B \\le m < 3 B$, where $B = 2^{8(k-2)}$.\n"
            "1. Multiplicative Homomorphism: The attacker intercepts target ciphertext $c = m^e \\pmod n$.\n"
            "2. Ciphertext Blinding: The attacker picks candidate integers $s$ and computes $c' = c \\cdot s^e \\pmod n = (m \\cdot s)^e \\pmod n$.\n"
            "3. Query Oracle: The attacker submits $c'$ to the server. If the server does not return `ERR_INVALID_PKCS_PADDING`, the attacker learns that $(m \\cdot s) \\pmod n$ lies within $[2B, 3B - 1]$.\n"
            "4. Interval Narrowing: By iteratively searching for values of $s_i$ and intersecting the resulting arithmetic intervals, the attacker reduces the solution space for $m$ until a single value remains, completely decrypting the session's Pre-Master Secret without ever recovering the private key.\n\n"
            "### Constant-Time Defense and Protocol Deprecation\n"
            "1. RFC 5246 Defensive Decryption: If padding verification fails, do NOT emit an error. Generate 48 random bytes deterministically, proceed with pseudo-master secret computation, and let the handshake fail later during the `Finished` message verification in constant time.\n"
            "2. Constant-Time Execution: Ensure that every check (padding bytes, delimiter search, length check) executes in strictly constant time without data-dependent branches or memory lookup patterns (mitigating Marvin / ROBOT attacks).\n"
            "3. Protocol Deprecation: Completely eliminate static RSA key exchange. Enforce Ephemeral Diffie-Hellman (ECDHE) with forward secrecy, as mandated in TLS 1.3 (RFC 8446)."
        ),
        deterministic_constraints={
            "required_sections": ["### Padding Oracle Vulnerability Mechanism", "### Bleichenbacher Mathematical Attack Walkthrough", "### Constant-Time Defense and Protocol Deprecation"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["unbreakable", "simple patch"],
        },
        rubric_criteria={
            "correctness": "Accurately details Bleichenbacher chosen-ciphertext padding oracle mechanics, formalizes interval narrowing [2B, 3B-1], explains RFC 5246 constant-time fake random secret generation, and prescribes ECDHE/TLS 1.3 transition.",
            "completeness": "Covers error leakage, algebraic attack formulation, constant-time software defense, and modern protocol standards.",
            "coherence": "Rigorous cryptographic security analysis.",
            "relevance": "Strict focus on public-key cryptanalysis and side-channel mitigation."
        },
        constraints_and_assumptions="Assume standard 2048-bit RSA encryption under PKCS#1 v1.5.",
        complexity_rationale="High complexity (Level 3): Advanced cryptographic analysis requiring mathematical understanding of RSA homomorphic blinding attacks and constant-time side-channel defense engineering.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=40,
        domain="Analysis & Critique",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Empirical AI Research Methodology Critique: Confounded Benchmarks and Baseline Controls",
        prompt="Perform a peer-review methodology critique of a preprint claiming that a novel multi-agent prompting architecture achieves a '42% performance breakthrough' over single-agent models. Critique the experimental design for confounded variables (varying prompt token budgets, heterogeneous temperature settings, selective benchmark reporting, lack of statistical significance tests), and formulate a scientifically rigorous experimental control protocol.",
        input_material=(
            "Preprint Abstract & Experimental Section:\n"
            "- Claim: 'Multi-Agent HiveMind (MAHM) achieves 88.4% on GSM8K, outperforming single-agent GPT-4 (62.2%) by 42% relative improvement.'\n"
            "- Single-Agent Setup: Model queried once with zero-shot prompt: 'Solve this problem: {problem}'. Temperature = 0.0. Max tokens = 256. (Total tokens used per problem: 180).\n"
            "- Multi-Agent Setup: 5 specialized agents (Planner, Decomposer, Solver, Verifier, Judge) engage in 4 iterative deliberation rounds. Verifier tests Python code up to 5 times. Temperature = 0.7. (Total tokens used per problem: 4,200).\n"
            "- Statistical Reporting: Results reported from a single evaluation run over an arbitrary 100-sample subset of GSM8K. No standard deviation, confidence intervals, or p-values reported."
        ),
        expected_output_format="Markdown document with sections: '### Fatal Methodological Confounders', '### Compute and Information Disparity Analysis', and '### Rigorous Experimental Control Protocol'.",
        reference_answer=(
            "### Fatal Methodological Confounders\n"
            "1. Confounded Inference Compute Budget: The comparison is fundamentally invalid. The single-agent baseline used 180 tokens; the multi-agent framework consumed 4,200 tokens (a 23.3x compute disparity!). The observed gain is likely attributable entirely to test-time compute scaling (Chain-of-Thought search, iterative sampling) rather than agentic 'collaboration'.\n"
            "2. Tool and Grounding Asymmetry: The multi-agent pipeline includes a Python code execution verifier with 5 retry attempts. The single-agent baseline was deprived of code execution and forced into pure mental arithmetic. Comparing a code-interpreter pipeline to a zero-shot text model conflates tool usage with architecture.\n"
            "3. Prompt and Search Asymmetry: Single-agent was tested zero-shot without Chain-of-Thought (CoT), whereas multi-agent used multi-turn decomposed reasoning. A single agent with CoT and Majority Voting (Self-Consistency @ N=23) would likely match or exceed the multi-agent score at identical compute cost.\n\n"
            "### Compute and Information Disparity Analysis\n"
            r"- Sample Size Bias: Evaluating on an arbitrary 100-problem subset rather than the full 1,319 GSM8K test set introduces severe selection variance ($\pm 9.8\%$ margin of error at $95\%$ confidence)." + "\n"
            "- Zero Statistical Rigor: Reporting a single deterministic run without bootstrap confidence intervals or paired statistical significance testing ($p < 0.05$) renders the reported delta scientifically meaningless.\n\n"
            "### Rigorous Experimental Control Protocol\n"
            "1. Iso-Compute Normalization: Benchmark the multi-agent architecture against single-agent baselines matching equal total token budgets and equal LLM forward passes (e.g. Single-Agent CoT with Self-Consistency @ K samples, Best-of-N search).\n"
            "2. Iso-Tool Normalization: Provide both baseline and multi-agent pipelines with identical tool interfaces (e.g., Python REPL access).\n"
            "3. Comprehensive Benchmarking: Run on the full test sets across diverse domains (GSM8K, MATH, HumanEval).\n"
            "4. Statistical Significance: Execute across 5 distinct random seeds; report mean, standard deviation, and paired Wilcoxon signed-rank tests with $p < 0.01$ significance thresholds."
        ),
        deterministic_constraints={
            "required_sections": ["### Fatal Methodological Confounders", "### Compute and Information Disparity Analysis", "### Rigorous Experimental Control Protocol"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["great paper", "groundbreaking result"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies inference compute disparity (23x token difference), tool asymmetry (Python execution vs mental arithmetic), zero-shot vs CoT/Self-Consistency confounding, small sample variance, and specifies iso-compute/iso-tool controls with statistical significance testing.",
            "completeness": "Covers all confounding variables, compute discrepancies, statistical reporting flaws, and formal protocol design.",
            "coherence": "Structured academic peer-review critique conforming to top-tier AI conference standards (NeurIPS, ICML).",
            "relevance": "Strict focus on empirical research methodology."
        },
        constraints_and_assumptions="Assume standard empirical evaluation practices in generative AI and natural language processing.",
        complexity_rationale="High complexity (Level 3): Formal scientific critique evaluating experimental control rigor, test-time compute confounding, and statistical validity in multi-agent systems.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=59,
        domain="Analysis & Critique",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Linux Kernel eBPF Network Filter Safety and Verifier Rejection Critique",
        prompt="Critique the provided Linux Extended Berkeley Packet Filter (eBPF) C kernel program intended for high-speed XDP network packet inspection. Analyze why the kernel eBPF verifier rejects this program with safety violations (`R2 invalid mem access 'inv'`, unbounded loop detection, and pointer arithmetic out of packet bounds), and rewrite the program into a fully verified, safe eBPF XDP filter.",
        input_material=(
            "```c\n"
            "#include <linux/bpf.h>\n"
            "#include <bpf/bpf_helpers.h>\n"
            "#include <linux/if_ethernet.h>\n"
            "#include <linux/ip.h>\n"
            "\n"
            "SEC(\"xdp\")\n"
            "int filter_packets(struct xdp_md *ctx) {\n"
            "    void *data = (void *)(long)ctx->data;\n"
            "    void *data_end = (void *)(long)ctx->data_end;\n"
            "    struct ethhdr *eth = data;\n"
            "    \n"
            "    // Read IP header directly without boundary check\n"
            "    struct iphdr *ip = data + sizeof(struct ethhdr);\n"
            "    \n"
            "    if (ip->protocol == IPPROTO_TCP) {\n"
            "        // Search for payload marker using unbounded loop\n"
            "        char *payload = (char *)(ip + 1);\n"
            "        for (int i = 0; i < ctx->data_meta; i++) {\n"
            "            if (payload[i] == 'X') return XDP_DROP;\n"
            "        }\n"
            "    }\n"
            "    return XDP_PASS;\n"
            "}\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Kernel Verifier Failure Diagnosis', '### Memory Safety Invariant Violations', and '### Remediated Production eBPF C Code'.",
        reference_answer=(
            "### Kernel Verifier Failure Diagnosis\n"
            "The eBPF static kernel verifier performs symbolic abstract interpretation and rejects this code with three fatal errors:\n"
            "1. Unchecked Direct Memory Access: The program casts `data + sizeof(struct ethhdr)` to `struct iphdr` and reads `ip->protocol` without verifying that `(void *)(ip + 1) <= data_end`. In variable-length or truncated Ethernet frames (e.g. runt packets < 34 bytes), this read dereferences memory beyond the physical packet buffer, risking kernel panic.\n"
            "2. Unbounded Dynamic Loop: The loop bound `ctx->data_meta` is a runtime register value (`inv`), not a compile-time constant. The verifier cannot prove loop termination or bound the instruction count, triggering immediate loop rejection.\n"
            "3. Out-of-Bounds Payload Dereference: Inside the loop, `payload[i]` is accessed without verifying `payload + i + 1 <= data_end` on each step, violating the strict pointer bounds checking mandated by the kernel.\n\n"
            "### Memory Safety Invariant Violations\n"
            "In eBPF, every memory dereference from packet registers (`PTR_TO_PACKET`) must be preceded by an explicit guard condition comparing the upper pointer address against `PTR_TO_PACKET_END`. Failure to do so invalidates the safety invariant: the verifier terminates symbolic execution and refuses to load the bytecode into the kernel.\n\n"
            "### Remediated Production eBPF C Code\n"
            "```c\n"
            "#include <linux/bpf.h>\n"
            "#include <bpf/bpf_helpers.h>\n"
            "#include <linux/if_ethernet.h>\n"
            "#include <linux/ip.h>\n"
            "\n"
            "#define MAX_SCAN_BYTES 64\n"
            "\n"
            "SEC(\"xdp\")\n"
            "int filter_packets(struct xdp_md *ctx) {\n"
            "    void *data = (void *)(long)ctx->data;\n"
            "    void *data_end = (void *)(long)ctx->data_end;\n"
            "    \n"
            "    // 1. Strict Ethernet header boundary check\n"
            "    struct ethhdr *eth = data;\n"
            "    if ((void *)(eth + 1) > data_end)\n"
            "        return XDP_PASS;\n"
            "    \n"
            "    // 2. Strict IPv4 header boundary check\n"
            "    struct iphdr *ip = (void *)(eth + 1);\n"
            "    if ((void *)(ip + 1) > data_end)\n"
            "        return XDP_PASS;\n"
            "    \n"
            "    if (ip->protocol == IPPROTO_TCP) {\n"
            "        char *payload = (char *)(ip + 1);\n"
            "        // 3. Constant bounded loop with per-byte boundary enforcement\n"
            "        #pragma unroll\n"
            "        for (int i = 0; i < MAX_SCAN_BYTES; i++) {\n"
            "            if ((void *)(payload + i + 1) > data_end)\n"
            "                break;\n"
            "            if (payload[i] == 'X')\n"
            "                return XDP_DROP;\n"
            "        }\n"
            "    }\n"
            "    return XDP_PASS;\n"
            "}\n"
            "char _license[] SEC(\"license\") = \"GPL\";\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Kernel Verifier Failure Diagnosis", "### Memory Safety Invariant Violations", "### Remediated Production eBPF C Code"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["disable verifier", "ignore warnings"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies lack of eth/ip data_end bounds checking, unbounded loop on runtime ctx->data_meta, and unchecked payload index, providing valid C code with `(void *)(hdr + 1) > data_end` guards and bounded loop.",
            "completeness": "Covers all three verifier rejection causes, explains abstract interpretation memory model, and writes complete valid eBPF C program.",
            "coherence": "Rigorous operating system kernel engineering prose.",
            "relevance": "Strict focus on eBPF/XDP kernel safety mechanisms."
        },
        constraints_and_assumptions="Assume modern Linux kernel (5.10+) eBPF verifier rules.",
        complexity_rationale="High complexity (Level 3): Operating systems kernel internals requiring deep understanding of the Linux eBPF symbolic execution verifier, packet register boundaries, and memory safety invariants.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=60,
        domain="Analysis & Critique",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Microarchitectural Side-Channel Critique: Branch Target Injection (Spectre v2) in Multi-Tenant Hypervisors",
        prompt="Perform a deep security architecture critique of a multi-tenant hypervisor running on modern speculative out-of-order execution processors. Analyze how Branch Target Injection (Spectre Variant 2 / CVE-2017-5715) allows a malicious guest VM to poison the Branch Target Buffer (BTB) or Indirect Branch Predictor Array (IBPB/IBRS), speculate across hypervisor privilege boundaries, and exfiltrate tenant memory through cache side-channels (Flush+Reload). Formulate hardware and microcode mitigation strategies.",
        input_material=(
            "Hypervisor Architecture Landscape:\n"
            "- Infrastructure: Multi-tenant cloud hypervisor sharing physical CPU cores across untrusted customer VMs.\n"
            "- Mechanism: VM-Exit switches context from Guest Non-Root to Host Root mode.\n"
            "- Telemetry & Threat: A malicious guest VM executes high-frequency indirect branch calls (`call *%rax`) at addresses colliding with hypervisor kernel indirect branch addresses. During subsequent VM-Exit transitions, the CPU speculative branch predictor mispredicts indirect calls to speculative gadget locations in the hypervisor space, transiently loading host secrets and encoding them into the L1D cache before architecturally rolling back."
        ),
        expected_output_format="Markdown document with sections: '### Microarchitectural Vulnerability Breakdown', '### Speculative Gadget and Cache Exfiltration Mechanics', and '### Hardware and Microcode Mitigation Architecture'.",
        reference_answer=(
            "### Microarchitectural Vulnerability Breakdown\n"
            "Branch Target Injection (Spectre Variant 2) exploits indirect branch predictors (Branch Target Buffer - BTB):\n"
            "1. Predictor Sharing Across Privilege Domains: To maximize IPC throughput, modern CPU cores do not tag BTB entries with address space identifiers (ASID / PCID) or privilege levels (Ring 3 vs Ring 0 vs VMX root). An indirect jump target learned in guest non-root mode remains cached in the predictor across VM-Exit transitions.\n"
            "2. Branch Target Poisoning: The malicious guest executes indirect branches matching the lower virtual address bits of critical indirect call sites in the hypervisor. When the hypervisor subsequently executes an indirect branch upon VM-Exit, the CPU speculatively branches to a target address controlled by the guest before the actual target register is fetched from memory.\n\n"
            "### Speculative Gadget and Cache Exfiltration Mechanics\n"
            "1. Transient Gadget Execution: The CPU speculatively executes instructions at the poisoned address: `movzbq (%rsi, %rdi), %rax; shlq $12, %rax; movq (%rbx, %rax), %rax`. Even though the CPU eventually detects the misprediction and squashes architectural register states, the transient memory accesses have already pulled cache lines of array `rbx` into the CPU L1/L2 cache hierarchy based on the secret byte value in `rax`.\n"
            "2. Cache Side-Channel (Flush+Reload): After the architectural rollback, the attacker measures the memory read latency across 256 cache lines of `rbx` using `rdtsc`. The single cache line that loads in < 50 cycles (cache hit) reveals the secret byte value with 100% fidelity.\n\n"
            "### Hardware and Microcode Mitigation Architecture\n"
            "1. Indirect Branch Restricted Speculation (IBRS / Enhanced IBRS): Restricts speculation of indirect branches so that branches executed at a lower privilege level or prior VMX guest modes cannot control speculation in higher privilege modes (Host Root).\n"
            "2. Indirect Branch Predictor Barrier (IBPB): Command issued via MSR (`IA32_PRED_CMD`) during every VM-Exit and context switch between different tenant vCPUs, flushing indirect branch predictor state.\n"
            "3. Retpoline (Return Trampoline): Software compiler mitigation replacing indirect calls (`call *%rax`) with a function call pushing a return address, followed by a pause loop and return instruction (`ret`), trapping speculative execution in an infinite pause loop until the target is resolved."
        ),
        deterministic_constraints={
            "required_sections": ["### Microarchitectural Vulnerability Breakdown", "### Speculative Gadget and Cache Exfiltration Mechanics", "### Hardware and Microcode Mitigation Architecture"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["software bug only", "patch with antivirus"],
        },
        rubric_criteria={
            "correctness": "Accurately details BTB aliasing across privilege domains, explains speculative execution of disclosure gadgets, details Flush+Reload cache timing channel exfiltration, and specifies IBRS, IBPB MSR flushes, and Retpoline mitigations.",
            "completeness": "Covers hardware microarchitecture, transient execution, cache side-channel physics, and multi-layered mitigation.",
            "coherence": "Flawless hardware security research prose conforming to USENIX Security and IEEE S&P standards.",
            "relevance": "Strict focus on microarchitectural side-channels."
        },
        constraints_and_assumptions="Assume x86_64 speculative out-of-order execution microarchitecture.",
        complexity_rationale="High complexity (Level 3): Deep hardware security critique evaluating microarchitectural transient execution attacks, branch prediction pipelines, and hardware/microcode hypervisor defenses.",
        human_verification_flag=False,
    ))

    return tasks
