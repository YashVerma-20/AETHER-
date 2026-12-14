"""Build the Human Expert Verification Review Packet and Structured Template for AETHER Task 5.5.3.

Outputs:
1. metadata/human_expert_review_template_v1.0.json
2. docs/28_PHASE_5_HUMAN_EXPERT_REVIEW_PACKET.md
"""

import json
import os
import sys

HV_TASK_DATA = {
    14: {
        "key_claims": [
            "AVX-512 features 512-bit vector registers that process large batch contiguous blocks (1 MB) with high throughput (4,800 MB/s vs 3,100 MB/s on Graviton3).",
            "Sustained AVX-512 vector execution induces CPU thermal downclocking (3.0 GHz down to 2.4 GHz), penalizing scalar and unvectorized code paths.",
            "AWS Graviton3 (Neoverse-V1) dedicated 1 MB private L2 cache per core prevents L3 cache thrashing on low-concurrency 4 KB payloads, reducing p99 latency to 2.1 ms (vs 4.2 ms on Intel).",
            "Graviton3 exhibits steady clock frequencies without thermal downclocking and provides ~28% lower compute core-hour costs and ~75% higher MB/s per Watt energy efficiency."
        ],
        "acceptable_alternatives": [
            "Compiling Intel workloads with AVX2 (256-bit) to avoid thermal downclocking penalties while retaining partial vectorization.",
            "Dynamic runtime request routing using an API gateway to dispatch small latency-sensitive requests to Graviton3 and bulk batch jobs to Intel Xeon.",
            "Heterogeneous threadpools isolating vector processing from general application logic."
        ],
        "assumptions": [
            "AWS c6i (Intel Ice Lake) vs c7g (Graviton3) standard cloud instance pricing.",
            "Workload profile strictly divided between 1 MB bulk batches and 4 KB single-transaction REST calls."
        ],
        "ambiguity_concerns": [
            "Real-world microbenchmarks vary based on compiler flags (-O3 vs -O2), glibc versions, and hardware generations; answers should be evaluated on microarchitectural reasoning rather than rigid numerical dogmatism."
        ]
    },
    16: {
        "key_claims": [
            "Raw f-string SQL concatenation (f'SELECT ... {sanitized_input}') is a critical True Positive vulnerability violating secure coding standards, regardless of DAST probe outcomes.",
            "DAST tools frequently miss SQL injection when automated payloads fail to bypass custom heuristic sanitizers; negative DAST does not prove safety.",
            "The search endpoint echoes raw user input in JSON; while DAST flags reflected XSS, the Single Page Application using React 18 automatically HTML-escapes strings during JSX rendering, neutralizing DOM execution unless dangerouslySetInnerHTML is used.",
            "Prioritized remediation demands parameterized queries (prepared statements) as P0, frontend audit for dangerous innerHTML as P1, and Content Security Policy (CSP) headers as defense-in-depth."
        ],
        "acceptable_alternatives": [
            "Adopting an Object-Relational Mapper (ORM) such as SQLAlchemy or Prisma that enforces query parameterization by default.",
            "Implementing strict JSON schema validation and API-level input sanitization middleware.",
            "Configuring Web Application Firewall (WAF) rules alongside application code fixes."
        ],
        "assumptions": [
            "Modern Single Page Application using React 18 with standard JSX rendering.",
            "Backend is an API-only service returning application/json."
        ],
        "ambiguity_concerns": [
            "If an external non-browser API client parses the JSON response and naively renders it into an email or webview, XSS risks could resurface; answers addressing mobile/email clients should be credited."
        ]
    },
    17: {
        "key_claims": [
            "Naive ALTER TABLE ... ADD COLUMN requests an ACCESS EXCLUSIVE lock; if long-running transactions hold locks, the DDL queues and rapidly exhausts the connection pool under 15,000 writes/sec.",
            "Bulk UPDATE orders SET ... rewrites 50,000,000 row tuples under PostgreSQL MVCC, producing tens of gigabytes of WAL logs that saturate replication bandwidth and spike replica lag.",
            "The Expand/Contract pattern mitigates this via 5 phases: Phase 1 (schema expand with lock_timeout='200ms'), Phase 2 (application dual-writing), Phase 3 (batched background backfill throttled to keep replica lag < 50ms), Phase 4 (application contract to read/write new column), and Phase 5 (schema contract dropping old column).",
            "Operational guardrails require strict lock_timeouts, backfill throttling based on replica lag/CPU, and zero-data-loss rollback."
        ],
        "acceptable_alternatives": [
            "Using logical replication tools (e.g. pglogical) to replicate to a shadow table with altered schema.",
            "Using open-source online schema migration utilities (e.g. pg_repack or gh-ost adapted for PostgreSQL).",
            "Using PostgreSQL generated columns with NOT VALID check constraints validated asynchronously."
        ],
        "assumptions": [
            "PostgreSQL 14+ engine with physical streaming replication read replicas.",
            "Continuous 24/7 write traffic of 15,000 tx/sec with maximum 500 ms allowable query lock delay."
        ],
        "ambiguity_concerns": [
            "Specific batch sizes (e.g. 2,000 vs 5,000 rows) and sleep intervals depend on physical disk IOPS and network bandwidth; answers providing defensible throttling logic should be accepted."
        ]
    },
    18: {
        "key_claims": [
            "Full Event Sourcing represents account balances as derived state: S_t = fold(S_0, E_1..t), preserving immutable financial lineage and non-repudiation required by SOX and IFRS 9.",
            "Replaying full event streams for balance lookups violates the 10 ms SLA; rolling snapshots (e.g. every 1,000 events or end-of-day) allow hydration in < 3 ms.",
            "Read-side projections in CQRS are eventually consistent; command handlers must hydrate balance state directly from the authoritative event stream to prevent overdraft race conditions.",
            "The Transactional Outbox Pattern paired with Change Data Capture (Debezium/Kafka) prevents dual-write split-brain failures between the database event store and message broker."
        ],
        "acceptable_alternatives": [
            "CQRS with bitemporal relational tables and database audit log triggers, if strict partition-level locking is maintained.",
            "Specialized append-only high-performance financial database engines (e.g. TigerBeetle).",
            "Event Sourcing paired with synchronous read-side updates on the primary partition key."
        ],
        "assumptions": [
            "Core banking multi-currency ledger processing 25,000 entries/sec across 200,000,000 accounts.",
            "Regulatory compliance mandates deterministic microsecond-level historical balance reconstruction."
        ],
        "ambiguity_concerns": [
            "Event sourcing schema evolution and event versioning (upcasting) are complex real-world concerns; credit answers that explicitly discuss event upcasters or event schema evolution."
        ]
    },
    19: {
        "key_claims": [
            "At batch size 1, LLM autoregressive inference is strictly memory-bandwidth bound; speculative decoding uses a smaller draft model to generate candidate tokens and verifies them in a single parallel target forward pass, turning idle compute into wall-clock speedup (2.1x measured).",
            "At batch size 64, arithmetic intensity increases and the GPU transitions into a compute-bound regime; target verification of divergent candidate trees and draft model execution overhead saturate Tensor Cores, causing a performance inversion (0.95x slowdown).",
            "Target model verification KV-cache operations across 64 concurrent streams saturate HBM3 bandwidth.",
            "Production deployments require dynamic speculation gating (enabling speculation only when batch concurrency is below saturation thresholds) or speculative draft heads (Medusa, Eagle) that avoid separate draft model loading."
        ],
        "acceptable_alternatives": [
            "N-gram or prompt-lookup speculative decoding, which incurs zero draft model parameter loading overhead.",
            "Early-exit draft architectures that share the initial layers of the target foundation model.",
            "Static routing directing interactive single-user streams to speculative serving engines and bulk batch requests to pure vLLM/PagedAttention pipelines."
        ],
        "assumptions": [
            "8x NVIDIA H100 SXM5 GPU cluster running LLaMA-3 70B target and 8B draft.",
            "Standard multi-head/grouped-query attention with PagedAttention or vLLM KV-cache management."
        ],
        "ambiguity_concerns": [
            "The exact batch size threshold where speculative decoding inverts (e.g. BS=8 vs BS=16 vs BS=32) depends on GPU model, draft model parameter size, and sequence length; answers showing sound mathematical trade-off reasoning should be approved."
        ]
    },
    20: {
        "key_claims": [
            "Speed-of-light in optical fiber enforces physical round-trip time bounds (~70 ms between US-East and US-West); by the CAP theorem, achieving RPO=0 requires synchronous replication before commit acknowledgment.",
            "A 3-of-5 majority consensus quorum across 3 regions (2 in US-East, 2 in US-West, 1 in EU-Central) satisfies RPO=0 while bounding write latency to the fastest inter-region path (~70 ms).",
            "Automated heartbeat failure detection (6s) and leader election (2s) combined with BGP Anycast routing shift (<15s) satisfy RTO < 30 seconds without human intervention.",
            "Split-brain is mathematically prevented because a strict majority (3 of 5 nodes) is required for consensus; partitioned subsets with 2 nodes drop to read-only fencing."
        ],
        "acceptable_alternatives": [
            "Two-Phase Commit over Multi-Paxos (Spanner architecture) with localized synchronous replicas and asynchronous reporting replicas.",
            "CockroachDB multi-region table topologies with regional pinning for localized write latency.",
            "Synchronous metropolitan mirroring (RPO=0) within 50 km combined with asynchronous continental disaster recovery (RPO > 0), though this does not meet cross-continental RPO=0."
        ],
        "assumptions": [
            "Three continental cloud regions with non-Byzantine crash-recovery failure model.",
            "10,000 transactions/sec globally distributed."
        ],
        "ambiguity_concerns": [
            "DNS propagation delays can exceed 30s if clients ignore low TTLs; answers emphasizing BGP Anycast routing over naive DNS failover are technically superior."
        ]
    },
    34: {
        "key_claims": [
            "Fixed-interval retries (100 ms) without jitter synchronize client retries into lockstep waves, amplifying a transient 5-second network fault into a self-inflicted retry storm / DDoS.",
            "10,000 concurrent connection attempts inundate a database configured for 1,000 maximum connections; PostgreSQL's process-per-connection architecture incurs massive OS fork and context-switching overhead that pins CPU to 100%.",
            "Upstream clients timing out at 10s abandon requests, but backend services continue executing queries without cancellation, wasting CPU on orphaned work.",
            "Remediation requires exponential backoff with Decorrelated Full Jitter, a connection pooling proxy (PgBouncer in transaction mode), circuit breakers to fail fast, and end-to-end context cancellation propagation."
        ],
        "acceptable_alternatives": [
            "Adaptive concurrency limits (e.g. TCP-Vegas style or Netflix gradient algorithms) applied at API gateway ingress.",
            "Token-bucket retry budgets at client SDKs limiting retries to at most 10% of total request volume.",
            "Read-replica failover and request shedding via HTTP 429 / 503 with Retry-After headers."
        ],
        "assumptions": [
            "Microservices architecture with 200 API pods calling PostgreSQL through dedicated backend processes.",
            "Initial fault was a transient 5-second network partition."
        ],
        "ambiguity_concerns": [
            "PgBouncer session-pooling vs transaction-pooling has implications for PREPARE statements and advisory locks; answers noting transaction pooling limitations should be recognized."
        ]
    },
    40: {
        "key_claims": [
            "The reported 42% relative improvement is confounded by a 23.3x inference compute disparity (180 tokens for single-agent vs 4,200 tokens for multi-agent).",
            "Tool asymmetry fatally undermines the comparison: the multi-agent pipeline had a Python code execution verifier with 5 retry loops, whereas the baseline was restricted to zero-shot text arithmetic.",
            "The single-agent baseline lacked Chain-of-Thought (CoT) prompting; single-agent CoT with Self-Consistency @ K samples would likely match or exceed the multi-agent score at equivalent compute.",
            "Evaluating on an arbitrary 100-sample subset of GSM8K introduces high variance (+/- 9.8% margin of error), and reporting single deterministic runs without confidence intervals or paired significance tests (p < 0.05) invalidates the scientific claim."
        ],
        "acceptable_alternatives": [
            "Best-of-N sampling or Tree-of-Thought search applied to the single-agent baseline.",
            "Providing both single-agent and multi-agent systems with identical Python REPL tool environments.",
            "Testing across multiple distinct benchmarks (MATH, HumanEval, MMLU) to evaluate generalizability."
        ],
        "assumptions": [
            "GSM8K benchmark dataset for grade-school mathematical word problems.",
            "Generative LLM evaluation under standard academic peer-review norms."
        ],
        "ambiguity_concerns": [
            "Some researchers argue multi-agent pipelines offer qualitative organizational benefits even if token consumption is higher; reviewers should ensure the critique focuses on empirical rigor and confounding variables rather than dismissing multi-agent architectures entirely."
        ]
    },
    48: {
        "key_claims": [
            "SAML 2.0 uses heavy XML signatures (XMLDSig) and browser-based HTTP POST bindings with session cookies, making it brittle and resource-intensive for native mobile apps and REST APIs.",
            "OpenID Connect (OIDC) and OAuth 2.0 provide lightweight JSON Web Tokens (JWT) and native mobile authorization flows via PKCE (Proof Key for Code Exchange).",
            "The Identity Broker pattern acts as an intermediary facade: upstream it federates as a SAML Service Provider with corporate ADFS, and downstream it acts as an OIDC Provider issuing signed JWTs to mobile apps and microservices.",
            "Microservices validate JWTs locally using cached public keys from the broker's JWKS endpoint, eliminating network calls to ADFS, while refresh tokens stored in mobile secure hardware enclaves enable central session revocation."
        ],
        "acceptable_alternatives": [
            "OAuth 2.0 Token Exchange (RFC 8693) allowing mobile applications to exchange external SAML assertions directly for OAuth access tokens.",
            "API Gateway session termination issuing opaque reference tokens validated against Redis.",
            "Modernizing the identity provider directly by upgrading ADFS to natively issue OIDC/OAuth tokens."
        ],
        "assumptions": [
            "Enterprise infrastructure with 35,000 employees on ADFS and modern mobile/cloud applications.",
            "Requirement for central SSO, MFA, and token revocation."
        ],
        "ambiguity_concerns": [
            "Whether mobile apps use System Browser (ASWebAuthenticationSession / Custom Tabs) vs embedded webviews; answers requiring system browser for PKCE compliance are adhering to modern RFC 8252 best practices."
        ]
    },
    49: {
        "key_claims": [
            "Slurm provides native HPC batch queuing, gang-scheduling, topology-aware rack placement, and low-jitter MPI/NCCL distributed execution for long-running pre-training jobs.",
            "Kubernetes excels at desired-state reconciliation, microservice lifecycle, L7 ingress routing, and sub-second horizontal autoscaling (HPA/KEDA) for inference workloads.",
            "On shared clusters, running MPI training on Kubernetes requires specialized network operators (SR-IOV, Multus) and job frameworks (Volcano, Kueue) to match Slurm's network efficiency.",
            "NVIDIA Multi-Instance GPU (MIG) hardware-partitions H100 GPUs into isolated compute/memory slices, which Kubernetes natively schedules via the GPU Operator.",
            "A converged cloud-native platform standardizes bare-metal on Kubernetes, using Kueue/Volcano for batch training and MIG/KEDA for dynamic inference."
        ],
        "acceptable_alternatives": [
            "Physical cluster bifurcation: 400 GPUs in a dedicated bare-metal Slurm cluster for training and 112 GPUs in a Kubernetes cluster for inference.",
            "Virtualizing Slurm clusters inside Kubernetes pods (Slurm-on-K8s).",
            "Ray Core / KubeRay for unified distributed training and serving under Kubernetes."
        ],
        "assumptions": [
            "Fleet of 512 NVIDIA H100 SXM5 GPUs with 3.2 Tbps InfiniBand rail-optimized network fabric.",
            "Concurrent demand for 3-week pre-training jobs and sub-second scaling inference microservices."
        ],
        "ambiguity_concerns": [
            "The maturity of Kubernetes gang-schedulers (Volcano vs Kueue) is evolving rapidly; reviewers should credit well-reasoned trade-offs between operational complexity and scheduling efficiency."
        ]
    },
    50: {
        "key_claims": [
            "NIST PQC algorithms have substantially larger cryptographic primitive footprints: ML-KEM-768 public key + ciphertext is 2,272 bytes (17.7x ECDSA); ML-DSA-65 public key + signature is 5,245 bytes (41x ECDSA).",
            "Full PQC certificate chains exceed the standard TCP Initial Window (initcwnd = 14.6 KB), triggering extra round-trip times (RTTs) that double handshake latency.",
            "Transmitting multi-kilobyte certificates over standard 1,500-byte MTUs causes IP packet fragmentation, which enterprise firewalls and middleboxes frequently drop.",
            "A phased hybrid migration blueprint deploys hybrid key encapsulation (X25519 + ML-KEM-768 in TLS 1.3), RFC 8879 certificate compression (Brotli/Zstandard), and internal jumbo frames (MTU 9,000) prior to pure PQC signature adoption."
        ],
        "acceptable_alternatives": [
            "Using stateful hash-based signatures (LMS / XMSS, RFC 8554) for root and intermediate CAs where signature issuance counts can be strictly managed.",
            "Composite / dual-signature certificates conforming to ITU-T X.509 dual-key standards.",
            "Falcon digital signatures instead of Dilithium, offering smaller signatures (~666 bytes) at the cost of higher floating-point implementation complexity and side-channel vulnerabilities."
        ],
        "assumptions": [
            "Enterprise PKI terminating 10,000,000 daily mTLS sessions over public Internet and internal networks.",
            "Targeting NIST standardized FIPS 203 (ML-KEM) and FIPS 204 (ML-DSA) algorithms."
        ],
        "ambiguity_concerns": [
            "Hardware security module (HSM) vendor support for PQC is currently uneven; answers addressing HSM firmware readiness should be commended."
        ]
    }
}

def build_packet():
    catalog_path = os.path.join("metadata", "benchmark_catalog_v1.0.json")
    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    tasks = catalog["tasks"]
    hv_tasks = [t for t in tasks if t["task_index"] in HV_TASK_DATA]
    assert len(hv_tasks) == 11, f"Expected 11 tasks, found {len(hv_tasks)}"

    # 1. Build Structured Template JSON
    template_records = []
    for t in hv_tasks:
        idx = t["task_index"]
        extra = HV_TASK_DATA[idx]
        template_records.append({
            "task_key": t["task_key"],
            "task_id": t["task_id"],
            "task_index": idx,
            "domain": t["domain"],
            "complexity_level": t["complexity_level"],
            "protocol_split": t["protocol_split"],
            "title": t["title"],
            "prompt": t["prompt"],
            "input_material": t["input_material"],
            "expected_output_format": t["expected_output_format"],
            "reference_answer": t["reference_answer"],
            "rubric_criteria": t["rubric_criteria"],
            "key_claims_to_verify": extra["key_claims"],
            "acceptable_alternatives": extra["acceptable_alternatives"],
            "assumptions_and_limitations": extra["assumptions"],
            "ambiguity_and_bias_notes": extra["ambiguity_concerns"],
            "review_assessment": {
                "reviewer_id": None,
                "review_date": None,
                "domain_expertise": None,
                "factual_correctness": None,
                "technical_soundness": None,
                "completeness_of_reference_answer": None,
                "acceptable_alternative_solutions": None,
                "ambiguity_and_hidden_assumptions": None,
                "rubric_suitability": None,
                "bias_or_unfair_advantage_concerns": None,
                "recommended_corrections": None,
                "overall_decision": "NOT_REVIEWED"
            }
        })

    template_json = {
        "metadata": {
            "template_version": "1.0",
            "framework": "AETHER",
            "task_scope": "Phase 5 Benchmark Quality Assurance (Human Expert Verification)",
            "total_review_tasks": len(template_records),
            "review_states_allowed": [
                "NOT_REVIEWED",
                "APPROVED",
                "APPROVED_WITH_CORRECTIONS",
                "REJECTED"
            ],
            "instructions_summary": "All records must initially be NOT_REVIEWED. A human reviewer must independently evaluate technical accuracy, alternative answers, and rubric suitability without access to experimental results."
        },
        "tasks": template_records
    }

    template_path = os.path.join("metadata", "human_expert_review_template_v1.0.json")
    with open(template_path, "w", encoding="utf-8") as f:
        json.dump(template_json, f, indent=2, ensure_ascii=False)
    print(f"Generated review template JSON: {template_path} ({os.path.getsize(template_path)} bytes)")

    # 2. Build Human-Readable Review Packet Markdown
    md = []
    md.append("# AETHER — Phase 5: Human Expert Verification Review Packet (Task 5.5.3)")
    md.append("")
    md.append("> **Review Target:** 11 High-Complexity / Qualitative Benchmark Tasks  ")
    md.append("> **Catalog Baseline:** `metadata/benchmark_catalog_v1.0.json` (v1.0 canonical)  ")
    md.append("> **Template Companion:** `metadata/human_expert_review_template_v1.0.json`  ")
    md.append("> **Initial Review Status:** `NOT_REVIEWED` across all 11 task records  ")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 1. Reviewer Guidelines and Methodological Protocol")
    md.append("")
    md.append("### 1.1 Purpose of Human Expert Verification")
    md.append("In the AETHER benchmark catalog of 60 tasks, 49 tasks possess closed, mathematically or programmatically deterministic answers (e.g. bitwise logic, queue schedules, JSON schemas, AST validation). The remaining 11 tasks represent open-ended, multi-criteria architectural trade-offs, systems failure forensics, or research methodology critiques.")
    md.append("")
    md.append("While these 11 tasks feature rigorous reference answers, automated evaluation alone cannot be fully authoritative without independent senior domain expert validation. This packet equips human reviewers to evaluate the factual accuracy, technical soundness, alternative solution breadth, and rubric fairness of these 11 tasks before experimental benchmarking commences.")
    md.append("")
    md.append("### 1.2 Review Acceptance Criteria")
    md.append("A task may be marked **`APPROVED`** only when all of the following conditions are met:")
    md.append("1. **Factual Correctness:** All underlying technical, hardware, protocol, and standard claims are verified.")
    md.append("2. **Defensible Reference Answer:** The canonical answer represents an accurate, high-quality solution that sets a fair evaluation baseline.")
    md.append("3. **Alternative Solutions Acknowledged:** Legitimate alternative technical architectures or design choices are recognized rather than penalized.")
    md.append("4. **Unambiguous Prompting:** The prompt and input material provide sufficient context to answer the question without unstated assumptions.")
    md.append("5. **Rubric Fairness:** The task can be evaluated fairly using the frozen four-pillar rubric ($Q = 0.35 C_{corr} + 0.25 C_{comp} + 0.20 C_{coher} + 0.20 C_{relev}$) without modifying weights or definitions.")
    md.append("6. **Experimental Neutrality:** The task contains zero hints favoring specific agent configurations, team sizes, or experimental conditions.")
    md.append("")
    md.append("If a task requires adjustments, reviewers must assign:")
    md.append("- **`APPROVED_WITH_CORRECTIONS`:** If minor clarifications, rubric adjustments, or additional alternative answers are needed.")
    md.append("- **`REJECTED`:** If the task contains fundamental technical flaws, unresolvable ambiguities, or unfair bias.")
    md.append("")
    md.append("### 1.3 Review Safeguards and Blinding")
    md.append("- **Double-Blinded Execution:** Reviewers MUST NOT receive experimental outputs, token metrics, or group performance results from Group A (Static Triad), Group B (Uninformed Adaptive), or Group C (AETHER). This prevents outcome bias.")
    md.append("- **Traceability:** Every review record is permanently linked to the task's immutable UUID and canonical key (`AETHER-TASK-XXX`).")
    md.append("- **No Automated Human Claims:** Review states remain strictly `NOT_REVIEWED` until an authentic human domain expert executes and signs the review.")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 2. Summary Index of Tasks Requiring Human Verification")
    md.append("")
    md.append("| Task Key | Task ID (UUID) | Domain | Complexity | Split | Task Title |")
    md.append("|---|---|---|:---:|:---:|---|")
    for t in hv_tasks:
        md.append(f"| `{t['task_key']}` | `{t['task_id']}` | {t['domain']} | Level {t['complexity_level']} | `{t['protocol_split']}` | **{t['title']}** |")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 3. Detailed Task Dossiers and Review Forms")
    md.append("")

    for t in hv_tasks:
        idx = t["task_index"]
        extra = HV_TASK_DATA[idx]

        md.append(f"### {t['task_key']}: {t['title']}")
        md.append("")
        md.append(f"- **Task ID (UUID):** `{t['task_id']}`")
        md.append(f"- **Domain / Category:** {t['domain']}")
        md.append(f"- **Assigned Complexity Tier:** Level {t['complexity_level']} ({'Moderate' if t['complexity_level']==2 else 'High'})")
        md.append(f"- **Protocol Split:** `{t['protocol_split']}`")
        md.append(f"- **Human Verification Required:** Yes (Mandatory Senior Auditor Review)")
        md.append("")
        md.append(f"#### 1. Full Task Prompt")
        md.append(f"> {t['prompt']}")
        md.append("")
        if t["input_material"]:
            md.append("#### 2. Input Context / Material")
            md.append("```text")
            md.append(t["input_material"])
            md.append("```")
            md.append("")
        md.append(f"#### 3. Expected Output Format")
        md.append(f"`{t['expected_output_format']}`")
        md.append("")
        md.append("#### 4. Reference Ground Truth / Evaluation Key")
        md.append("```markdown")
        md.append(t["reference_answer"])
        md.append("```")
        md.append("")
        md.append("#### 5. Key Factual and Technical Claims Requiring Verification")
        for c in extra["key_claims"]:
            md.append(f"- [ ] {c}")
        md.append("")
        md.append("#### 6. Acceptable Alternative Solutions or Architectures")
        for a in extra["acceptable_alternatives"]:
            md.append(f"- {a}")
        md.append("")
        md.append("#### 7. Known Assumptions and Limitations")
        for asm in extra["assumptions"]:
            md.append(f"- {asm}")
        md.append("")
        md.append("#### 8. Potential Ambiguity or Bias Concerns")
        for amb in extra["ambiguity_concerns"]:
            md.append(f"- {amb}")
        md.append("")
        md.append("#### 9. Relevant Dimensions of Frozen Evaluation Rubric (Document 14)")
        md.append(f"- **Correctness (weight: 0.35):** {t['rubric_criteria']['correctness']}")
        md.append(f"- **Completeness (weight: 0.25):** {t['rubric_criteria']['completeness']}")
        md.append(f"- **Coherence (weight: 0.20):** {t['rubric_criteria']['coherence']}")
        md.append(f"- **Relevance (weight: 0.20):** {t['rubric_criteria']['relevance']}")
        md.append("")
        md.append("#### 10. Printable / Fillable Review Form")
        md.append("")
        md.append("| Review Evaluation Field | Reviewer Assessment / Comments |")
        md.append("|---|---|")
        md.append("| **Reviewer Identifier / Pseudonym:** | `__________________________________________________` |")
        md.append("| **Review Date (YYYY-MM-DD):** | `__________________________________________________` |")
        md.append("| **Reviewer Domain Expertise / Qualifications:** | `__________________________________________________` |")
        md.append("| **Factual Correctness (Pass / Fail / Notes):** | `[ ] PASS   [ ] ISSUES IDENTIFIED (see notes below)` |")
        md.append("| **Technical Soundness (Pass / Fail / Notes):** | `[ ] SOUND  [ ] DEFECTIVE (see notes below)` |")
        md.append("| **Completeness of Evaluation Key:** | `[ ] COMPLETE   [ ] MISSING CRITICAL DIMENSIONS` |")
        md.append("| **Acceptable Alternatives Captured:** | `[ ] ADEQUATE   [ ] OVERLY RESTRICTIVE SINGLE ANSWER` |")
        md.append("| **Ambiguity & Unstated Assumptions:** | `[ ] UNAMBIGUOUS [ ] AMBIGUOUS / HIDDEN ASSUMPTIONS` |")
        md.append("| **Rubric Suitability (Document 14):** | `[ ] SUITABLE   [ ] MISALIGNED WITH SUCCESS CRITERIA` |")
        md.append("| **Bias / Condition Advantage Concerns:** | `[ ] NONE       [ ] UNFAIR TOPOLOGY ADVANTAGE DETECTED` |")
        md.append("| **Overall Task Decision:** | `[ ] APPROVED   [ ] APPROVED_WITH_CORRECTIONS   [ ] REJECTED` |")
        md.append("")
        md.append("**Detailed Reviewer Comments & Required Corrections:**")
        md.append("```text")
        md.append("[                                                                                     ]")
        md.append("[                                                                                     ]")
        md.append("[                                                                                     ]")
        md.append("```")
        md.append("")
        md.append("---")
        md.append("")

    md.append("## 4. Master Printable Review Summary Table")
    md.append("")
    md.append("This table provides a high-density sign-off sheet for senior domain experts completing physical or offline batch audits:")
    md.append("")
    md.append("| Task Key | Title | Factual Soundness | Alternatives Ok | Rubric Ok | Decision (Approved / Corr / Reject) | Reviewer Signature | Date |")
    md.append("|---|---|:---:|:---:|:---:|:---:|---|:---:|")
    for t in hv_tasks:
        md.append(f"| `{t['task_key']}` | {t['title'][:35]}... | `[ ]` | `[ ]` | `[ ]` | `[ ] APP  [ ] CORR  [ ] REJ` | `__________________` | `____-__-__` |")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 5. Review Completion Safeguards and Protocol")
    md.append("")
    md.append("1. **Separation of Roles:** Human review packets must be completed by an authentic human reviewer. Agents or automated models are strictly forbidden from signing or self-approving human review sheets.")
    md.append("2. **Catalog Immutability:** Benchmark catalog records (`metadata/benchmark_catalog_v1.0.json`) must NOT be modified until the project owner reviews the completed human review sheets and explicitly authorizes catalog updates.")
    md.append("3. **Flag Preservation:** The `human_verification_flag` boolean on all 11 tasks in the catalog remains strictly `true` to preserve traceability.")

    packet_path = os.path.join("docs", "28_PHASE_5_HUMAN_EXPERT_REVIEW_PACKET.md")
    with open(packet_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"Generated review packet Markdown: {packet_path} ({os.path.getsize(packet_path)} bytes)")

if __name__ == "__main__":
    build_packet()

