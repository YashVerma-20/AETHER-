"""Structured Extraction benchmark tasks (N=15: 10 Calibration, 5 Held-Out)."""

from typing import List
from scripts.catalog_data.common import BenchmarkTask, create_task

def get_structured_extraction_tasks() -> List[BenchmarkTask]:
    tasks: List[BenchmarkTask] = []

    # =========================================================================
    # CELL 7: Structured Extraction - Low Complexity (Level 1)
    # Calibration: Tasks 21, 22, 23 | Held-Out: Tasks 51, 52
    # =========================================================================

    tasks.append(create_task(
        task_index=21,
        domain="Structured Extraction",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Server Configuration Parameter Extraction to Canonical JSON",
        prompt="Parse the provided heterogeneous server configuration snippet (combining messy INI and properties syntax) and extract all valid configuration keys and values into a strictly compliant, valid JSON document. Cast port numbers and timeouts to integers, flags to booleans, and sanitize hostnames.",
        input_material=(
            "# Database connection settings\n"
            "db.host = 'postgres.internal.net'\n"
            "db.port = 5432\n"
            "db.pool_max = 20\n"
            "db.ssl_enabled = true\n"
            "\n"
            "[cache]\n"
            "redis_url = redis://10.0.4.12:6379\n"
            "ttl_seconds = 3600\n"
            "cluster_mode = false\n"
            "debug = off"
        ),
        expected_output_format="Valid JSON object matching keys: 'database' (host, port, pool_max, ssl_enabled) and 'cache' (redis_url, ttl_seconds, cluster_mode, debug).",
        reference_answer=(
            "{\n"
            "  \"database\": {\n"
            "    \"host\": \"postgres.internal.net\",\n"
            "    \"port\": 5432,\n"
            "    \"pool_max\": 20,\n"
            "    \"ssl_enabled\": true\n"
            "  },\n"
            "  \"cache\": {\n"
            "    \"redis_url\": \"redis://10.0.4.12:6379\",\n"
            "    \"ttl_seconds\": 3600,\n"
            "    \"cluster_mode\": false,\n"
            "    \"debug\": false\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 200,
            "min_words": 15,
            "required_keywords": ["database", "cache", "postgres.internal.net", "5432"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all 8 key-value pairs with exact data types (integers 5432, 20, 3600; booleans true, false; strings postgres.internal.net, redis://...).",
            "completeness": "Captures all keys from both sections without omission.",
            "coherence": "Flawless JSON structure with clean nesting.",
            "relevance": "Strictly outputs valid JSON without markdown conversational wrapping."
        },
        constraints_and_assumptions="Interpret 'debug = off' as boolean false.",
        complexity_rationale="Low complexity (Level 1): Direct structured key-value parsing and schema normalization into JSON.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=22,
        domain="Structured Extraction",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Web Server Access Log Stream to Structured Event Record",
        prompt="Extract structured telemetry from the provided raw Nginx access log string into a single valid JSON record. Extract the client IP, ISO-8601 UTC timestamp, HTTP request method, requested URI path, HTTP protocol version, HTTP status code (integer), response body byte size (integer), upstream response time in seconds (float), and user agent string.",
        input_material=(
            "198.51.100.42 - - [04/Nov/2026:14:28:19 +0000] \"POST /api/v2/checkout HTTP/1.1\" 201 482 \"https://shop.example.com/cart\" \"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36\" 0.048"
        ),
        expected_output_format="Valid JSON object with keys: 'client_ip', 'timestamp', 'method', 'path', 'protocol', 'status_code', 'body_bytes', 'upstream_time_sec', 'referer', 'user_agent'.",
        reference_answer=(
            "{\n"
            "  \"client_ip\": \"198.51.100.42\",\n"
            "  \"timestamp\": \"2026-11-04T14:28:19Z\",\n"
            "  \"method\": \"POST\",\n"
            "  \"path\": \"/api/v2/checkout\",\n"
            "  \"protocol\": \"HTTP/1.1\",\n"
            "  \"status_code\": 201,\n"
            "  \"body_bytes\": 482,\n"
            "  \"upstream_time_sec\": 0.048,\n"
            "  \"referer\": \"https://shop.example.com/cart\",\n"
            "  \"user_agent\": \"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36\"\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 200,
            "min_words": 15,
            "required_keywords": ["client_ip", "status_code", "upstream_time_sec", "198.51.100.42"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all fields, parses timestamp into standard ISO format (2026-11-04T14:28:19Z), and casts numeric fields (status 201, bytes 482, latency 0.048).",
            "completeness": "Includes all 10 schema fields without missing entries.",
            "coherence": "Valid JSON output structure.",
            "relevance": "Direct output without extra commentary."
        },
        constraints_and_assumptions="Assume UTC timezone for '+0000'.",
        complexity_rationale="Low complexity (Level 1): Standard regex/token extraction of canonical log format into structured JSON.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=23,
        domain="Structured Extraction",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Hardware System Specification Extraction from Markdown Table",
        prompt="Parse the provided unstructured hardware specification table and extract server compute, memory, and network capabilities into a normalized JSON array of server node objects. Convert memory values to integer gigabytes (GB) and storage values to integer terabytes (TB).",
        input_material=(
            "| Hostname | CPU Model | Physical Cores | RAM | Primary Storage | Network NIC |\n"
            "|---|---|---|---|---|---|\n"
            "| srv-alpha-01 | AMD EPYC 7763 | 64 | 512 GB DDR4 | 3.84 TB NVMe | 2x 25 GbE |\n"
            "| srv-alpha-02 | Intel Xeon 8380 | 40 | 256 GB DDR4 | 1.92 TB NVMe | 2x 10 GbE |\n"
            "| srv-gpu-01 | AMD EPYC 9654 | 96 | 1.5 TB DDR5 | 7.68 TB NVMe | 4x 100 GbE |"
        ),
        expected_output_format="Valid JSON array of objects with keys: 'hostname', 'cpu_model', 'cores', 'ram_gb', 'storage_tb', 'nic_summary'.",
        reference_answer=(
            "[\n"
            "  {\n"
            "    \"hostname\": \"srv-alpha-01\",\n"
            "    \"cpu_model\": \"AMD EPYC 7763\",\n"
            "    \"cores\": 64,\n"
            "    \"ram_gb\": 512,\n"
            "    \"storage_tb\": 3.84,\n"
            "    \"nic_summary\": \"2x 25 GbE\"\n"
            "  },\n"
            "  {\n"
            "    \"hostname\": \"srv-alpha-02\",\n"
            "    \"cpu_model\": \"Intel Xeon 8380\",\n"
            "    \"cores\": 40,\n"
            "    \"ram_gb\": 256,\n"
            "    \"storage_tb\": 1.92,\n"
            "    \"nic_summary\": \"2x 10 GbE\"\n"
            "  },\n"
            "  {\n"
            "    \"hostname\": \"srv-gpu-01\",\n"
            "    \"cpu_model\": \"AMD EPYC 9654\",\n"
            "    \"cores\": 96,\n"
            "    \"ram_gb\": 1536,\n"
            "    \"storage_tb\": 7.68,\n"
            "    \"nic_summary\": \"4x 100 GbE\"\n"
            "  }\n"
            "]"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 300,
            "min_words": 30,
            "required_keywords": ["srv-alpha-01", "srv-alpha-02", "srv-gpu-01", "ram_gb"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all 3 servers, correctly converts 1.5 TB RAM to 1536 GB, preserves floating point TB storage (3.84, 1.92, 7.68), and integer core counts.",
            "completeness": "Covers all columns across all 3 nodes.",
            "coherence": "Clean JSON array schema.",
            "relevance": "Strict JSON output without surrounding prose."
        },
        constraints_and_assumptions="Convert 1.5 TB RAM = 1536 GB (using 1 TB = 1024 GB).",
        complexity_rationale="Low complexity (Level 1): Tabular data parsing with simple unit conversion into JSON format.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=51,
        domain="Structured Extraction",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Multi-Stage Dockerfile Layer and Dependency Metadata Extraction",
        prompt="Parse the provided multi-stage Dockerfile and extract structured metadata for every build stage into a valid JSON object. For each stage, extract stage name, base image name, base image tag, list of installed system packages, exposed ports, and the final runtime command (CMD/ENTRYPOINT).",
        input_material=(
            "# syntax=docker/dockerfile:1\n"
            "FROM golang:1.22-alpine AS builder\n"
            "WORKDIR /app\n"
            "RUN apk add --no-cache git make\n"
            "COPY . .\n"
            "RUN go build -o /server cmd/main.go\n"
            "\n"
            "FROM alpine:3.19 AS runner\n"
            "RUN apk add --no-cache ca-certificates tzdata\n"
            "COPY --from=builder /server /usr/local/bin/server\n"
            "EXPOSE 8080\n"
            "ENTRYPOINT [\"/usr/local/bin/server\", \"--port=8080\"]"
        ),
        expected_output_format="Valid JSON object with key 'stages' containing an array of stage objects with keys: 'stage_name', 'base_image', 'base_tag', 'packages_installed', 'exposed_ports', 'entrypoint'.",
        reference_answer=(
            "{\n"
            "  \"stages\": [\n"
            "    {\n"
            "      \"stage_name\": \"builder\",\n"
            "      \"base_image\": \"golang\",\n"
            "      \"base_tag\": \"1.22-alpine\",\n"
            "      \"packages_installed\": [\"git\", \"make\"],\n"
            "      \"exposed_ports\": [],\n"
            "      \"entrypoint\": null\n"
            "    },\n"
            "    {\n"
            "      \"stage_name\": \"runner\",\n"
            "      \"base_image\": \"alpine\",\n"
            "      \"base_tag\": \"3.19\",\n"
            "      \"packages_installed\": [\"ca-certificates\", \"tzdata\"],\n"
            "      \"exposed_ports\": [8080],\n"
            "      \"entrypoint\": [\"/usr/local/bin/server\", \"--port=8080\"]\n"
            "    }\n"
            "  ]\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 300,
            "min_words": 30,
            "required_keywords": ["builder", "runner", "golang", "alpine", "8080"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts both stages ('builder' and 'runner'), correctly splits image and tags ('golang':'1.22-alpine', 'alpine':'3.19'), identifies installed apk packages, port 8080, and entrypoint array.",
            "completeness": "Captures all instructions from both build stages.",
            "coherence": "Structured, schema-compliant JSON.",
            "relevance": "Direct JSON output without conversational filler."
        },
        constraints_and_assumptions="Assume standard Dockerfile syntax conventions.",
        complexity_rationale="Low complexity (Level 1): Structured parsing of domain-specific configuration files into an object schema.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=52,
        domain="Structured Extraction",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Semantic Version Range and Package Dependency Manifest Extraction",
        prompt="Parse the provided Python `requirements.txt` snippet containing complex PEP 440 version specifiers and environment markers. Extract each package dependency into a normalized JSON array of dependency objects. Extract package name, operator (e.g. '>=', '==', '~='), target version, and optional environment platform marker.",
        input_material=(
            "fastapi>=0.109.0\n"
            "uvicorn[standard]==0.27.0\n"
            "pydantic~=2.6.0\n"
            "psycopg[binary]>=3.1.18; sys_platform == 'linux'\n"
            "pywin32>=306; sys_platform == 'win32'"
        ),
        expected_output_format="Valid JSON array of objects with keys: 'package_name', 'extras', 'operator', 'version', 'environment_marker'.",
        reference_answer=(
            "[\n"
            "  {\n"
            "    \"package_name\": \"fastapi\",\n"
            "    \"extras\": null,\n"
            "    \"operator\": \">=\",\n"
            "    \"version\": \"0.109.0\",\n"
            "    \"environment_marker\": null\n"
            "  },\n"
            "  {\n"
            "    \"package_name\": \"uvicorn\",\n"
            "    \"extras\": [\"standard\"],\n"
            "    \"operator\": \"==\",\n"
            "    \"version\": \"0.27.0\",\n"
            "    \"environment_marker\": null\n"
            "  },\n"
            "  {\n"
            "    \"package_name\": \"pydantic\",\n"
            "    \"extras\": null,\n"
            "    \"operator\": \"~=\",\n"
            "    \"version\": \"2.6.0\",\n"
            "    \"environment_marker\": null\n"
            "  },\n"
            "  {\n"
            "    \"package_name\": \"psycopg\",\n"
            "    \"extras\": [\"binary\"],\n"
            "    \"operator\": \">=\",\n"
            "    \"version\": \"3.1.18\",\n"
            "    \"environment_marker\": \"sys_platform == 'linux'\"\n"
            "  },\n"
            "  {\n"
            "    \"package_name\": \"pywin32\",\n"
            "    \"extras\": null,\n"
            "    \"operator\": \">=\",\n"
            "    \"version\": \"306\",\n"
            "    \"environment_marker\": \"sys_platform == 'win32'\"\n"
            "  }\n"
            "]"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 300,
            "min_words": 30,
            "required_keywords": ["fastapi", "uvicorn", "pydantic", "psycopg", "pywin32"],
        },
        rubric_criteria={
            "correctness": "Accurately parses extras ('standard', 'binary'), operators (>=, ==, ~=), version numbers, and environment markers.",
            "completeness": "Covers all 5 dependency specifications completely.",
            "coherence": "Valid JSON array formatting.",
            "relevance": "Strictly outputs JSON array."
        },
        constraints_and_assumptions="Adhere strictly to PEP 440 and PEP 508 parsing semantics.",
        complexity_rationale="Low complexity (Level 1): Structured tokenization of standardized package dependency specifiers.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 8: Structured Extraction - Moderate Complexity (Level 2)
    # Calibration: Tasks 24, 25, 26 | Held-Out: Tasks 53, 54
    # =========================================================================

    tasks.append(create_task(
        task_index=24,
        domain="Structured Extraction",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Distributed Tracing Span Tree Hierarchy Extraction",
        prompt="Parse the provided flat log dump of distributed OpenTelemetry trace spans. Reconstruct the causal parent-child span hierarchy and extract the execution call-tree into a nested JSON structure. Compute individual span self-time (exclusive duration excluding children) and total elapsed duration (inclusive duration) in milliseconds.",
        input_material=(
            "TraceID: 4bf92f3577b34da6a3ce929d0e0e4736\n"
            "Span 1: ID=0001, ParentID=null, Service=api-gateway, Operation='HTTP POST /checkout', Start=1000ms, End=1250ms\n"
            "Span 2: ID=0002, ParentID=0001, Service=order-service, Operation='create_order', Start=1020ms, End=1220ms\n"
            "Span 3: ID=0003, ParentID=0002, Service=inventory-service, Operation='reserve_stock', Start=1030ms, End=1090ms\n"
            "Span 4: ID=0004, ParentID=0002, Service=payment-service, Operation='process_charge', Start=1100ms, End=1210ms"
        ),
        expected_output_format="Valid JSON object representing the root span with nested 'children' arrays, including 'span_id', 'service', 'operation', 'duration_ms', and 'self_time_ms'.",
        reference_answer=(
            "{\n"
            "  \"trace_id\": \"4bf92f3577b34da6a3ce929d0e0e4736\",\n"
            "  \"span_id\": \"0001\",\n"
            "  \"service\": \"api-gateway\",\n"
            "  \"operation\": \"HTTP POST /checkout\",\n"
            "  \"duration_ms\": 250,\n"
            "  \"self_time_ms\": 50,\n"
            "  \"children\": [\n"
            "    {\n"
            "      \"span_id\": \"0002\",\n"
            "      \"service\": \"order-service\",\n"
            "      \"operation\": \"create_order\",\n"
            "      \"duration_ms\": 200,\n"
            "      \"self_time_ms\": 30,\n"
            "      \"children\": [\n"
            "        {\n"
            "          \"span_id\": \"0003\",\n"
            "          \"service\": \"inventory-service\",\n"
            "          \"operation\": \"reserve_stock\",\n"
            "          \"duration_ms\": 60,\n"
            "          \"self_time_ms\": 60,\n"
            "          \"children\": []\n"
            "        },\n"
            "        {\n"
            "          \"span_id\": \"0004\",\n"
            "          \"service\": \"payment-service\",\n"
            "          \"operation\": \"process_charge\",\n"
            "          \"duration_ms\": 110,\n"
            "          \"self_time_ms\": 110,\n"
            "          \"children\": []\n"
            "        }\n"
            "      ]\n"
            "    }\n"
            "  ]\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 350,
            "min_words": 40,
            "required_keywords": ["4bf92f3577b34da6a3ce929d0e0e4736", "api-gateway", "order-service", "self_time_ms"],
        },
        rubric_criteria={
            "correctness": "Accurately nests spans (0001 -> 0002 -> [0003, 0004]), calculates correct inclusive durations (250, 200, 60, 110), and exact self-times (0001: 250-200=50; 0002: 200-(60+110)=30; 0003: 60; 0004: 110).",
            "completeness": "Constructs complete tree without dropping any span or metric.",
            "coherence": "Flawless nested recursive tree JSON.",
            "relevance": "Strictly outputs JSON without narrative wrapper."
        },
        constraints_and_assumptions="Self-time = duration - sum(child durations).",
        complexity_rationale="Moderate complexity (Level 2): Graph tree reconstruction from flat logs requiring parent-child link resolution and recursive timing calculations.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=25,
        domain="Structured Extraction",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Relational SQL DDL to Nested Entity-Relationship Graph JSON",
        prompt="Parse the provided PostgreSQL DDL script containing multiple tables, primary keys, foreign key constraints, and unique indexes. Extract the relational schema into a structured Entity-Relationship JSON schema detailing tables, columns, data types, nullability, primary key constraints, foreign key relations (source column, target table, target column, on_delete action), and cardinality.",
        input_material=(
            "CREATE TABLE organizations (\n"
            "    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n"
            "    name VARCHAR(255) NOT NULL UNIQUE,\n"
            "    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()\n"
            ");\n"
            "\n"
            "CREATE TABLE users (\n"
            "    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n"
            "    org_id UUID NOT NULL,\n"
            "    email VARCHAR(255) NOT NULL UNIQUE,\n"
            "    is_active BOOLEAN NOT NULL DEFAULT TRUE,\n"
            "    CONSTRAINT fk_users_org FOREIGN KEY (org_id) REFERENCES organizations(id) ON DELETE CASCADE\n"
            ");\n"
            "\n"
            "CREATE TABLE audit_logs (\n"
            "    id BIGSERIAL PRIMARY KEY,\n"
            "    user_id UUID,\n"
            "    action VARCHAR(64) NOT NULL,\n"
            "    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),\n"
            "    CONSTRAINT fk_logs_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL\n"
            ");"
        ),
        expected_output_format="Valid JSON object with key 'entities' containing the array of tables and their column metadata, and key 'relationships' containing an array of foreign key edges.",
        reference_answer=(
            "{\n"
            "  \"entities\": [\n"
            "    {\n"
            "      \"table\": \"organizations\",\n"
            "      \"primary_key\": [\"id\"],\n"
            "      \"columns\": [\n"
            "        {\"name\": \"id\", \"type\": \"UUID\", \"nullable\": false},\n"
            "        {\"name\": \"name\", \"type\": \"VARCHAR(255)\", \"nullable\": false, \"unique\": true},\n"
            "        {\"name\": \"created_at\", \"type\": \"TIMESTAMPTZ\", \"nullable\": false}\n"
            "      ]\n"
            "    },\n"
            "    {\n"
            "      \"table\": \"users\",\n"
            "      \"primary_key\": [\"id\"],\n"
            "      \"columns\": [\n"
            "        {\"name\": \"id\", \"type\": \"UUID\", \"nullable\": false},\n"
            "        {\"name\": \"org_id\", \"type\": \"UUID\", \"nullable\": false},\n"
            "        {\"name\": \"email\", \"type\": \"VARCHAR(255)\", \"nullable\": false, \"unique\": true},\n"
            "        {\"name\": \"is_active\", \"type\": \"BOOLEAN\", \"nullable\": false}\n"
            "      ]\n"
            "    },\n"
            "    {\n"
            "      \"table\": \"audit_logs\",\n"
            "      \"primary_key\": [\"id\"],\n"
            "      \"columns\": [\n"
            "        {\"name\": \"id\", \"type\": \"BIGSERIAL\", \"nullable\": false},\n"
            "        {\"name\": \"user_id\", \"type\": \"UUID\", \"nullable\": true},\n"
            "        {\"name\": \"action\", \"type\": \"VARCHAR(64)\", \"nullable\": false},\n"
            "        {\"name\": \"recorded_at\", \"type\": \"TIMESTAMPTZ\", \"nullable\": false}\n"
            "      ]\n"
            "    }\n"
            "  ],\n"
            "  \"relationships\": [\n"
            "    {\n"
            "      \"name\": \"fk_users_org\",\n"
            "      \"source_table\": \"users\",\n"
            "      \"source_column\": \"org_id\",\n"
            "      \"target_table\": \"organizations\",\n"
            "      \"target_column\": \"id\",\n"
            "      \"on_delete\": \"CASCADE\",\n"
            "      \"cardinality\": \"many-to-one\"\n"
            "    },\n"
            "    {\n"
            "      \"name\": \"fk_logs_user\",\n"
            "      \"source_table\": \"audit_logs\",\n"
            "      \"source_column\": \"user_id\",\n"
            "      \"target_table\": \"users\",\n"
            "      \"target_column\": \"id\",\n"
            "      \"on_delete\": \"SET NULL\",\n"
            "      \"cardinality\": \"many-to-one\"\n"
            "    }\n"
            "  ]\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 500,
            "min_words": 50,
            "required_keywords": ["organizations", "users", "audit_logs", "fk_users_org", "fk_logs_user"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all tables, columns, nullability constraints, primary keys, and foreign key relations with exact cascade behaviors (CASCADE, SET NULL).",
            "completeness": "Captures all 3 tables and 2 foreign keys fully.",
            "coherence": "Structured, clean relational graph schema.",
            "relevance": "Strictly outputs JSON object."
        },
        constraints_and_assumptions="Assume standard relational ER terminology.",
        complexity_rationale="Moderate complexity (Level 2): Domain-specific language (SQL DDL) AST parsing and graph relational dependency extraction.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=26,
        domain="Structured Extraction",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Financial 10-Q Balance Sheet Item Extraction and GAAP Identity Validation",
        prompt="Parse the provided raw text excerpt of an SEC Form 10-Q consolidated balance sheet. Extract all asset, liability, and equity line items into a standardized GAAP financial JSON structure (values in thousands of USD). Then, programmatically verify the fundamental accounting identity: Assets = Liabilities + Stockholders' Equity, and record the validation result as a boolean flag with reconciliation discrepancy delta.",
        input_material=(
            "Consolidated Balance Sheets (in thousands):\n"
            "Cash and cash equivalents: $425,000\n"
            "Marketable securities: $1,250,000\n"
            "Accounts receivable, net: $310,000\n"
            "Inventories: $185,000\n"
            "Property, plant and equipment, net: $2,400,000\n"
            "Total Assets: $4,570,000\n"
            "\n"
            "Accounts payable: $280,000\n"
            "Accrued liabilities: $195,000\n"
            "Long-term debt: $1,650,000\n"
            "Total Liabilities: $2,125,000\n"
            "\n"
            "Common stock: $50,000\n"
            "Retained earnings: $2,395,000\n"
            "Total Stockholders' Equity: $2,445,000"
        ),
        expected_output_format="Valid JSON object with keys: 'assets', 'liabilities', 'equity', and 'reconciliation' (containing 'total_assets', 'total_liabilities_and_equity', 'identity_satisfied', 'discrepancy_usd').",
        reference_answer=(
            "{\n"
            "  \"assets\": {\n"
            "    \"cash_and_equivalents\": 425000,\n"
            "    \"marketable_securities\": 1250000,\n"
            "    \"accounts_receivable\": 310000,\n"
            "    \"inventories\": 185000,\n"
            "    \"ppe_net\": 2400000,\n"
            "    \"total_assets\": 4570000\n"
            "  },\n"
            "  \"liabilities\": {\n"
            "    \"accounts_payable\": 280000,\n"
            "    \"accrued_liabilities\": 195000,\n"
            "    \"long_term_debt\": 1650000,\n"
            "    \"total_liabilities\": 2125000\n"
            "  },\n"
            "  \"equity\": {\n"
            "    \"common_stock\": 50000,\n"
            "    \"retained_earnings\": 2395000,\n"
            "    \"total_equity\": 2445000\n"
            "  },\n"
            "  \"reconciliation\": {\n"
            "    \"total_assets\": 4570000,\n"
            "    \"total_liabilities_and_equity\": 4570000,\n"
            "    \"identity_satisfied\": true,\n"
            "    \"discrepancy_usd\": 0\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 350,
            "min_words": 40,
            "required_keywords": ["assets", "liabilities", "equity", "identity_satisfied", "4570000"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all financial numerical figures in thousands, validates 2,125,000 + 2,445,000 = 4,570,000, confirms identity_satisfied=true with discrepancy=0.",
            "completeness": "Covers all balance sheet line items across all three categories.",
            "coherence": "Structured accounting taxonomy in clean JSON.",
            "relevance": "Strictly outputs JSON without narrative wrapper."
        },
        constraints_and_assumptions="All monetary figures represent thousands of USD.",
        complexity_rationale="Moderate complexity (Level 2): Financial entity extraction combined with accounting equation verification and reconciliation logic.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=53,
        domain="Structured Extraction",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Kubernetes Multi-Resource Security and Resource Quota Extraction",
        prompt="Parse the provided multi-document Kubernetes YAML manifest. Extract structured security context parameters and compute total resource requests (CPU in millicores and memory in MiB) across all containers into a normalized JSON report. Detect and record boolean compliance flags for: `runAsNonRoot`, `readOnlyRootFilesystem`, and `allowPrivilegeEscalation: false`.",
        input_material=(
            "apiVersion: apps/v1\n"
            "kind: Deployment\n"
            "metadata:\n"
            "  name: payment-processor\n"
            "  namespace: payments\n"
            "spec:\n"
            "  replicas: 3\n"
            "  template:\n"
            "    spec:\n"
            "      securityContext:\n"
            "        runAsNonRoot: true\n"
            "        runAsUser: 10001\n"
            "      containers:\n"
            "      - name: processor\n"
            "        image: registry.internal/processor:v1.2\n"
            "        resources:\n"
            "          requests:\n"
            "            cpu: \"500m\"\n"
            "            memory: \"1Gi\"\n"
            "        securityContext:\n"
            "          readOnlyRootFilesystem: true\n"
            "          allowPrivilegeEscalation: false\n"
            "      - name: log-sidecar\n"
            "        image: registry.internal/fluentbit:v3.0\n"
            "        resources:\n"
            "          requests:\n"
            "            cpu: \"100m\"\n"
            "            memory: \"128Mi\"\n"
            "        securityContext:\n"
            "          readOnlyRootFilesystem: false\n"
            "          allowPrivilegeEscalation: false"
        ),
        expected_output_format="Valid JSON object with keys: 'workload', 'replicas', 'aggregate_pod_requests' (cpu_millicores, memory_mib), 'total_cluster_requests' (cpu_millicores, memory_mib), and 'security_posture'.",
        reference_answer=(
            "{\n"
            "  \"workload\": \"payment-processor\",\n"
            "  \"replicas\": 3,\n"
            "  \"aggregate_pod_requests\": {\n"
            "    \"cpu_millicores\": 600,\n"
            "    \"memory_mib\": 1152\n"
            "  },\n"
            "  \"total_cluster_requests\": {\n"
            "    \"cpu_millicores\": 1800,\n"
            "    \"memory_mib\": 3456\n"
            "  },\n"
            "  \"security_posture\": {\n"
            "    \"run_as_non_root\": true,\n"
            "    \"all_containers_read_only_root_fs\": false,\n"
            "    \"all_containers_no_privilege_escalation\": true\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 300,
            "min_words": 30,
            "required_keywords": ["payment-processor", "600", "1152", "1800", "3456"],
        },
        rubric_criteria={
            "correctness": "Accurately converts 500m + 100m = 600m per pod; 1Gi (1024 MiB) + 128 MiB = 1152 MiB per pod; multiplies by 3 replicas (1800m CPU, 3456 MiB RAM); and correctly identifies that sidecar violates readOnlyRootFilesystem.",
            "completeness": "Covers both containers, aggregation per pod, total across replicas, and security posture flags.",
            "coherence": "Valid JSON output structure.",
            "relevance": "Strictly outputs JSON without markdown conversational wrapping."
        },
        constraints_and_assumptions="Convert 1Gi = 1024 MiB.",
        complexity_rationale="Moderate complexity (Level 2): Multi-container YAML extraction requiring arithmetic unit normalization (millicores, MiB) across replica multipliers and security evaluation.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=54,
        domain="Structured Extraction",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Clinical Diagnostic Laboratory Panel Entity and Reference Range Extraction",
        prompt="Parse the provided clinical laboratory blood chemistry report excerpt. Extract every diagnostic biomarker test name, observed numerical value, measurement units, standard reference interval, and flag status (NORMAL, HIGH, LOW) into a normalized JSON array conforming to HL7 FHIR Observation resource conventions.",
        input_material=(
            "Patient Diagnostic Lab Panel:\n"
            "- Serum Sodium: 141 mEq/L (Normal Reference: 135 - 145 mEq/L)\n"
            "- Serum Potassium: 5.6 mEq/L [HIGH] (Normal Reference: 3.5 - 5.0 mEq/L)\n"
            "- Fasting Plasma Glucose: 118 mg/dL [ELEVATED] (Normal Reference: 70 - 99 mg/dL)\n"
            "- Total Cholesterol: 182 mg/dL (Desirable Reference: < 200 mg/dL)\n"
            "- Serum Creatinine: 0.8 mg/dL (Normal Reference: 0.6 - 1.2 mg/dL)"
        ),
        expected_output_format="Valid JSON array of observation objects with keys: 'test_code', 'test_name', 'value', 'units', 'reference_range_low', 'reference_range_high', 'interpretation'.",
        reference_answer=(
            "[\n"
            "  {\n"
            "    \"test_name\": \"Serum Sodium\",\n"
            "    \"value\": 141.0,\n"
            "    \"units\": \"mEq/L\",\n"
            "    \"reference_range_low\": 135.0,\n"
            "    \"reference_range_high\": 145.0,\n"
            "    \"interpretation\": \"NORMAL\"\n"
            "  },\n"
            "  {\n"
            "    \"test_name\": \"Serum Potassium\",\n"
            "    \"value\": 5.6,\n"
            "    \"units\": \"mEq/L\",\n"
            "    \"reference_range_low\": 3.5,\n"
            "    \"reference_range_high\": 5.0,\n"
            "    \"interpretation\": \"HIGH\"\n"
            "  },\n"
            "  {\n"
            "    \"test_name\": \"Fasting Plasma Glucose\",\n"
            "    \"value\": 118.0,\n"
            "    \"units\": \"mg/dL\",\n"
            "    \"reference_range_low\": 70.0,\n"
            "    \"reference_range_high\": 99.0,\n"
            "    \"interpretation\": \"HIGH\"\n"
            "  },\n"
            "  {\n"
            "    \"test_name\": \"Total Cholesterol\",\n"
            "    \"value\": 182.0,\n"
            "    \"units\": \"mg/dL\",\n"
            "    \"reference_range_low\": null,\n"
            "    \"reference_range_high\": 200.0,\n"
            "    \"interpretation\": \"NORMAL\"\n"
            "  },\n"
            "  {\n"
            "    \"test_name\": \"Serum Creatinine\",\n"
            "    \"value\": 0.8,\n"
            "    \"units\": \"mg/dL\",\n"
            "    \"reference_range_low\": 0.6,\n"
            "    \"reference_range_high\": 1.2,\n"
            "    \"interpretation\": \"NORMAL\"\n"
            "  }\n"
            "]"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 350,
            "min_words": 40,
            "required_keywords": ["Serum Sodium", "Serum Potassium", "Fasting Plasma Glucose", "HIGH", "NORMAL"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all 5 lab tests, preserves floating point quantities, correctly maps ELEVATED to HIGH, and identifies open-ended reference bound (<200 mg/dL -> low=null, high=200).",
            "completeness": "Captures all 5 biomarkers with reference ranges.",
            "coherence": "Valid JSON array schema.",
            "relevance": "Strictly outputs JSON array."
        },
        constraints_and_assumptions="Normalize interpretation flags to standard FHIR vocabulary: 'NORMAL', 'HIGH', 'LOW'.",
        complexity_rationale="Moderate complexity (Level 2): Domain-specific medical entity extraction with non-trivial range boundary parsing and interpretation mapping.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 9: Structured Extraction - High Complexity (Level 3)
    # Calibration: Tasks 27, 28, 29, 30 | Held-Out: Task 55
    # =========================================================================

    tasks.append(create_task(
        task_index=27,
        domain="Structured Extraction",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Multi-Source Cyber Threat Intelligence Extraction to STIX 2.1 JSON",
        prompt="Parse the provided unstructured cybersecurity incident forensic report describing an advanced persistent threat (APT) campaign. Extract all Indicators of Compromise (IOCs), MITRE ATT&CK techniques, targeted identities, and infrastructure relationships into a valid STIX 2.1 compliant JSON bundle containing `threat-actor`, `indicator`, `attack-pattern`, and `relationship` objects.",
        input_material=(
            "Threat Intelligence Dispatch:\n"
            "Incident Response Team Alpha tracked threat actor 'CobaltViper' (attributed to nation-state adversary). The actor initiated spear-phishing emails containing malicious macro-enabled attachments (MITRE T1566.001 - Phishing: Spearphishing Attachment). Once inside the perimeter, they executed living-off-the-land binary PowerShell commands (MITRE T1059.001 - Command and Scripting Interpreter: PowerShell) to download secondary stage payloads from command-and-control IP 185.220.101.5 and domain 'updates-microsoft-security.com'. Persistence was established via Scheduled Tasks (MITRE T1053.005). The campaign targeted defense aerospace contractor 'AeroDefense Corp'."
        ),
        expected_output_format="Valid JSON object representing a STIX 2.1 Bundle (`type: 'bundle'`) with an 'objects' array containing properly typed STIX Domain Objects (SDOs) and STIX Relationship Objects (SROs).",
        reference_answer=(
            "{\n"
            "  \"type\": \"bundle\",\n"
            "  \"id\": \"bundle--7c34d3b4-4b5a-4b9e-9d2a-112233445566\",\n"
            "  \"objects\": [\n"
            "    {\n"
            "      \"type\": \"threat-actor\",\n"
            "      \"id\": \"threat-actor--b49f3e9a-77c8-472b-8a8b-112233445566\",\n"
            "      \"name\": \"CobaltViper\",\n"
            "      \"threat_actor_types\": [\"nation-state\"]\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"identity\",\n"
            "      \"id\": \"identity--8a7f2e1a-33b4-49c7-8199-112233445566\",\n"
            "      \"name\": \"AeroDefense Corp\",\n"
            "      \"identity_class\": \"organization\"\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"attack-pattern\",\n"
            "      \"id\": \"attack-pattern--11111111-2222-3333-4444-555555555555\",\n"
            "      \"name\": \"Spearphishing Attachment\",\n"
            "      \"external_references\": [{\"source_name\": \"mitre-attack\", \"external_id\": \"T1566.001\"}]\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"attack-pattern\",\n"
            "      \"id\": \"attack-pattern--22222222-3333-4444-5555-666666666666\",\n"
            "      \"name\": \"PowerShell\",\n"
            "      \"external_references\": [{\"source_name\": \"mitre-attack\", \"external_id\": \"T1059.001\"}]\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"indicator\",\n"
            "      \"id\": \"indicator--33333333-4444-5555-6666-777777777777\",\n"
            "      \"name\": \"C2 IP Indicator\",\n"
            "      \"pattern\": \"[ipv4-addr:value = '185.220.101.5']\",\n"
            "      \"pattern_type\": \"stix\"\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"indicator\",\n"
            "      \"id\": \"indicator--44444444-5555-6666-7777-888888888888\",\n"
            "      \"name\": \"C2 Domain Indicator\",\n"
            "      \"pattern\": \"[domain-name:value = 'updates-microsoft-security.com']\",\n"
            "      \"pattern_type\": \"stix\"\n"
            "    },\n"
            "    {\n"
            "      \"type\": \"relationship\",\n"
            "      \"id\": \"relationship--55555555-6666-7777-8888-999999999999\",\n"
            "      \"relationship_type\": \"targets\",\n"
            "      \"source_ref\": \"threat-actor--b49f3e9a-77c8-472b-8a8b-112233445566\",\n"
            "      \"target_ref\": \"identity--8a7f2e1a-33b4-49c7-8199-112233445566\"\n"
            "    }\n"
            "  ]\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 600,
            "min_words": 50,
            "required_keywords": ["bundle", "threat-actor", "attack-pattern", "T1566.001", "185.220.101.5"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts threat actor, organization target, MITRE ATT&CK techniques (T1566.001, T1059.001), indicators with valid STIX pattern syntax, and relationship link.",
            "completeness": "Constructs a complete STIX 2.1 bundle with typed objects and UUIDs.",
            "coherence": "Strict STIX 2.1 specification adherence.",
            "relevance": "Strictly outputs JSON without markdown conversational wrapping."
        },
        constraints_and_assumptions="Conform to OASIS STIX 2.1 standard JSON schema specification.",
        complexity_rationale="High complexity (Level 3): Highly specialized ontological knowledge extraction mapping unstructured text into formal STIX 2.1 graph schemas with domain pattern syntax.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=28,
        domain="Structured Extraction",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Legal Master Services Agreement Indemnification and Liability Matrix Extraction",
        prompt="Analyze the provided complex excerpt of a legal Master Services Agreement (MSA). Extract the contractual liability provisions, indemnification triggers, liability monetary caps, carve-outs (unlimited liability exceptions), notice cure periods, and governing law into a nested JSON contract compliance matrix.",
        input_material=(
            "Contract Excerpt:\n"
            "12.1 Limitation of Liability. EXCEPT AS EXPRESSLY PROVIDED IN SECTION 12.3, NEITHER PARTY'S AGGREGATE LIABILITY ARISING UNDER THIS AGREEMENT SHALL EXCEED THE TOTAL FEES PAID OR PAYABLE BY CUSTOMER IN THE TWELVE (12) MONTHS PRECEDING THE CLAIM ($ '12-Month Trailing Fees').\n"
            "12.2 Consequential Damages Waiver. IN NO EVENT SHALL EITHER PARTY BE LIABLE FOR INDIRECT, SPECIAL, INCIDENTAL, OR PUNITIVE DAMAGES, OR LOST PROFITS.\n"
            "12.3 Unlimited Liability Carve-Outs. THE LIMITATIONS IN SECTION 12.1 SHALL NOT APPLY TO: (A) BREACH OF SECTION 8 (CONFIDENTIALITY); (B) EITHER PARTY'S INDEMNIFICATION OBLIGATIONS UNDER SECTION 13; OR (C) GROSS NEGLIGENCE OR WILLFUL MISCONDUCT.\n"
            "13.1 Vendor Indemnification. Vendor shall defend and indemnify Customer against third-party claims alleging that the Software infringes any patent, copyright, or trademark, provided Customer gives written notice within thirty (30) days of receiving such claim.\n"
            "15.4 Governing Law. This Agreement is governed by the laws of the State of Delaware without regard to conflict of laws principles."
        ),
        expected_output_format="Valid JSON object with keys: 'limitation_of_liability' (general_cap_formula, consequential_damages_waived), 'unlimited_carveouts', 'indemnification' (indemnitor, trigger, notice_period_days), and 'governing_jurisdiction'.",
        reference_answer=(
            "{\n"
            "  \"limitation_of_liability\": {\n"
            "    \"general_cap_formula\": \"12-month trailing fees paid or payable\",\n"
            "    \"consequential_damages_waived\": true,\n"
            "    \"waived_damage_types\": [\"indirect\", \"special\", \"incidental\", \"punitive\", \"lost_profits\"]\n"
            "  },\n"
            "  \"unlimited_carveouts\": [\n"
            "    \"breach_of_confidentiality\",\n"
            "    \"third_party_indemnification_obligations\",\n"
            "    \"gross_negligence_or_willful_misconduct\"\n"
            "  ],\n"
            "  \"indemnification\": {\n"
            "    \"indemnitor\": \"Vendor\",\n"
            "    \"indemnitee\": \"Customer\",\n"
            "    \"trigger\": \"third-party intellectual property infringement (patent, copyright, trademark)\",\n"
            "    \"notice_period_days\": 30\n"
            "  },\n"
            "  \"governing_jurisdiction\": {\n"
            "    \"state\": \"Delaware\",\n"
            "    \"conflict_of_laws_excluded\": true\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 400,
            "min_words": 40,
            "required_keywords": ["limitation_of_liability", "unlimited_carveouts", "indemnification", "Delaware", "30"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts general cap formula, consequential waiver, all 3 unlimited carve-outs, IP indemnification triggers, 30-day notice, and Delaware jurisdiction.",
            "completeness": "Covers all clauses without omitting carve-outs or notice periods.",
            "coherence": "Structured legal risk taxonomy in clean JSON.",
            "relevance": "Strictly outputs JSON without conversational wrapper."
        },
        constraints_and_assumptions="Assume standard US corporate contract terminology.",
        complexity_rationale="High complexity (Level 3): Legal NLP extraction requiring nuanced interpretation of exclusions, exception carve-outs, and contractual liability triggers.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=29,
        domain="Structured Extraction",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Microarchitectural Hardware Counters to Multi-Socket NUMA Topography JSON",
        prompt="Parse the provided low-level Linux hardware diagnostic telemetry (`lscpu`, `numactl`, and `perf stat` output). Extract the processor socket architecture, NUMA node topology, core pinning mapping, cache sizes (L1d, L1i, L2, L3), and per-socket memory bandwidth consumption into a normalized NUMA topography JSON schema.",
        input_material=(
            "Architecture: x86_64\n"
            "CPU(s): 128\n"
            "Thread(s) per core: 2\n"
            "Core(s) per socket: 32\n"
            "Socket(s): 2\n"
            "NUMA node(s): 2\n"
            "NUMA node0 CPU(s): 0-31,64-95\n"
            "NUMA node1 CPU(s): 32-63,96-127\n"
            "L1d cache: 32K per core (total 2 MiB per socket)\n"
            "L1i cache: 32K per core (total 2 MiB per socket)\n"
            "L2 cache: 1024K per core (total 32 MiB per socket)\n"
            "L3 cache: 131072K unified per socket (128 MiB)\n"
            "NUMA node0 memory: 262144 MB (free 184320 MB)\n"
            "NUMA node1 memory: 262144 MB (free 210944 MB)\n"
            "perf stat: node0 memory bandwidth read = 142.4 GB/s; node1 memory bandwidth read = 88.6 GB/s"
        ),
        expected_output_format="Valid JSON object with keys: 'system_summary' (architecture, total_logical_cpus, total_physical_cores, sockets), 'cache_hierarchy', and 'numa_nodes' array.",
        reference_answer=(
            "{\n"
            "  \"system_summary\": {\n"
            "    \"architecture\": \"x86_64\",\n"
            "    \"total_logical_cpus\": 128,\n"
            "    \"total_physical_cores\": 64,\n"
            "    \"sockets\": 2,\n"
            "    \"smt_enabled\": true\n"
            "  },\n"
            "  \"cache_hierarchy\": {\n"
            "    \"l1d_per_core_kib\": 32,\n"
            "    \"l1i_per_core_kib\": 32,\n"
            "    \"l2_per_core_kib\": 1024,\n"
            "    \"l3_per_socket_mib\": 128\n"
            "  },\n"
            "  \"numa_nodes\": [\n"
            "    {\n"
            "      \"node_id\": 0,\n"
            "      \"cpu_ranges\": [\"0-31\", \"64-95\"],\n"
            "      \"total_memory_mib\": 262144,\n"
            "      \"free_memory_mib\": 184320,\n"
            "      \"read_bandwidth_gbps\": 142.4\n"
            "    },\n"
            "    {\n"
            "      \"node_id\": 1,\n"
            "      \"cpu_ranges\": [\"32-63\", \"96-127\"],\n"
            "      \"total_memory_mib\": 262144,\n"
            "      \"free_memory_mib\": 210944,\n"
            "      \"read_bandwidth_gbps\": 88.6\n"
            "    }\n"
            "  ]\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 400,
            "min_words": 40,
            "required_keywords": ["system_summary", "numa_nodes", "128", "262144", "142.4"],
        },
        rubric_criteria={
            "correctness": "Accurately computes total physical cores (32 * 2 = 64), maps logical CPU ranges per NUMA node, extracts cache levels, memory figures, and bandwidth counters.",
            "completeness": "Covers both NUMA nodes, all cache tiers, and socket architecture.",
            "coherence": "Structured systems hardware topography in clean JSON.",
            "relevance": "Strictly outputs JSON without narrative wrapper."
        },
        constraints_and_assumptions="Assume standard Linux x86_64 memory reporting units (MB = MiB in standard sysfs/numactl).",
        complexity_rationale="High complexity (Level 3): Low-level hardware systems telemetry extraction across multiple Linux diagnostic command outputs into a nested NUMA schema.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=30,
        domain="Structured Extraction",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Software Bill of Materials CycloneDX Extraction and Cyclic Dependency Detection",
        prompt="Parse the provided raw Software Bill of Materials (SBOM) dependency graph. Extract all component packages into a structured CycloneDX-inspired JSON format. Trace the directed dependency graph, detect any illegal circular/cyclic dependencies, and output an explicit boolean flag `has_cyclic_dependency` with the exact cyclic dependency path.",
        input_material=(
            "Component Catalog:\n"
            "- Component: pkg-web@1.4.0 (PURL: pkg:npm/pkg-web@1.4.0), License: MIT\n"
            "  Depends on: pkg-auth@2.1.0, pkg-utils@3.0.0\n"
            "- Component: pkg-auth@2.1.0 (PURL: pkg:npm/pkg-auth@2.1.0), License: Apache-2.0\n"
            "  Depends on: pkg-crypto@1.0.5, pkg-session@1.1.0\n"
            "- Component: pkg-session@1.1.0 (PURL: pkg:npm/pkg-session@1.1.0), License: MIT\n"
            "  Depends on: pkg-cache@4.2.0\n"
            "- Component: pkg-cache@4.2.0 (PURL: pkg:npm/pkg-cache@4.2.0), License: BSD-3-Clause\n"
            "  Depends on: pkg-auth@2.1.0\n"
            "- Component: pkg-utils@3.0.0 (PURL: pkg:npm/pkg-utils@3.0.0), License: MIT\n"
            "  Depends on: none\n"
            "- Component: pkg-crypto@1.0.5 (PURL: pkg:npm/pkg-crypto@1.0.5), License: MIT\n"
            "  Depends on: none"
        ),
        expected_output_format="Valid JSON object with keys: 'components', 'dependencies', and 'graph_analysis' (containing 'has_cyclic_dependency', 'cycle_path').",
        reference_answer=(
            "{\n"
            "  \"components\": [\n"
            "    {\"name\": \"pkg-web\", \"version\": \"1.4.0\", \"purl\": \"pkg:npm/pkg-web@1.4.0\", \"license\": \"MIT\"},\n"
            "    {\"name\": \"pkg-auth\", \"version\": \"2.1.0\", \"purl\": \"pkg:npm/pkg-auth@2.1.0\", \"license\": \"Apache-2.0\"},\n"
            "    {\"name\": \"pkg-session\", \"version\": \"1.1.0\", \"purl\": \"pkg:npm/pkg-session@1.1.0\", \"license\": \"MIT\"},\n"
            "    {\"name\": \"pkg-cache\", \"version\": \"4.2.0\", \"purl\": \"pkg:npm/pkg-cache@4.2.0\", \"license\": \"BSD-3-Clause\"},\n"
            "    {\"name\": \"pkg-utils\", \"version\": \"3.0.0\", \"purl\": \"pkg:npm/pkg-utils@3.0.0\", \"license\": \"MIT\"},\n"
            "    {\"name\": \"pkg-crypto\", \"version\": \"1.0.5\", \"purl\": \"pkg:npm/pkg-crypto@1.0.5\", \"license\": \"MIT\"}\n"
            "  ],\n"
            "  \"dependencies\": [\n"
            "    {\"ref\": \"pkg-web@1.4.0\", \"depends_on\": [\"pkg-auth@2.1.0\", \"pkg-utils@3.0.0\"]},\n"
            "    {\"ref\": \"pkg-auth@2.1.0\", \"depends_on\": [\"pkg-crypto@1.0.5\", \"pkg-session@1.1.0\"]},\n"
            "    {\"ref\": \"pkg-session@1.1.0\", \"depends_on\": [\"pkg-cache@4.2.0\"]},\n"
            "    {\"ref\": \"pkg-cache@4.2.0\", \"depends_on\": [\"pkg-auth@2.1.0\"]},\n"
            "    {\"ref\": \"pkg-utils@3.0.0\", \"depends_on\": []},\n"
            "    {\"ref\": \"pkg-crypto@1.0.5\", \"depends_on\": []}\n"
            "  ],\n"
            "  \"graph_analysis\": {\n"
            "    \"has_cyclic_dependency\": true,\n"
            "    \"cycle_path\": [\"pkg-auth@2.1.0\", \"pkg-session@1.1.0\", \"pkg-cache@4.2.0\", \"pkg-auth@2.1.0\"]\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 450,
            "min_words": 40,
            "required_keywords": ["components", "dependencies", "graph_analysis", "has_cyclic_dependency", "pkg-auth@2.1.0"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all 6 components and dependencies, detects the circular loop between pkg-auth -> pkg-session -> pkg-cache -> pkg-auth, sets has_cyclic_dependency=true.",
            "completeness": "Covers all package metadata, dependency edges, and exact cycle trajectory.",
            "coherence": "Valid JSON schema conforming to package graph structures.",
            "relevance": "Strictly outputs JSON without narrative wrapper."
        },
        constraints_and_assumptions="Assume standard directed graph cycle detection semantics.",
        complexity_rationale="High complexity (Level 3): Software supply chain SBOM extraction paired with directed graph cycle detection algorithm execution.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=55,
        domain="Structured Extraction",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="High-Frequency L2 Order Book Snapshot Parsing and Market Depth Extraction",
        prompt="Parse the provided raw text snapshot of a financial exchange Level-2 (L2) market data order book feed for an equity instrument. Extract the top-5 bid and ask limit levels, calculate cumulative volume depth, derive the volume-weighted average price (VWAP) for bids and asks, compute the bid-ask spread in basis points (bps), and detect any crossed or locked book condition.",
        input_material=(
            "Symbol: AAPL\n"
            "Timestamp: 2026-11-04T14:30:00.000125Z\n"
            "Raw Order Book Stream:\n"
            "BID 180.20 500\n"
            "BID 180.19 1200\n"
            "BID 180.18 2000\n"
            "BID 180.15 1500\n"
            "BID 180.10 3000\n"
            "ASK 180.22 800\n"
            "ASK 180.24 1400\n"
            "ASK 180.25 2200\n"
            "ASK 180.28 1000\n"
            "ASK 180.30 2500"
        ),
        expected_output_format="Valid JSON object with keys: 'symbol', 'timestamp', 'best_bid', 'best_ask', 'spread_usd', 'spread_bps', 'bid_depth', 'ask_depth', 'book_status' ('NORMAL', 'LOCKED', 'CROSSED').",
        reference_answer=(
            "{\n"
            "  \"symbol\": \"AAPL\",\n"
            "  \"timestamp\": \"2026-11-04T14:30:00.000125Z\",\n"
            "  \"best_bid\": 180.20,\n"
            "  \"best_ask\": 180.22,\n"
            "  \"spread_usd\": 0.02,\n"
            "  \"spread_bps\": 1.11,\n"
            "  \"book_status\": \"NORMAL\",\n"
            "  \"bid_depth\": {\n"
            "    \"total_shares\": 8200,\n"
            "    \"vwap\": 180.148\n"
            "  },\n"
            "  \"ask_depth\": {\n"
            "    \"total_shares\": 7900,\n"
            "    \"vwap\": 180.265\n"
            "  }\n"
            "}"
        ),
        deterministic_constraints={
            "valid_json": True,
            "max_words": 300,
            "min_words": 30,
            "required_keywords": ["AAPL", "best_bid", "best_ask", "spread_usd", "spread_bps"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts best bid (180.20) and ask (180.22), computes spread ($0.02) and spread bps (~1.11 bps: 0.02/180.21 * 10000), total shares (bids: 8200, asks: 7900), exact VWAPs (bid: 180.148, ask: 180.265), and validates NORMAL book status.",
            "completeness": "Covers all limit levels across both sides of the book.",
            "coherence": "Structured market depth metrics in valid JSON.",
            "relevance": "Strictly outputs JSON without narrative commentary."
        },
        constraints_and_assumptions="Spread bps = (spread / mid_price) * 10,000 where mid_price = (best_bid + best_ask) / 2.",
        complexity_rationale="High complexity (Level 3): Financial quantitative extraction requiring algorithmic calculation of volume-weighted metrics and basis point microsecond market statistics.",
        human_verification_flag=False,
    ))

    return tasks

