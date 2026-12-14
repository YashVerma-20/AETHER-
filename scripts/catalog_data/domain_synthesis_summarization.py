"""Synthesis & Summarization benchmark tasks (N=15: 10 Calibration, 5 Held-Out)."""

from typing import List
from scripts.catalog_data.common import BenchmarkTask, create_task

def get_synthesis_summarization_tasks() -> List[BenchmarkTask]:
    tasks: List[BenchmarkTask] = []

    # =========================================================================
    # CELL 4: Synthesis & Summarization - Low Complexity (Level 1)
    # Calibration: Tasks 11, 12, 13 | Held-Out: Tasks 46, 47
    # =========================================================================

    tasks.append(create_task(
        task_index=11,
        domain="Synthesis & Summarization",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="REST API Versioning and Deprecation Strategy Memo",
        prompt="Synthesize the provided engineering discussion notes into a concise, actionable executive technical memo for engineering leadership. The memo must structure the migration timeline, explain the chosen versioning mechanism (header-based vs URL path), detail the client sunset policy, and summarize developer impact.",
        input_material=(
            "Meeting Notes Fragment:\n"
            "- Sarah (API Lead): URL versioning (/v1/, /v2/) is visible and cache-friendly with Cloudflare, but clutters route namespaces. Header-based (Accept: application/vnd.company.v2+json) is pure REST, but breaks naive browser testing and CDN caching.\n"
            "- David (Frontend): URL versioning makes debugging trivial in Postman and curl. We should stick with URL path versioning.\n"
            "- Elena (Infra): We have 42 enterprise clients still calling /v1/billing. We cannot abruptly cut them off. We need a 6-month deprecation window with Sunset and Deprecation HTTP response headers.\n"
            "- Consensus reached: Use URL path versioning (/api/v2/). Issue Deprecation header on /api/v1/ starting March 1. Hard cutoff on September 1. Provide automated telemetry tracking on v1 callers."
        ),
        expected_output_format="Markdown document with sections: '### Architectural Decision', '### Deprecation and Migration Timeline', and '### Client and Operational Impact'.",
        reference_answer=(
            "### Architectural Decision\n"
            "The engineering team has adopted URL path versioning (`/api/v2/`) over header-based versioning. URL paths provide superior developer ergonomics, straightforward CDN caching via Cloudflare, and seamless debugging across standard tooling (curl, Postman).\n\n"
            "### Deprecation and Migration Timeline\n"
            "- March 1, 2026: Activation of standard RFC-compliant HTTP `Deprecation` and `Sunset` response headers on all `/api/v1/` endpoints.\n"
            "- March 1 – August 31, 2026 (6-month transition window): Active client outreach and automated telemetry monitoring.\n"
            "- September 1, 2026: Hard decommission of `/api/v1/` routes.\n\n"
            "### Client and Operational Impact\n"
            "- External Clients: 42 enterprise consumers on `/v1/billing` must migrate to `/v2/` before the September 1 cutoff.\n"
            "- Infrastructure: Automated caller tracking will identify non-migrated clients; Cloudflare caching rules will be updated to route and cache `/api/v2/` assets."
        ),
        deterministic_constraints={
            "required_sections": ["### Architectural Decision", "### Deprecation and Migration Timeline", "### Client and Operational Impact"],
            "max_words": 550,
            "min_words": 100,
            "forbidden_terms": ["opinion", "uncertain"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts chosen versioning (/api/v2/), specific dates (March 1, September 1, 6 months), client count (42 enterprise clients), and header policy (Sunset/Deprecation).",
            "completeness": "Covers decision rationale, timeline milestones, and stakeholder operational impact.",
            "coherence": "Professional executive memorandum tone with clear headings.",
            "relevance": "Direct synthesis without verbatim repetition of dialogue tags."
        },
        constraints_and_assumptions="Rely strictly on provided meeting minutes.",
        complexity_rationale="Low complexity (Level 1): Direct synthesis of a single-meeting transcript with explicit consensus into standard memo format.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=12,
        domain="Synthesis & Summarization",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Software Release Notes Synthesis from Git Commit Stream",
        prompt="Synthesize the provided raw Git commit log into professional user-facing release notes for Version 2.4.0. Categorize changes into 'New Features', 'Bug Fixes', and 'Breaking Changes'. Filter out internal chore/CI commits, explain the end-user benefit of each highlighted change, and provide migration guidance for breaking updates.",
        input_material=(
            "Commit History:\n"
            "- commit 4f2a1: feat(auth): add WebAuthn / Passkey support for hardware tokens\n"
            "- commit 8b3c9: fix(db): resolve connection pool leak when transaction timeouts occur\n"
            "- commit 1a2d4: chore(ci): upgrade GitHub actions checkout action to v4\n"
            "- commit 9e4f0: feat(billing): integrate Stripe Tax automated VAT calculation\n"
            "- commit 7c8e2: fix(ui): fix alignment of modal close button on mobile Safari\n"
            "- commit 3b1a8: chore(deps): bump lodash from 4.17.20 to 4.17.21\n"
            "- commit 5d6e7: BREAKING CHANGE(api): remove deprecated GET /v1/users/export endpoint, use POST /v2/exports instead"
        ),
        expected_output_format="Markdown document with sections: '### New Features', '### Bug Fixes', and '### Breaking Changes & Migration'.",
        reference_answer=(
            "### New Features\n"
            "- WebAuthn / Passkey Authentication: Users can now authenticate securely using physical security keys and biometric hardware authenticators.\n"
            "- Automated Tax Calculation: Billing now automatically calculates jurisdictional VAT and sales tax via Stripe Tax during checkout.\n\n"
            "### Bug Fixes\n"
            "- Database Connection Stability: Resolved an issue where database connection leaks occurred following unhandled transaction timeouts.\n"
            "- Mobile UI Usability: Corrected modal close button clipping and alignment on mobile Safari browsers.\n\n"
            "### Breaking Changes & Migration\n"
            "- Deprecated Endpoint Removed: `GET /v1/users/export` has been decommissioned.\n"
            "- Migration Action: Clients must transition to asynchronous exports via `POST /v2/exports` with webhook notifications."
        ),
        deterministic_constraints={
            "required_sections": ["### New Features", "### Bug Fixes", "### Breaking Changes & Migration"],
            "max_words": 500,
            "min_words": 100,
            "forbidden_terms": ["bump lodash", "checkout action to v4"],
        },
        rubric_criteria={
            "correctness": "Correctly categorizes commits, completely filters out CI/chore commits, and preserves breaking change migration details.",
            "completeness": "Covers all non-chore items: Passkeys, Stripe Tax, DB connection leak, Safari modal, and GET /v1/users/export decommissioning.",
            "coherence": "Polished developer release note prose with user-centric descriptions.",
            "relevance": "Zero inclusion of internal dependency bumps or CI pipelines."
        },
        constraints_and_assumptions="Assume SemVer 2.4.0 release conventions.",
        complexity_rationale="Low complexity (Level 1): Structured categorization and noise filtering of raw commit logs into release notes.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=13,
        domain="Synthesis & Summarization",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Containerized Microservice Deployment Runbook Abstract",
        prompt="Condense a verbose 4-page DevOps runbook for deploying the 'OrderIngest' container service into a high-density, 1-page emergency incident response checklist. Extract the critical pre-flight checks, rollback trigger conditions, zero-downtime rolling update CLI commands, and telemetry validation indicators.",
        input_material=(
            "Runbook Excerpt:\n"
            "The OrderIngest service runs on Kubernetes namespace 'production'. Before applying changes, engineers must verify that Redis cluster memory usage is below 75% and database replica lag is under 100ms. If either is violated, halt deployment.\n"
            "To deploy, run: `kubectl set image deployment/order-ingest order-ingest=registry.internal/order-ingest:v2.4.1 -n production`.\n"
            "Monitor deployment with: `kubectl rollout status deployment/order-ingest -n production`.\n"
            "Rollback triggers: Rollback immediately if HTTP 5xx error rate exceeds 0.5% over a 3-minute window, or if p99 latency spikes above 250ms. Rollback command: `kubectl rollout undo deployment/order-ingest -n production`.\n"
            "Post-deploy validation: Query Prometheus `sum(rate(http_requests_total{status=~'2..'}[5m]))` to verify traffic resumption."
        ),
        expected_output_format="Markdown document with sections: '### Pre-Flight Verification', '### Deployment Commands', '### Rollback Triggers & Execution', and '### Post-Deployment Validation'.",
        reference_answer=(
            "### Pre-Flight Verification\n"
            "Do not deploy unless both conditions pass:\n"
            "1. Redis Cluster Memory < 75%.\n"
            "2. DB Replica Lag < 100ms.\n\n"
            "### Deployment Commands\n"
            "1. Deploy image:\n"
            "   `kubectl set image deployment/order-ingest order-ingest=registry.internal/order-ingest:v2.4.1 -n production`\n"
            "2. Monitor rollout:\n"
            "   `kubectl rollout status deployment/order-ingest -n production`\n\n"
            "### Rollback Triggers & Execution\n"
            "- Triggers (Immediate Action Required):\n"
            "  * HTTP 5xx error rate > 0.5% over 3 minutes.\n"
            "  * p99 latency > 250ms.\n"
            "- Rollback Command:\n"
            "  `kubectl rollout undo deployment/order-ingest -n production`\n\n"
            "### Post-Deployment Validation\n"
            "- Verify successful HTTP 2xx ingestion traffic: `sum(rate(http_requests_total{status=~'2..'}[5m]))` in Prometheus."
        ),
        deterministic_constraints={
            "required_sections": ["### Pre-Flight Verification", "### Deployment Commands", "### Rollback Triggers & Execution", "### Post-Deployment Validation"],
            "max_words": 500,
            "min_words": 100,
            "forbidden_terms": ["verbose", "maybe"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts all exact thresholds (<75%, <100ms, >0.5%, >250ms) and exact kubectl commands without hallucinating flags.",
            "completeness": "Covers all four operational phases in checklist format.",
            "coherence": "Crisp, unambiguous incident-ready instructions.",
            "relevance": "Eliminates all narrative filler."
        },
        constraints_and_assumptions="Assume Kubernetes production cluster CLI context.",
        complexity_rationale="Low complexity (Level 1): Extraction and synthesis of operational thresholds and command sequences into a structured runbook.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=46,
        domain="Synthesis & Summarization",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Site Reliability Incident Post-Mortem Executive Brief",
        prompt="Synthesize a timeline of disparate log events, Slack incident chat logs, and monitoring alerts into a blameless Post-Mortem Executive Brief. Structure the summary with a root-cause explanation, impact radius assessment, incident timeline with mean time to recovery (MTTR), and prioritized preventive actions.",
        input_material=(
            "Incident Telemetry & Chat Log:\n"
            "- 14:02 UTC: PagerDuty alert: Alertmanager fires HighErrorRate on PaymentGateway.\n"
            "- 14:05 UTC: Incident Commander (Marcus) declares SEV-1. War room opened.\n"
            "- 14:12 UTC: Database team notes connection exhaustion (500/500 connections active on Primary Postgres).\n"
            "- 14:18 UTC: Root cause identified by Priya: Deploy #1492 at 13:58 omitted connection pool closing in a new retry loop, spawning unclosed connections per retry.\n"
            "- 14:24 UTC: Decision to rollback Deploy #1492.\n"
            "- 14:31 UTC: Rollback completed. Connections drop to 120/500.\n"
            "- 14:38 UTC: 5xx error rate returns to baseline (0.01%). SEV-1 stood down.\n"
            "- Business Impact: 4,200 checkout attempts failed over 36 minutes; estimated unrecovered revenue: $84,000."
        ),
        expected_output_format="Markdown document with sections: '### Incident Summary & Root Cause', '### Timeline & Recovery Metrics', and '### Remediation Action Items'.",
        reference_answer=(
            "### Incident Summary & Root Cause\n"
            "On November 4, 2026, a SEV-1 outage degraded the PaymentGateway service for 36 minutes. The root cause was Deploy #1492, which introduced a retry loop that failed to release database connections upon timeout. This rapidly saturated PostgreSQL's connection pool (reaching the 500-connection ceiling), causing widespread transaction failures across payment processing.\n\n"
            "### Timeline & Recovery Metrics\n"
            "- 13:58 UTC: Deploy #1492 executed.\n"
            "- 14:02 UTC: Automated alert triggered (Detection Time: 4 minutes).\n"
            "- 14:05 UTC: SEV-1 declared.\n"
            "- 14:18 UTC: Root cause isolated to unclosed connection leak.\n"
            "- 14:31 UTC: Rollback of Deploy #1492 completed.\n"
            "- 14:38 UTC: Error rate normalized to baseline (MTTR: 36 minutes from alert to resolution).\n"
            "- Business Impact: 4,200 failed checkout transactions; estimated revenue impact of $84,000.\n\n"
            "### Remediation Action Items\n"
            "1. Static Code Analysis: Implement linting rules requiring context managers (`async with`) on all database connection acquisitions.\n"
            "2. Connection Pooling Architecture: Introduce PgBouncer connection pooling to isolate application pods from direct database connection ceilings.\n"
            "3. Staging Stress Tests: Add automated load testing in CI/CD pipeline to validate connection release under simulated network faults."
        ),
        deterministic_constraints={
            "required_sections": ["### Incident Summary & Root Cause", "### Timeline & Recovery Metrics", "### Remediation Action Items"],
            "max_words": 600,
            "min_words": 120,
            "forbidden_terms": ["fault of Priya", "blame"],
        },
        rubric_criteria={
            "correctness": "Accurately extracts MTTR (36 mins), failed checkout count (4,200), financial impact ($84,000), connection pool exhaustion (500/500), and Deploy #1492 root cause.",
            "completeness": "Covers root cause, timeline with key milestones, MTTR calculation, and concrete technical remediation steps.",
            "coherence": "Maintains professional blameless post-mortem culture tone.",
            "relevance": "Focuses on systems architecture and operational remediation without personal attribution."
        },
        constraints_and_assumptions="Follow standard blameless SRE post-mortem principles.",
        complexity_rationale="Low complexity (Level 1): Synthesis of chronological log entries and incident records into a structured executive brief.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=47,
        domain="Synthesis & Summarization",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Open-Source Software License Compatibility Synthesis",
        prompt="Evaluate the legal and architectural compatibility of bundling three open-source third-party dependencies with differing licenses (MIT, Apache 2.0, GPLv3) into a proprietary, closed-source SaaS product. Synthesize the intellectual property obligations, patent grant clauses, and copyleft infection risks into a clear engineering compliance advisory.",
        input_material=(
            "Proposed Architecture Dependencies:\n"
            "1. FastLog (MIT License): Logging utility linked directly into the backend binary.\n"
            "2. CryptoLib (Apache 2.0 License): Cryptographic primitives used for token signing.\n"
            "3. GridMesh (GNU GPLv3 License): Graph partitioning library linked statically into an internal microservice running on SaaS cloud servers."
        ),
        expected_output_format="Markdown document with sections: '### License Obligations Matrix', '### Copyleft Risk Analysis', and '### Legal Compliance Recommendation'.",
        reference_answer=(
            "### License Obligations Matrix\n"
            "- FastLog (MIT): Permissive. Requires preserving original copyright notice and disclaimer in documentation. Fully compatible with closed-source proprietary distribution.\n"
            "- CryptoLib (Apache 2.0): Permissive with explicit patent grant. Requires preservation of copyright, NOTICE file, and state-change indications. Fully compatible with proprietary software.\n"
            "- GridMesh (GPLv3): Strong Copyleft. If distributed to external third parties in binary form, all derivative and statically linked code must be open-sourced under GPLv3.\n\n"
            "### Copyleft Risk Analysis\n"
            "1. SaaS Execution vs Distribution: Under standard GPLv3, running software on remote cloud servers (SaaS) does NOT constitute legal distribution ('conveying'). Unlike AGPLv3 (Affero GPL), GPLv3 obligations to provide source code are not triggered over network access.\n"
            "2. Static Linking Hazard: If GridMesh binaries are ever distributed to client premises (e.g. on-premises enterprise deployments, mobile apps, or client CLI agents), static linking creates a derivative work that forces open-sourcing the proprietary microservice code.\n\n"
            "### Legal Compliance Recommendation\n"
            "1. SaaS Deployment: Permissible for pure hosted SaaS use, provided the microservice remains strictly internal.\n"
            "2. Enterprise Guardrail: Prohibit shipping GridMesh in any on-premises appliance or downloadable client package.\n"
            "3. Architectural Isolation: If future on-premises distribution is anticipated, decouple GridMesh behind an independent gRPC/HTTP process boundary, or replace it with an Apache/MIT alternative."
        ),
        deterministic_constraints={
            "required_sections": ["### License Obligations Matrix", "### Copyleft Risk Analysis", "### Legal Compliance Recommendation"],
            "max_words": 650,
            "min_words": 150,
            "forbidden_terms": ["hire a lawyer immediately", "legal disclaimer only"],
        },
        rubric_criteria={
            "correctness": "Accurately distinguishes MIT, Apache 2.0 (patent grant), and GPLv3 copyleft, and correctly identifies that pure SaaS network access does not trigger GPLv3 distribution (unlike AGPLv3).",
            "completeness": "Covers license matrix, static linking risks, SaaS vs on-prem implications, and mitigation recommendations.",
            "coherence": "Structured legal-engineering analysis with clear categorization.",
            "relevance": "Direct focus on intellectual property licensing in cloud architecture."
        },
        constraints_and_assumptions="Assume US copyright law and standard FSF licensing definitions.",
        complexity_rationale="Low complexity (Level 1): Synthesis of established software license legal frameworks against a specified architectural stack.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 5: Synthesis & Summarization - Moderate Complexity (Level 2)
    # Calibration: Tasks 14, 15, 16, 17 | Held-Out: Task 48
    # =========================================================================

    tasks.append(create_task(
        task_index=14,
        domain="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Cross-Architecture CPU Benchmark Discrepancy Synthesis",
        prompt="Synthesize conflicting microbenchmark telemetry for an encryption service evaluated across two hardware architectures: Intel Xeon Platinum (x86_64, AVX-512) and AWS Graviton3 (ARM64, Neon). Reconcile why throughput benchmarks show Intel leading on large batch payloads while latency benchmarks show Graviton leading on low-concurrency single transactions. Formulate a unified architectural deployment recommendation.",
        input_material=(
            "Benchmark Results Data:\n"
            "- Intel Xeon 8380 (x86_64):\n"
            "  * Batch encryption (1 MB blocks): 4,800 MB/s throughput; CPU core freq throttles from 3.0 GHz to 2.4 GHz due to AVX-512 thermal budget.\n"
            "  * Single transaction (4 KB payload): p99 latency = 4.2 ms; thread context switch overhead = 3.8 us.\n"
            "  * Power consumption: 270W TDP.\n"
            "- AWS Graviton3 (ARM64 Neoverse-V1):\n"
            "  * Batch encryption (1 MB blocks): 3,100 MB/s throughput; consistent 2.6 GHz clock without thermal downclocking.\n"
            "  * Single transaction (4 KB payload): p99 latency = 2.1 ms (50% lower than Intel); dedicated L2 cache (1MB per core) minimizes L3 thrashing.\n"
            "  * Power consumption: ~100W per socket; cost per core-hour is 28% lower."
        ),
        expected_output_format="Markdown document with sections: '### Microarchitectural Performance Reconciliation', '### Cost and Efficiency Trade-offs', and '### Deployment Strategy Recommendation'.",
        reference_answer=(
            "### Microarchitectural Performance Reconciliation\n"
            "The benchmark divergence stems from differing microarchitectural vector execution units and cache topologies:\n"
            "1. Throughput Advantage on Intel: AVX-512 processes 512-bit vector registers per instruction cycle, delivering a 55% throughput advantage (4,800 MB/s vs 3,100 MB/s) on large 1 MB contiguous blocks. However, heavy AVX-512 execution triggers thermal downclocking (3.0 GHz down to 2.4 GHz), penalizing non-vectorized instructions.\n"
            "2. Latency Advantage on Graviton3: On single 4 KB transactions, vector width is secondary to cache hierarchy and clock stability. Graviton3's large private 1 MB L2 cache per core avoids L3 contention and cache misses, while the lack of frequency throttling maintains deterministic instruction execution, cutting p99 latency in half (2.1 ms vs 4.2 ms).\n\n"
            "### Cost and Efficiency Trade-offs\n"
            "- Energy Efficiency: Graviton3 delivers ~31 MB/s per Watt compared to Intel's ~17.7 MB/s per Watt (75% higher energy efficiency).\n"
            "- Cloud Unit Economics: Graviton3 provides a 28% lower per-core hour pricing, making small-payload API workloads substantially more economical on ARM64.\n\n"
            "### Deployment Strategy Recommendation\n"
            "Implement a tiered heterogeneous workload placement:\n"
            "1. Edge/API Ingestion Tier: Deploy user-facing, low-latency REST endpoints on AWS Graviton3 instances (c7g) to leverage 2.1 ms p99 response times and 28% lower compute costs.\n"
            "2. Bulk Asynchronous Processing Tier: Route offline batch processing and heavy data warehouse block encryption to Intel Xeon instances (c6i) where raw 512-bit vector density maximizes total pipeline throughput."
        ),
        deterministic_constraints={
            "required_sections": ["### Microarchitectural Performance Reconciliation", "### Cost and Efficiency Trade-offs", "### Deployment Strategy Recommendation"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["winner is obvious", "always use Intel"],
        },
        rubric_criteria={
            "correctness": "Accurately reconciles AVX-512 512-bit vector width and downclocking against Graviton3 private L2 cache, latency numbers (2.1 vs 4.2 ms), and power/cost economics.",
            "completeness": "Synthesizes microarchitecture, power/cost efficiency, and concrete hybrid deployment routing.",
            "coherence": "Rigorous hardware systems prose with logical justification.",
            "relevance": "Direct focus on microarchitectural performance drivers."
        },
        constraints_and_assumptions="Assume standard production cloud instance pricing and operational environments.",
        complexity_rationale="Moderate complexity (Level 2): Multi-dimensional technical synthesis reconciling microarchitectural instruction sets, cache latencies, and operational economics.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=15,
        domain="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Multi-Cloud Egress Cost and Networking Architecture Trade-Off Synthesis",
        prompt="Synthesize network engineering telemetry and billing reports to reconcile two competing multi-cloud interconnection designs: AWS Direct Connect with Transit Gateway versus Cloudflare Magic Transit with GRE Tunnels. Reconcile data transfer charges, SLA reliability, MTU encapsulation overhead, and operational complexity.",
        input_material=(
            "Architecture Proposals:\n"
            "- Option 1: AWS Direct Connect (DX) + Transit Gateway (TGW):\n"
            "  * Fixed port fee: $0.30/hr for 10 Gbps ($216/month per port, 2 ports required for HA = $432/mo).\n"
            "  * Data transfer out (DTO): $0.02/GB discounted rate via DX (vs $0.09/GB internet egress).\n"
            "  * TGW processing fee: $0.02/GB.\n"
            "  * Total egress cost = $0.04/GB.\n"
            "  * MTU: Full jumbo frames supported (9,001 bytes). SLA: 99.99%.\n"
            "- Option 2: Cloudflare Magic Transit via IPsec/GRE over Public Internet:\n"
            "  * Fixed subscription: $3,500/month flat enterprise fee.\n"
            "  * AWS internet egress charge: $0.09/GB (standard AWS egress).\n"
            "  * Cloudflare processing/transit fee: $0.00 (unmetered traffic within subscription).\n"
            "  * MTU: Restricted to 1,476 bytes due to 24-byte GRE encapsulation over standard 1,500-byte internet MTU, requiring TCP MSS clamping.\n"
            "  * SLA: 100% uptime SLA with built-in DDoS mitigation.\n"
            "- Workload Traffic Profile: 80 TB monthly outbound egress traffic."
        ),
        expected_output_format="Markdown document with sections: '### Financial Cost Model at Scale', '### Network Performance & MTU Constraints', and '### Strategic Recommendation'.",
        reference_answer=(
            "### Financial Cost Model at Scale\n"
            "At 80 TB (80,000 GB) monthly egress volume:\n"
            "1. Option 1 (AWS Direct Connect + TGW):\n"
            "   - Fixed Ports (2x 10G HA): $432/mo\n"
            "   - Data Transfer Out: 80,000 GB * $0.02/GB = $1,600\n"
            "   - TGW Processing: 80,000 GB * $0.02/GB = $1,600\n"
            "   - Total Monthly Cost = $432 + $1,600 + $1,600 = $3,632/month.\n"
            "2. Option 2 (Cloudflare Magic Transit):\n"
            "   - Fixed Enterprise Fee: $3,500/mo\n"
            "   - AWS Public Internet Egress: 80,000 GB * $0.09/GB = $7,200\n"
            "   - Total Monthly Cost = $3,500 + $7,200 = $10,700/month.\n"
            "Financial Conclusion: AWS Direct Connect is nearly 3x cheaper ($3,632 vs $10,700) at 80 TB because Cloudflare cannot eliminate AWS's steep $0.09/GB public internet egress tariff.\n\n"
            "### Network Performance & MTU Constraints\n"
            "- Packet Fragmentation: Option 2 introduces GRE encapsulation, shrinking effective MTU from 1,500 to 1,476 bytes. This mandates TCP MSS clamping (to 1,436 bytes), increases packet overhead by ~1.6%, and risks path MTU blackholes.\n"
            "- Jumbo Frames: Option 1 supports 9,001-byte jumbo frames end-to-end, slashing CPU packet processing overhead on high-throughput database replication.\n"
            "- Security & DDoS: Cloudflare includes L3/L4 anycast DDoS mitigation, whereas Direct Connect relies purely on AWS Shield.\n\n"
            "### Strategic Recommendation\n"
            "Adopt Option 1 (AWS Direct Connect + TGW). It provides substantial annual savings ($84,816 lower annual cost), avoids packet fragmentation via native jumbo frame support, and establishes private physical peering."
        ),
        deterministic_constraints={
            "required_sections": ["### Financial Cost Model at Scale", "### Network Performance & MTU Constraints", "### Strategic Recommendation"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["free internet", "unlimited bandwidth"],
        },
        rubric_criteria={
            "correctness": "Accurately computes both cost totals ($3,632 vs $10,700) at 80 TB, identifies AWS public egress ($0.09/GB) as the cost driver for Option 2, and explains GRE 1,476 MTU / MSS clamping.",
            "completeness": "Covers exact cost arithmetic, packet header overheads, MTU constraints, and justified selection.",
            "coherence": "Structured financial and network architecture analysis.",
            "relevance": "Direct evaluation of provided options without introducing unmentioned cloud providers."
        },
        constraints_and_assumptions="Assume standard AWS billing calculations and 80 TB monthly egress.",
        complexity_rationale="Moderate complexity (Level 2): Multi-variable network systems synthesis integrating financial modeling, encapsulation overheads, and reliability trade-offs.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=16,
        domain="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="SAST and DAST Security Vulnerability Report Reconciliation",
        prompt="Reconcile and synthesize conflicting vulnerability findings from Static Application Security Testing (SAST - SonarQube) and Dynamic Application Security Testing (DAST - OWASP ZAP) executed against an e-commerce payment microservice. Differentiate true positives from false positives, assess exploitability in the production runtime context, and generate a prioritized vulnerability remediation plan.",
        input_material=(
            "Vulnerability Reports:\n"
            "1. Finding A - SQL Injection (SAST):\n"
            "   - SonarQube flags `user_repository.py:line 84`: String formatting detected in SQL query: `query = f'SELECT * FROM users WHERE email = {sanitized_input}'`.\n"
            "   - DAST result: OWASP ZAP automated SQLi probes (single quote, blind sleep 5, boolean true) all returned HTTP 400 or HTTP 200 with no SQL errors or timing delays.\n"
            "2. Finding B - Cross-Site Scripting (XSS) (DAST):\n"
            "   - OWASP ZAP flags Reflected XSS on `/search?q=<script>alert(1)</script>`: Target returned script payload inside `<div id='results'>...</div>`.\n"
            "   - SAST result: SonarQube reported zero XSS issues in backend templates.\n"
            "3. Runtime Context: The frontend is a Single Page Application using React 18 with automatic JSX context escaping. The backend API returns raw JSON without HTML encoding. The search endpoint returns `{'query': q, 'items': [...]}`."
        ),
        expected_output_format="Markdown document with sections: '### Discrepancy Reconciliation & True Positive Assessment', '### Runtime Context & Exploitability Analysis', and '### Remediation Roadmap'.",
        reference_answer=(
            "### Discrepancy Reconciliation & True Positive Assessment\n"
            "1. Finding A (SQLi): TRUE POSITIVE (Severe latent risk) despite negative DAST scan.\n"
            "   - Reason: The backend code executes raw f-string concatenation `f'SELECT * FROM users WHERE email = {sanitized_input}'`. Even if a custom sanitizer currently blocks naive ZAP payloads, manual sanitization is fragile and violates secure coding standards. Parameterized queries (`cursor.execute(..., (email,))`) are mandatory. DAST failed to exploit it due to sanitizer edge-case mismatch, but the architectural flaw remains critical.\n"
            "2. Finding B (XSS): FALSE POSITIVE in production context.\n"
            "   - Reason: DAST detected the unencoded payload in the raw HTTP response body because the backend JSON API echoes the query. However, SAST detected no backend template rendering because no server-side templates exist. In the frontend, React 18 renders values via JSX (`<div>{data.query}</div>`), which automatically HTML-entity-escapes strings before inserting into the DOM. Unless `dangerouslySetInnerHTML` is used, the script cannot execute in the browser.\n\n"
            "### Runtime Context & Exploitability Analysis\n"
            "- Finding A is critical because an attacker bypassing the regex sanitizer gains direct arbitrary SQL execution against customer data.\n"
            "- Finding B poses negligible exploitability unless an API client naively renders raw JSON into innerHTML.\n\n"
            "### Remediation Roadmap\n"
            "1. Priority 1 (Immediate / P0): Refactor `user_repository.py` to use native database parameterized queries (prepared statements), completely eliminating string formatting.\n"
            "2. Priority 2 (P1): Audit frontend search component to verify absence of `dangerouslySetInnerHTML`.\n"
            "3. Priority 3 (P2): Configure Content Security Policy (CSP) headers (`default-src 'self'`) as defense-in-depth against reflected input."
        ),
        deterministic_constraints={
            "required_sections": ["### Discrepancy Reconciliation & True Positive Assessment", "### Runtime Context & Exploitability Analysis", "### Remediation Roadmap"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["sonar is broken", "zap is useless"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies SQLi as a true positive requiring parameterized queries and XSS as an API/client context artifact safely neutralized by React JSX escaping.",
            "completeness": "Covers both findings, explains why static and dynamic tools disagreed, evaluates runtime exploitability, and orders remediation by priority.",
            "coherence": "Structured application security analysis adhering to OWASP/CWE standards.",
            "relevance": "Direct focus on the specific findings and runtime architecture."
        },
        constraints_and_assumptions="Assume React 18 client-side rendering with standard JSX escaping rules.",
        complexity_rationale="Moderate complexity (Level 2): Multi-source security analysis synthesizing static code telemetry, dynamic penetration testing results, and runtime architectural context.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=17,
        domain="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Zero-Downtime Database Migration Strategy under Transactional Load",
        prompt="Synthesize an operational migration strategy for altering a high-throughput PostgreSQL table (15,000 transactions/sec) containing 50,000,000 rows. Reconcile database lock mechanisms (`ACCESS EXCLUSIVE` vs `SHARE UPDATE EXCLUSIVE`), replication lag hazards, and application compatibility using the Expand and Contract (Parallel Run) migration pattern.",
        input_material=(
            "Operational Challenge:\n"
            "- Table: `orders` (50M rows, ~35 GB).\n"
            "- Schema Change: Split single column `shipping_address TEXT` into structured JSONB column `address_details JSONB`.\n"
            "- Constraint: Table receives 15,000 writes/sec 24/7. Maximum allowable query lock queue time is 500 ms (exceeding 500 ms triggers connection queue backup and frontend cascading failure).\n"
            "- Naive attempt: `ALTER TABLE orders ADD COLUMN address_details JSONB; UPDATE orders SET address_details = ...` was rejected because the table-wide UPDATE locks rows and generates massive WAL volume, destabilizing read replicas."
        ),
        expected_output_format="Markdown document with sections: '### Locking Mechanisms and Risk Diagnosis', '### The Expand/Contract Phased Migration Blueprint', and '### Operational Guardrails and Rollback Criteria'.",
        reference_answer=(
            "### Locking Mechanisms and Risk Diagnosis\n"
            "1. Lock Hazard: A naive `ALTER TABLE ... ADD COLUMN` requires an `ACCESS EXCLUSIVE` lock. While adding a nullable column without a default is metadata-only in modern PostgreSQL, any concurrent long-running query queues behind the DDL, rapidly blocking all 15,000 writes/sec and exhausting connection pools.\n"
            "2. WAL and Replication Thrashing: Executing a single bulk `UPDATE orders SET address_details = ...` rewrites 50,000,000 row tuples (due to MVCC), generating ~40 GB of write-ahead logs (WAL). This overwhelms replication bandwidth, sending replica lag past acceptable thresholds and stalling read traffic.\n\n"
            "### The Expand/Contract Phased Migration Blueprint\n"
            "- Phase 1 (Expand - Schema): Add nullable `address_details JSONB` with an aggressive `lock_timeout = '200ms'`. Retry in a loop until immediate lock acquisition succeeds without stalling incoming transactions.\n"
            "- Phase 2 (Expand - Dual Writing): Deploy application update that reads `shipping_address` but dual-writes new records to both `shipping_address` and `address_details`.\n"
            "- Phase 3 (Backfill): Run an asynchronous, throttle-controlled background worker backfilling historical records in batches of 2,000 rows (`WHERE address_details IS NULL LIMIT 2000`), sleeping 50 ms between batches to keep replica lag < 50 ms.\n"
            "- Phase 4 (Contract - Application): Once backfill is 100% complete, deploy application update switching all reads and writes exclusively to `address_details`.\n"
            "- Phase 5 (Contract - Schema): Drop old column `shipping_address` (or mark unused) during an off-peak maintenance window with `lock_timeout`.\n\n"
            "### Operational Guardrails and Rollback Criteria\n"
            "- Lock Timeout: Enforce `SET lock_timeout = '200ms'` on all DDL statements.\n"
            "- Backfill Throttling: Pause background backfill immediately if replication lag exceeds 100 ms or CPU utilization exceeds 75%.\n"
            "- Rollback Strategy: Dual writing ensures zero data loss; if Phase 4 encounters anomalies, application immediately switches read traffic back to `shipping_address` without schema rollback."
        ),
        deterministic_constraints={
            "required_sections": ["### Locking Mechanisms and Risk Diagnosis", "### The Expand/Contract Phased Migration Blueprint", "### Operational Guardrails and Rollback Criteria"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["schedule downtime", "stop all traffic"],
        },
        rubric_criteria={
            "correctness": "Accurately details PostgreSQL lock_timeout safeguards, MVCC bulk UPDATE write hazards, and the complete 5-stage Expand/Contract migration pattern.",
            "completeness": "Covers lock mechanisms, replication lag, dual-writing, batched background backfilling, and rollback procedures.",
            "coherence": "Structured engineering blueprint adhering to high-scale database reliability practices.",
            "relevance": "Strict focus on high-throughput PostgreSQL zero-downtime operations."
        },
        constraints_and_assumptions="Assume PostgreSQL 14+ with streaming replication replicas.",
        complexity_rationale="Moderate complexity (Level 2): Advanced database systems engineering synthesizing concurrency locks, replication telemetry, and phased software deployment patterns.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=48,
        domain="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Enterprise Identity Federation Reconciliation - SAML 2.0 vs OIDC/OAuth2",
        prompt="Synthesize enterprise security requirements and protocol specifications to reconcile a corporate identity federation dilemma. The enterprise must bridge legacy on-premises Active Directory Federation Services (ADFS) supporting SAML 2.0 with a modern mobile/cloud application ecosystem supporting OpenID Connect (OIDC) and OAuth 2.0. Formulate an identity broker architecture reconciling XML signatures with JWT validation, session lifecycles, and authorization flows.",
        input_material=(
            "Identity Architecture Landscape:\n"
            "- Enterprise Legacy: 35,000 corporate employees authenticated via on-premises ADFS. ADFS emits SAML 2.0 XML Assertions signed with RSA-SHA256 containing user attributes and group memberships (`Role` claims).\n"
            "- Modern Cloud Fleet: 12 cloud-native microservices and iOS/Android mobile clients. Mobile clients cannot reliably process heavy XML SAML POST bindings and lack browser cookie stores for session persistence.\n"
            "- Security Mandate: End-to-end Single Sign-On (SSO) with Multi-Factor Authentication (MFA), central authorization token revocation, and zero credential exposure to mobile clients."
        ),
        expected_output_format="Markdown document with sections: '### Protocol Incompatibility Matrix', '### Identity Broker Architecture Pattern', and '### Security Lifecycle and Token Validation'.",
        reference_answer=(
            "### Protocol Incompatibility Matrix\n"
            "- SAML 2.0: Heavy XML-based protocol using XML Digital Signatures (XMLDSig). Relies on browser-based HTTP POST / Artifact bindings and browser session cookies. Ill-suited for native mobile apps due to lack of standard cookie management, complex XML parsing overhead, and brittle mobile browser redirects.\n"
            "- OIDC / OAuth 2.0: Lightweight JSON-based protocol utilizing JSON Web Tokens (JWT / JWS / JWE). Purpose-built for REST APIs, Single Page Applications, and native mobile devices using PKCE (Proof Key for Code Exchange) authorization flows.\n\n"
            "### Identity Broker Architecture Pattern\n"
            "Implement an Identity Broker / Protocol Gateway (e.g. Keycloak, Okta, or AWS Cognito) acting as an intermediary facade:\n"
            "1. Upstream (Enterprise IDP): The Broker acts as a standard SAML 2.0 Service Provider (SP) federated with corporate ADFS.\n"
            "2. Downstream (Clients & APIs): The Broker acts as an OpenID Connect Identity Provider (OP) and OAuth 2.0 Authorization Server for modern cloud microservices and mobile apps.\n"
            "3. Authentication Flow: Native mobile apps initiate an Authorization Code Flow with PKCE. The broker redirects the user to ADFS via SAML 2.0. Upon successful SAML authentication, the broker translates SAML XML claims into signed, compact OIDC JWT ID and Access Tokens (`RS256`).\n\n"
            "### Security Lifecycle and Token Validation\n"
            "- Token Verification: Backend microservices validate JWT signatures locally using cached JWKS (JSON Web Key Set) public keys without querying ADFS, eliminating network latency.\n"
            "- Session & Revocation: Mobile apps store refresh tokens in secure hardware enclaves (iOS Keychain / Android Keystore). Global session revocation at the broker invalidates refresh tokens, terminating microservice access within the short (5-15 min) JWT lifespan."
        ),
        deterministic_constraints={
            "required_sections": ["### Protocol Incompatibility Matrix", "### Identity Broker Architecture Pattern", "### Security Lifecycle and Token Validation"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["basic auth", "store password in app"],
        },
        rubric_criteria={
            "correctness": "Accurately details SAML XML vs OIDC JWT trade-offs, defines the Identity Broker translation layer, specifies Authorization Code Flow with PKCE, and details JWKS token verification.",
            "completeness": "Covers protocol comparison, gateway mediation pattern, mobile token security, and session revocation.",
            "coherence": "Structured enterprise security architecture narrative.",
            "relevance": "Direct focus on identity federation without tangential IAM marketing."
        },
        constraints_and_assumptions="Assume standard OAuth 2.0 PKCE and SAML 2.0 Web Browser SSO profiles.",
        complexity_rationale="Moderate complexity (Level 2): Enterprise security systems synthesis reconciling legacy XML SAML protocols with modern JSON/JWT cloud authentication standards.",
        human_verification_flag=True,
    ))

    # =========================================================================
    # CELL 6: Synthesis & Summarization - High Complexity (Level 3)
    # Calibration: Tasks 18, 19, 20 | Held-Out: Tasks 49, 50
    # =========================================================================

    tasks.append(create_task(
        task_index=18,
        domain="Synthesis & Summarization",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Architectural Synthesis: Event-Driven CQRS vs Event Sourcing for Financial Ledgers",
        prompt="Perform a deep comparative architectural synthesis evaluating Command Query Responsibility Segregation (CQRS) with standard state-mutation persistence versus full Event Sourcing (ES) for a core banking ledger system. Reconcile regulatory audit compliance (SOX, IFRS 9), reconciliation and replayability, snapshotting strategies, eventual consistency read-model lag, and dual-write dual-commit failure modes. Deliver a strategic architectural decision record (ADR).",
        input_material=(
            "Banking Requirements & Technical Landscape:\n"
            "- Domain: Multi-currency general ledger processing 25,000 financial entries/sec at peak.\n"
            "- Auditability Mandate: Every balance change must have immutable, non-repudiable lineage explaining who, why, and when. Account balances must be deterministically reconstructible as of any arbitrary historical microsecond ($t_{hist}$).\n"
            "- Performance SLA: Querying current account balance must complete with p99 < 10 ms. End-of-day balance reconciliations must balance to $0.00 zero-drift error across 200,000,000 accounts.\n"
            "- Dilemma: Traditional RDBMS with audit log triggers causes intense table contention; naive Event Sourcing risks event store bloat and projection replay lag."
        ),
        expected_output_format="Markdown document with sections: '### Architectural Comparison Matrix', '### Ledger Consistency & Replay Mechanics', '### Dual-Write Hazards & Outbox Pattern', and '### Final Architectural Decision Record'.",
        reference_answer=(
            "### Architectural Comparison Matrix\n"
            "| Evaluation Vector | CQRS with State Persistence | Full Event Sourcing (ES + CQRS) |\n"
            "|---|---|---|\n"
            "| State Representation | Mutable row in `accounts` table with trigger-based audit log | Append-only immutable stream of delta events (`AccountCreated`, `FundsCredited`, `FundsDebited`) |\n"
            "| Historical Temporal Query ($t_{hist}$) | Extremely expensive; requires reversing audit log diffs or maintaining snapshot tables | Native capability; fold/project events from genesis up to $t_{hist}$ |\n"
            "| Concurrency Model | Pessimistic / Optimistic locking on account balance rows | Optimistic concurrency control via stream sequence version numbers (`expected_version = N`) |\n"
            "| Write Throughput | Row contention on high-frequency accounts (e.g. corporate treasury accounts) | Append-only sequential writes to event log, maximizing IOPS |\n"
            "| Audit & Compliance (SOX) | Audit log is secondary and can get out of sync with actual state mutations | The event stream IS the source of truth; zero possibility of discrepancy |\n\n"
            "### Ledger Consistency & Replay Mechanics\n"
            "1. Event Sourcing Foundation: Financial ledgers are inherently temporal and additive (double-entry bookkeeping). Full Event Sourcing aligns mathematically with accounting science. State is derived: $S_t = \\text{fold}(S_0, E_{1..t})$.\n"
            "2. Snapshotting Optimization: Replaying 100,000 events to compute a balance violates the 10 ms SLA. We implement rolling snapshots every 1,000 events or end-of-day. A balance query loads the latest snapshot $S_{snap}$ and replays only subsequent events $E_{snap+1..now}$, achieving < 3 ms retrieval.\n"
            "3. Projection Lag: Read projections in CQRS are eventually consistent. For financial transactions where a customer attempts to withdraw immediately after deposit, command handlers must NOT read from asynchronous read projections; command handlers must hydrate state directly from the authoritative event stream to enforce invariant checks (e.g. balance >= withdrawal).\n\n"
            "### Dual-Write Hazards & Outbox Pattern\n"
            "Writing to an Event Store and publishing to a message broker (e.g. Kafka) risks dual-write split brain if one fails. We enforce the Transactional Outbox Pattern: events are atomically written to the database event store table within the primary ACID transaction. A dedicated transaction log tailer (Debezium / CDC) publishes committed events to Kafka with at-least-once delivery, guaranteeing downstream projection fidelity.\n\n"
            "### Final Architectural Decision Record\n"
            "- Decision: Adopt Full Event Sourcing paired with CQRS.\n"
            "- Rationale: Full ES natively satisfies SOX/IFRS 9 auditability and arbitrary point-in-time reconstruction. Snapshotting and in-memory event stream hydration satisfy the 10 ms latency SLA, while the Transactional Outbox eliminates distributed commit anomalies."
        ),
        deterministic_constraints={
            "required_sections": ["### Architectural Comparison Matrix", "### Ledger Consistency & Replay Mechanics", "### Dual-Write Hazards & Outbox Pattern", "### Final Architectural Decision Record"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["simple decision", "standard CRUD is enough"],
        },
        rubric_criteria={
            "correctness": "Accurately contrasts CQRS vs ES, formalizes state reconstruction formula, explains snapshotting to achieve <10ms SLA, details command-side hydration to avoid projection lag bugs, and specifies the Transactional Outbox Pattern.",
            "completeness": "Covers comparative matrix, ledger replay math, snapshotting, consistency hazards, and formal ADR recommendations.",
            "coherence": "Flawless enterprise financial systems architecture reasoning.",
            "relevance": "Strict focus on high-throughput ledger domain constraints."
        },
        constraints_and_assumptions="Assume strict financial audit compliance rules (SOX, IFRS 9) and double-entry bookkeeping principles.",
        complexity_rationale="High complexity (Level 3): Comprehensive architectural synthesis evaluating complex distributed data patterns, temporal stream processing, and financial consistency invariants.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=19,
        domain="Synthesis & Summarization",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Research Synthesis: Speculative Decoding Performance in Large Language Model Inference",
        prompt="Synthesize empirical research findings across multiple papers on Speculative Decoding for Large Language Models (LLMs). Reconcile the theoretical speedup models (Leviathan et al.) with real-world serving engine constraints (vLLM, TensorRT-LLM). Analyze how draft model acceptance rate (alpha), draft length (gamma), target-to-draft latency ratios, and KV-cache memory bandwidth contention dictate true wall-clock acceleration.",
        input_material=(
            "Empirical Benchmark Digest:\n"
            "- Leviathan et al. Theoretical Model: Speedup $\\beta = \\frac{1 - \\alpha^{\\gamma+1}}{(1 - \\alpha)(\\gamma + 1)} \\times \\dots$, predicting 2.5x - 3.0x speedups with $\\alpha \\approx 0.7$ and $\\gamma = 5$.\n"
            "- Production Telemetry (70B Target LLaMA-3 + 8B Draft LLaMA-3 on 8x H100 SXM5):\n"
            "  * Single-user batch size = 1: Observed speedup = 2.1x (latency dropped from 28 ms/token to 13.3 ms/token; $\\alpha = 0.72$).\n"
            "  * Multi-tenant batch size = 64: Observed speedup dropped to 0.95x (a 5% SLOWDOWN relative to standard autoregressive decoding!).\n"
            "  * Memory bandwidth: At BS=64, GPU HBM3 memory bandwidth reaches 98% saturation during target model verification, while drafting phase adds redundant memory passes."
        ),
        expected_output_format="Markdown document with sections: '### Theoretical Speedup vs Empirical Reality', '### Batch Size Inversion and Memory Bandwidth Saturation', and '### Production Serving Deployment Blueprint'.",
        reference_answer=(
            "### Theoretical Speedup vs Empirical Reality\n"
            "1. Mathematical Model: Speculative decoding leverages a smaller draft model to generate $\\gamma$ speculative tokens sequentially, followed by a single parallel target model verification forward pass. Under zero-cost drafting and batch size 1, speedup scales with acceptance rate $\\alpha$: expected accepted tokens per step $\\mathbb{E}[N] = \\frac{1 - \\alpha^{\\gamma+1}}{1 - \\alpha}$.\n"
            "2. Single-Request Regimes: At batch size 1, inference is strictly memory-bandwidth bound (reading weights for every token takes ~95% of time, compute units idle). The target model verifies $\\gamma+1$ tokens in a single memory-read pass, turning idle compute into wall-clock speedup (2.1x measured).\n\n"
            "### Batch Size Inversion and Memory Bandwidth Saturation\n"
            "The critical synthesis is why multi-tenant batch serving (BS=64) experiences a performance inversion (0.95x slowdown):\n"
            "1. Transition to Compute-Bound Regime: As batch size increases, arithmetic intensity rises linearly. The GPU shifts from memory-bandwidth bound to compute bound.\n"
            "2. KV-Cache & Verification Overhead: Target model parallel verification requires computing attention for variable-length tree/candidate tokens across 64 concurrent streams, saturating Tensor Cores.\n"
            "3. Draft Model Cumulative Cost: Running the 8B draft model 5 times per step consumes significant HBM bandwidth and execution cycles. When the GPU is already compute-saturated, the draft overhead outweighs the savings of verification, resulting in net negative throughput.\n\n"
            "### Production Serving Deployment Blueprint\n"
            "1. Dynamic Speculation Gating: Enable speculative decoding dynamically based on active queue concurrency. Use speculation when batch size < 8; disable speculation and switch to pure batched autoregression when queue depth exceeds saturation thresholds.\n"
            "2. Speculative Architecture Selection: Replace separate autoregressive draft models (e.g. 8B) with single-model draft heads (e.g. Medusa, Eagle) that share target model representations and eliminate draft model weight-loading bandwidth."
        ),
        deterministic_constraints={
            "required_sections": ["### Theoretical Speedup vs Empirical Reality", "### Batch Size Inversion and Memory Bandwidth Saturation", "### Production Serving Deployment Blueprint"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["magic speedup", "works everywhere"],
        },
        rubric_criteria={
            "correctness": "Accurately reconciles memory-bandwidth vs compute-bound regimes, mathematically explains alpha/gamma dynamics, explains the batch-size 64 speedup inversion (0.95x), and proposes dynamic gating / speculative heads.",
            "completeness": "Covers theoretical math, hardware saturation mechanics, multi-tenant serving degradation, and architectural remedies.",
            "coherence": "High-level machine learning systems research prose.",
            "relevance": "Strict focus on LLM inference mechanics and hardware telemetry."
        },
        constraints_and_assumptions="Assume standard transformer architecture inference on modern GPU accelerators.",
        complexity_rationale="High complexity (Level 3): Deep technical synthesis of machine learning theoretical algorithms with microarchitectural GPU memory bandwidth and production serving dynamics.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=20,
        domain="Synthesis & Summarization",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Disaster Recovery and Multi-Region Active-Active Synchronization under Strict SLAs",
        prompt="Synthesize a comprehensive disaster recovery and data synchronization blueprint for a global mission-critical payment network. Reconcile asynchronous vs synchronous replication, the CAP theorem constraints, Recovery Point Objective (RPO = 0), Recovery Time Objective (RTO < 30 seconds), cross-region fiber speed-of-light latencies, and split-brain resolution protocols across three continental regions (US-East, US-West, EU-Central).",
        input_material=(
            "Operational Constraints:\n"
            "- Regions: Region A (US-East / N. Virginia), Region B (US-West / Oregon - 70 ms round-trip time RTT), Region C (EU-Central / Frankfurt - 110 ms RTT to US-East, 150 ms RTT to US-West).\n"
            "- Business Requirements: RPO = 0 (Zero committed transaction data loss allowed under any regional catastrophic failure); RTO < 30 seconds (Automated failover without human intervention).\n"
            "- Workload: 10,000 payment transactions/sec distributed globally."
        ),
        expected_output_format="Markdown document with sections: '### The RPO=0 Latency Paradox and Quorum Design', '### Active-Active Multi-Region Data Topology', '### Automated Failover Protocol (RTO < 30s)', and '### Split-Brain Elimination Architecture'.",
        reference_answer=(
            "### The RPO=0 Latency Paradox and Quorum Design\n"
            "1. Physical Constraint: Speed-of-light in fiber enforces minimum round-trip times (RTT): US-East to US-West is ~70 ms. By the FLP Impossibility and CAP theorem, achieving $RPO = 0$ requires synchronous replication before transaction commit acknowledgment. Asynchronous replication guarantees data loss ($RPO > 0$) if a primary region is destroyed.\n"
            "2. Quorum Consensus Solution: Distribute a multi-region Raft or Spanner-style Paxos consensus cluster across the three regions with 5 voting replicas (e.g. 2 in US-East, 2 in US-West, 1 in EU-Central). A write commit requires a majority quorum of 3 replicas. By committing to 2 local nodes in US-East and 1 node in US-West, the commit latency is bound to the fastest inter-region path (~70 ms), satisfying $RPO = 0$ with zero data loss upon single-region destruction.\n\n"
            "### Active-Active Multi-Region Data Topology\n"
            "- Geographic Sharding: Partition customer accounts by domicile region (e.g. European cardholders master in EU-Central, North American cardholders master in US-East). Each partition maintains synchronous consensus quorums.\n"
            "- Cross-Partition Transactions: Execute multi-region payments via Two-Phase Commit (2PC) over Paxos consensus groups, ensuring serializable isolation without global write locks.\n\n"
            "### Automated Failover Protocol (RTO < 30s)\n"
            "1. Health Probing: Deploy decentralized heartbeat monitors across all three regions using 2-second interval gossip protocols.\n"
            "2. Leader Deposition: If Region A goes completely dark, surviving nodes in Region B and C (3 of 5 nodes = 60% majority) detect heartbeat loss within 6 seconds.\n"
            "3. Quorum Election: Nodes elect a new leader in Region B within 2 seconds.\n"
            "4. Anycast BGP Routing Shift: Route DNS / BGP Anycast routes away from Region A to Region B. Global traffic rerouting stabilizes in < 15 seconds. Total elapsed time ~23 seconds, successfully satisfying $RTO < 30s$.\n\n"
            "### Split-Brain Elimination Architecture\n"
            "Split-brain is provably impossible because consensus requires a strict mathematical majority ($N/2 + 1 = 3/5$). An isolated partitioned region containing only 2 nodes cannot achieve 3 votes and automatically drops into read-only fencing mode, preventing divergent data forks."
        ),
        deterministic_constraints={
            "required_sections": ["### The RPO=0 Latency Paradox and Quorum Design", "### Active-Active Multi-Region Data Topology", "### Automated Failover Protocol (RTO < 30s)", "### Split-Brain Elimination Architecture"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["instant replication", "zero latency"],
        },
        rubric_criteria={
            "correctness": "Accurately reconciles speed-of-light RTT with synchronous quorum replication to achieve RPO=0, specifies 3-of-5 majority quorum across regions, designs automated failover under 30s, and proves mathematical impossibility of split-brain.",
            "completeness": "Covers physical latency limits, Paxos/Raft consensus topology, automated failure detection timeline, and split-brain fencing.",
            "coherence": "Rigorous distributed systems and business continuity architecture.",
            "relevance": "Strict focus on mission-critical multi-region payment systems."
        },
        constraints_and_assumptions="Assume standard transoceanic fiber latency baselines and Byzantine-free crash-recovery fault model.",
        complexity_rationale="High complexity (Level 3): Deep distributed systems synthesis balancing physical latency invariants against stringent RPO=0 / RTO<30s disaster recovery mandates.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=49,
        domain="Synthesis & Summarization",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Heterogeneous AI Cluster Orchestration: Slurm vs Kubernetes under Fractional GPU Sharing",
        prompt="Perform a comprehensive architectural trade-off synthesis evaluating Slurm Workload Manager versus Kubernetes with NVIDIA GPU Operator and dynamic time-slicing/MIG for enterprise AI cluster orchestration. Reconcile long-running distributed model pre-training jobs (MPI/NCCL) with dynamic interactive microservice inference workloads across a shared fleet of 512 NVIDIA H100 GPUs.",
        input_material=(
            "Cluster Workload Demands:\n"
            "- Workload 1: Large Foundation Model Pre-training. Demands gang-scheduling, topology-aware placement on InfiniBand leaf switches, bare-metal low-jitter execution, runs for 3 weeks continuously, failure of 1 node requires checkpoint restart.\n"
            "- Workload 2: Enterprise RAG and Microservice Inference. Demands fractional GPU allocation (MIG or time-slicing), horizontal autoscaling (HPA) within seconds based on HTTP request concurrency, REST health probing, and zero downtime rolling rollouts.\n"
            "- Current Dilemma: AI researchers demand Slurm for high-performance MPI gang-scheduling; platform engineering demands Kubernetes for GitOps, container portability, and ingress routing."
        ),
        expected_output_format="Markdown document with sections: '### Architectural Paradigm Comparison', '### Fractional GPU Scheduling and Network Fabric Analysis', and '### Converged Dual-Plane Infrastructure Strategy'.",
        reference_answer=(
            "### Architectural Paradigm Comparison\n"
            "| Feature | Slurm Workload Manager | Kubernetes (K8s) + Cloud Native |\n"
            "|---|---|---|\n"
            "| Scheduling Paradigm | HPC Batch Queuing; native gang-scheduling, topology-aware rack placement | Desired-state reconciliation loop; individual pod scheduling (default scheduler lacks native gang-scheduling) |\n"
            "| MPI / NCCL Distributed Training | First-class native support via `srun` and PMIx; near-zero kernel jitter | Requires specialized operators (Kubeflow MPI Operator, Volcano, or Kueue) with higher orchestration complexity |\n"
            "| Service Lifecycle & Ingress | Incapable of serving long-running microservices, L7 ingress, or dynamic HTTP routing | Industry standard for microservices, Envoy ingress, service mesh, and Canary rollouts |\n"
            "| Autoscaling Velocity | Static resource partitions; poor scaling velocity for bursty web traffic | Native Horizontal Pod Autoscaler (HPA) and KEDA scaling from 0 to N in seconds |\n\n"
            "### Fractional GPU Scheduling and Network Fabric Analysis\n"
            "1. Network Fabric: Foundation training requires 3.2 Tbps InfiniBand rail-optimized fabrics utilizing NCCL. Slurm natively coordinates with InfiniBand Subnet Managers. In Kubernetes, achieving equivalent performance requires secondary network CNI plugins (SR-IOV / Multus) and host device pass-through, adding severe configuration fragility.\n"
            "2. Fractional Sharing: For inference, H100 Multi-Instance GPU (MIG) partitions an H100 SXM5 into up to 7 hardware-isolated instances with dedicated compute cores and memory bandwidth. While Kubernetes natively exposes MIG instances as standard schedulable resources via the NVIDIA GPU Operator, Slurm requires complex GRES (Generic Resource Scheduling) scripts with poor runtime isolation.\n\n"
            "### Converged Dual-Plane Infrastructure Strategy\n"
            "Rather than compromising either workload, deploy a Converged Cloud-Native AI Architecture:\n"
            "1. Base Substrate: Standardize the physical cluster on Kubernetes bare-metal with NVIDIA Network Operator (RoCEv2 / InfiniBand).\n"
            "2. HPC Orchestration Overlay: Deploy `Kueue` (Kubernetes native job queue) paired with Volcano or a virtualized containerized Slurm cluster for batch training. This provides researchers with standard Slurm / `sbatch` CLI tooling while running on unified K8s nodes.\n"
            "3. Dynamic Partitioning: Dedicate 400 GPUs to dedicated full-node InfiniBand training pools; allocate 112 GPUs to MIG-enabled inference pools dynamically managed by KNative and KEDA."
        ),
        deterministic_constraints={
            "required_sections": ["### Architectural Paradigm Comparison", "### Fractional GPU Scheduling and Network Fabric Analysis", "### Converged Dual-Plane Infrastructure Strategy"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["choose only Slurm", "Kubernetes replaces all HPC"],
        },
        rubric_criteria={
            "correctness": "Accurately contrasts Slurm batch scheduling/MPI vs Kubernetes microservice lifecycle, details InfiniBand/SR-IOV/Multus network challenges, explains MIG hardware isolation, and proposes a converged platform (Kueue/Volcano/unified fabric).",
            "completeness": "Covers comparison matrix, networking/MIG trade-offs, and practical enterprise hybrid orchestration architecture.",
            "coherence": "High-level systems architecture reasoning adhering to modern high-performance computing standards.",
            "relevance": "Strict focus on H100 AI cluster orchestration."
        },
        constraints_and_assumptions="Assume NVIDIA H100 SXM5 GPUs with NVLink and InfiniBand networking.",
        complexity_rationale="High complexity (Level 3): Complex multi-domain architectural synthesis bridging traditional HPC batch scheduling with cloud-native distributed systems.",
        human_verification_flag=True,
    ))

    tasks.append(create_task(
        task_index=50,
        domain="Synthesis & Summarization",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Post-Quantum Cryptography Migration Strategy for Enterprise PKI Infrastructure",
        prompt="Synthesize a strategic transition plan for migrating an enterprise Public Key Infrastructure (PKI) and TLS termination tier from classical public-key cryptography (RSA-2048, ECDSA P-256) to NIST-standardized Post-Quantum Cryptography (PQC) algorithms (ML-KEM / Kyber for key encapsulation, ML-DSA / Dilithium for digital signatures). Reconcile certificate size expansion, network MTU packet fragmentation, TLS handshake latency spikes, and hybrid transition modes.",
        input_material=(
            "Cryptographic Landscape & Standards:\n"
            "- Classical Standards: RSA-2048 (public key: 256 bytes, signature: 256 bytes); ECDSA P-256 (public key: 64 bytes, signature: 64 bytes).\n"
            "- NIST PQC Standards:\n"
            "  * ML-KEM-768 (Kyber-768): Public key = 1,184 bytes; Ciphertext = 1,088 bytes.\n"
            "  * ML-DSA-65 (Dilithium-3): Public key = 1,952 bytes; Signature = 3,293 bytes.\n"
            "- Infrastructure Constraints: 10,000,000 active mTLS sessions daily. Standard Internet TCP Initial Window (initcwnd) = 10 packets (~14.6 KB). Internal microservices run over standard 1,500-byte MTU networks."
        ),
        expected_output_format="Markdown document with sections: '### Cryptographic Primitive Footprint Comparison', '### Network Transport and Handshake Degradation Analysis', and '### Phased Hybrid Migration Roadmap'.",
        reference_answer=(
            "### Cryptographic Primitive Footprint Comparison\n"
            "| Algorithm | Type | Public Key Size | Signature / Ciphertext Size | Total Exchange Footprint |\n"
            "|---|---|---|---|---|\n"
            "| RSA-2048 | Classical | 256 bytes | 256 bytes | 512 bytes |\n"
            "| ECDSA P-256 | Classical | 64 bytes | 64 bytes | 128 bytes |\n"
            "| ML-KEM-768 | PQC Key Encapsulation | 1,184 bytes | 1,088 bytes | 2,272 bytes (17.7x ECDSA) |\n"
            "| ML-DSA-65 | PQC Digital Signature | 1,952 bytes | 3,293 bytes | 5,245 bytes (41x ECDSA) |\n\n"
            "### Network Transport and Handshake Degradation Analysis\n"
            "1. TLS Handshake Packet Amplification: A full PQC certificate chain containing intermediate and leaf ML-DSA-65 certificates exceeds 10 KB. When combined with ML-KEM-768 key exchange parameters, the ClientHello and Certificate messages exceed the standard TCP Initial Window (`initcwnd` = 14.6 KB). This triggers additional round-trip times (RTTs) before TLS session establishment, doubling handshake latency on cross-region connections.\n"
            "2. MTU Fragmentation and Dropped Handshakes: Over standard 1,500-byte MTUs, fragmented IP packets are frequently dropped by misconfigured enterprise firewalls or middleboxes that discard IP fragments, causing catastrophic connection dropouts.\n\n"
            "### Phased Hybrid Migration Roadmap\n"
            "1. Phase 1 (Hybrid Key Exchange - Immediate): Deploy hybrid key encapsulation in TLS 1.3 (e.g. `X25519Kyber768Draft00`). This combines classical X25519 with ML-KEM-768. If the PQC algorithm is compromised, classical security holds; if quantum computers emerge, future retro-active decryption ('Harvest Now, Decrypt Later') is thwarted.\n"
            "2. Phase 2 (Certificate Compression & Intermediate Optimization): Implement RFC 8879 TLS Certificate Compression (using Brotli or Zstandard) across internal and external reverse proxies, compressing Dilithium certificates by ~30-40% to fit within TCP `initcwnd`.\n"
            "3. Phase 3 (Pure PQC Authentication): Transition internal mTLS service meshes to pure ML-DSA-65 certificates, utilizing jumbo frames (MTU 9,000) inside data centers to eliminate IP fragmentation."
        ),
        deterministic_constraints={
            "required_sections": ["### Cryptographic Primitive Footprint Comparison", "### Network Transport and Handshake Degradation Analysis", "### Phased Hybrid Migration Roadmap"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["quantum computers break everything tomorrow", "unsolvable"],
        },
        rubric_criteria={
            "correctness": "Accurately compares byte footprints across classical vs PQC (ML-KEM/Kyber, ML-DSA/Dilithium), details TCP initcwnd and IP fragmentation risks, and articulates a viable hybrid migration roadmap (X25519+ML-KEM, RFC 8879).",
            "completeness": "Covers mathematical primitive sizes, network transport hazards, certificate compression, and phased adoption phases.",
            "coherence": "Structured cryptographic engineering analysis adhering to NIST and IETF guidelines.",
            "relevance": "Strict focus on PKI and TLS transport migration."
        },
        constraints_and_assumptions="Assume NIST standardized PQC parameters (FIPS 203 ML-KEM and FIPS 204 ML-DSA).",
        complexity_rationale="High complexity (Level 3): Deep cryptographic and network systems synthesis reconciling post-quantum mathematics with transport-layer TCP/TLS networking constraints.",
        human_verification_flag=True,
    ))

    return tasks

