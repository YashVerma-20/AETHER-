# AETHER — Phase 5 Benchmark Task Catalog (v1.0)

> **Status:** Canonical Research Benchmark Specification  
> **Generated:** 2026-11-05 09:47:30 UTC  
> **Tasks:** 60 Authentic Tasks (40 Calibration, 20 Held-Out) across 12 Cells  
> **Experimental Execution:** 3 Conditions × 3 Repetitions = 540 Scheduled Runs  

---

## 1. Executive Summary & Design Invariants

This document establishes the canonical task catalog for empirical evaluation in the AETHER framework.
Every task is self-contained, reproducible, independently answerable, and evaluated across all three experimental conditions (Group A, Group B, Group C) under identical temperature (0.2) and prompt settings.

### Key Invariants:
1. **Fixed Task Count ($N=60$):** Exactly 15 tasks per domain across 4 domains; exactly 20 tasks per complexity tier across 3 tiers.
2. **Balanced Cell Topology:** Exactly 5 tasks per domain-complexity cell ($4 \times 3 = 12$ cells).
3. **Protocol Split Partition:** Indices 1–40 are strictly assigned to `CALIBRATION` ($N_{cal}=40$); indices 41–60 are strictly assigned to `HELD_OUT` ($N_{held}=20$).
4. **Historical Memory Isolation:** Performance feedback and memory updates from `HELD_OUT` tasks are strictly quarantined to prevent data leakage during calibration.

---

## 2. Cell Topology & Protocol Split Matrix

| Domain | Complexity Tier | Calibration Tasks | Held-Out Tasks | Cell Total | Task Key Indices |
|---|---|---|---|---|---|
| **Technical Reasoning** | Low (Level 1) | 4 | 1 | 5 | Tasks 001–004 (Cal), 041 (Held) |
| **Technical Reasoning** | Moderate (Level 2) | 3 | 2 | 5 | Tasks 005–007 (Cal), 042–043 (Held) |
| **Technical Reasoning** | High (Level 3) | 3 | 2 | 5 | Tasks 008–010 (Cal), 044–045 (Held) |
| **Synthesis & Summarization** | Low (Level 1) | 3 | 2 | 5 | Tasks 011–013 (Cal), 046–047 (Held) |
| **Synthesis & Summarization** | Moderate (Level 2) | 4 | 1 | 5 | Tasks 014–017 (Cal), 048 (Held) |
| **Synthesis & Summarization** | High (Level 3) | 3 | 2 | 5 | Tasks 018–020 (Cal), 049–050 (Held) |
| **Structured Extraction** | Low (Level 1) | 3 | 2 | 5 | Tasks 021–023 (Cal), 051–052 (Held) |
| **Structured Extraction** | Moderate (Level 2) | 3 | 2 | 5 | Tasks 024–026 (Cal), 053–054 (Held) |
| **Structured Extraction** | High (Level 3) | 4 | 1 | 5 | Tasks 027–030 (Cal), 055 (Held) |
| **Analysis & Critique** | Low (Level 1) | 3 | 2 | 5 | Tasks 031–033 (Cal), 056–057 (Held) |
| **Analysis & Critique** | Moderate (Level 2) | 4 | 1 | 5 | Tasks 034–037 (Cal), 058 (Held) |
| **Analysis & Critique** | High (Level 3) | 3 | 2 | 5 | Tasks 038–040 (Cal), 059–060 (Held) |
| **TOTALS** | — | **40** | **20** | **60** | **Tasks 001–060** |

### Marginal Complexity Distribution:
- **Low Complexity (Level 1):** 13 Calibration + 7 Held-Out = 20 Tasks
- **Moderate Complexity (Level 2):** 14 Calibration + 6 Held-Out = 20 Tasks
- **High Complexity (Level 3):** 13 Calibration + 7 Held-Out = 20 Tasks
- **Total:** 40 Calibration + 20 Held-Out = 60 Tasks

---

## 3. Comprehensive Task Catalog Specifications

### AETHER-TASK-001: Bitwise Two's Complement and Sign-Extension Evaluation

- **Task ID (UUID):** `b3273bb4-1a04-5650-9c3b-8f914d82c21c`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Direct algorithmic evaluation of 8-bit binary conversions and deterministic arithmetic with closed-form ground truth.

**Prompt:**  
Analyze the provided 8-bit hexadecimal byte sequence representing signed integers in two's complement representation. For each byte, determine its signed decimal equivalent, determine the 16-bit sign-extended hexadecimal representation, and compute the bitwise XOR between the lowest and highest signed values in the set. Provide your reasoning in clear markdown sections as specified.

**Input Material / Context:**  
Byte sequence: [0x7F, 0x80, 0xFF, 0x00, 0xE7]

**Expected Output Format:**  
Markdown document with sections: '### Decimal Conversion', '### Sign Extension (16-bit)', and '### Bitwise Evaluation'.

**Reference Ground Truth / Canonical Answer:**  
### Decimal Conversion
- 0x7F: Binary 01111111 -> Positive decimal value: +127
- 0x80: Binary 10000000 -> Sign bit 1, value: -128 (minimum 8-bit signed)
- 0xFF: Binary 11111111 -> Sign bit 1, value: -1
- 0x00: Binary 00000000 -> Zero: 0
- 0xE7: Binary 11100111 -> Sign bit 1, two's complement: -(~0xE7 + 1) = -(0x18 + 1) = -25

### Sign Extension (16-bit)
Sign-extending replicates the most significant bit (MSB) into the upper 8 bits:
- 0x7F (MSB 0) -> 0x007F
- 0x80 (MSB 1) -> 0xFF80
- 0xFF (MSB 1) -> 0xFFFF
- 0x00 (MSB 0) -> 0x0000
- 0xE7 (MSB 1) -> 0xFFE7

### Bitwise Evaluation
- Minimum signed value: -128 (0x80 = 1000 0000b)
- Maximum signed value: +127 (0x7F = 0111 1111b)
- Bitwise XOR (0x80 ^ 0x7F): 1000 0000b ^ 0111 1111b = 1111 1111b = 0xFF (255 unsigned, -1 signed).

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Decimal Conversion",
    "### Sign Extension (16-bit)",
    "### Bitwise Evaluation"
  ],
  "max_words": 600,
  "min_words": 100,
  "forbidden_terms": [
    "hand-waving",
    "approximate",
    "uncertain"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately compute all decimal conversions (+127, -128, -1, 0, -25), 16-bit sign extensions (0x007F, 0xFF80, 0xFFFF, 0x0000, 0xFFE7), and the exact XOR 0xFF.
- **Completeness:** Must cover every byte in the input array across all three analytical dimensions without omitting any value.
- **Coherence:** Logical separation by section, clear two's complement arithmetic steps showing binary breakdown.
- **Relevance:** Direct answers to the conversion, extension, and XOR operations without irrelevant commentary.

**Constraints and Prohibited Assumptions:**  
Assume standard 8-bit byte representation and two's complement encoding for signed integers. Do not assume big-endian vs little-endian alters byte value.

---

### AETHER-TASK-002: Python Iterator Lifecycle and Memory Bound Verification

- **Task ID (UUID):** `f029ab1a-2e16-5290-a868-2fa586ef054a`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Standard programming paradigm reasoning concerning eager vs lazy evaluation in Python.

**Prompt:**  
Analyze the provided Python snippet that processes large streaming datasets. Identify the root cause of potential unbounded memory growth during execution, explain the lifecycle discrepancy between generator expressions and list comprehensions in this context, and provide a corrected refactored function that enforces strictly bounded O(1) auxiliary memory consumption.

**Input Material / Context:**  
```python
def stream_transform(data_stream):
    # data_stream is an iterator yielding chunks of records
    results = [record.upper() for chunk in data_stream for record in chunk if 'ERROR' in record]
    return (r for r in results)
```

**Expected Output Format:**  
Markdown document with sections: '### Memory Vulnerability Analysis', '### Generator vs Comprehension Lifecycle', and '### Refactored Implementation'.

**Reference Ground Truth / Canonical Answer:**  
### Memory Vulnerability Analysis
The function initializes an eager list comprehension `results = [...]`, which immediately consumes the entire `data_stream` generator and loads all filtered records into memory before returning. Even though the return statement wraps `results` in a generator expression `(r for r in results)`, the list has already materialized in heap memory, defeating stream processing and risking an OOM (Out Of Memory) crash if `data_stream` is large.

### Generator vs Comprehension Lifecycle
A list comprehension evaluates eagerly, allocating an internal list buffer whose size scales linearly with the number of matched items (O(N) memory). In contrast, a pure generator expression evaluates lazily using coroutine frame suspension (`yield`), maintaining only the current element pointer and consuming O(1) auxiliary space.

### Refactored Implementation
```python
def stream_transform(data_stream):
    """Yield transformed records lazily with O(1) auxiliary memory."""
    for chunk in data_stream:
        for record in chunk:
            if 'ERROR' in record:
                yield record.upper()
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Memory Vulnerability Analysis",
    "### Generator vs Comprehension Lifecycle",
    "### Refactored Implementation"
  ],
  "max_words": 650,
  "min_words": 120,
  "forbidden_terms": [
    "TODO",
    "pass"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies eager list evaluation as the memory leak and provides a valid lazy generator implementation using yield or generator expression.
- **Completeness:** Covers heap allocation mechanism, lifecycle difference, and refactored code block with exact streaming behavior.
- **Coherence:** Structured progression from vulnerability diagnosis to theoretical explanation and code correction.
- **Relevance:** Strictly addresses iterator memory bounds without generic Python advice.

**Constraints and Prohibited Assumptions:**  
Assume data_stream yields iterable chunks and may contain millions of entries. Solution must achieve O(1) auxiliary space.

---

### AETHER-TASK-003: Relational B-Tree Leaf Depth and Range Query Cost Estimation

- **Task ID (UUID):** `7795312a-883f-55e5-bea3-34aade6a1d7b`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Well-defined mathematical model of B+ tree index structures with closed arithmetic equations.

**Prompt:**  
Calculate the theoretical maximum leaf depth and estimated I/O page reads for a clustered B+ tree index given specific table parameters. Follow the standard database storage model where internal nodes store keys and child pointers while leaf nodes store keys and table row pointers. Derive the exact tree height and compute the pages fetched for a specified range scan.

**Input Material / Context:**  
Parameters:
- Page size: 8,192 bytes (8 KB)
- Key size: 8 bytes (BIGINT)
- Child page pointer size: 8 bytes
- Leaf entry size (key + row data pointer): 16 bytes
- Page header overhead: 64 bytes per page (both internal and leaf)
- Total indexed rows: 10,000,000
- Fill factor: 100% (ideal dense packing)
- Query: Range scan matching 5,000 contiguous rows.

**Expected Output Format:**  
Markdown document with sections: '### Fanout and Capacity Derivations', '### Tree Height Calculation', and '### Range Query I/O Cost'.

**Reference Ground Truth / Canonical Answer:**  
### Fanout and Capacity Derivations
1. Usable page bytes = 8,192 - 64 = 8,128 bytes.
2. Internal node entry size = 8 bytes (key) + 8 bytes (pointer) = 16 bytes.
   Internal Fanout (B) = floor(8,128 / 16) = 508 child pointers per internal page.
3. Leaf node entry size = 16 bytes (key + row pointer).
   Leaf Capacity (C_leaf) = floor(8,128 / 16) = 508 records per leaf page.

### Tree Height Calculation
1. Number of leaf pages needed = ceil(10,000,000 / 508) = 19,686 leaf pages.
2. Level 1 (parents of leaves) = ceil(19,686 / 508) = 39 pages.
3. Level 2 (root node) = ceil(39 / 508) = 1 root page.
Tree Height (levels from root to leaf) = 3 levels (Root -> Level 1 -> Leaf).

### Range Query I/O Cost
1. Tree traversal to locate the first key = 3 page reads (Root + Internal + First Leaf).
2. Contiguous leaf pages scanned for 5,000 records = ceil(5,000 / 508) = 10 leaf pages.
   The first leaf page is already read during traversal, so additional leaf reads = 9 pages.
3. Total I/O pages fetched = 3 (traversal) + 9 (subsequent leaf pages) = 12 pages (or 13 if first leaf is counted separately from index path).

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Fanout and Capacity Derivations",
    "### Tree Height Calculation",
    "### Range Query I/O Cost"
  ],
  "max_words": 650,
  "min_words": 120,
  "forbidden_terms": [
    "guess",
    "unpredictable"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurate derivation of usable bytes (8,128), fanout (508), leaf pages (~19,686), height (3 levels), and range read total (12 or 13 pages).
- **Completeness:** Explicitly accounts for page headers, fanout math, level ceilings, and range scan pointer walking.
- **Coherence:** Structured step-by-step arithmetic derivation with clear intermediate formulas.
- **Relevance:** Strictly adheres to specified index parameter values.

**Constraints and Prohibited Assumptions:**  
Assume uniform distribution of keys and contiguous storage of leaf pages via doubly-linked pointers. Discard cache effects.

---

### AETHER-TASK-004: Round-Robin Task Scheduling Service-Time and Latency Drift

- **Task ID (UUID):** `8f77d000-ca01-5b51-bcf9-9897b7e7b144`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Deterministic simulation of classic OS scheduling algorithm with strict inputs.

**Prompt:**  
Evaluate a round-robin CPU scheduling queue with three processes possessing distinct arrival times and burst requirements. Calculate the completion time, turnaround time, and waiting time for each process under a fixed time quantum. Detail the execution timeline step-by-step.

**Input Material / Context:**  
Processes:
- P1: Arrival time = 0 ms, Burst time = 7 ms
- P2: Arrival time = 2 ms, Burst time = 4 ms
- P3: Arrival time = 4 ms, Burst time = 2 ms
Quantum (Q) = 3 ms. Context switch overhead = 0 ms.

**Expected Output Format:**  
Markdown document with sections: '### Execution Schedule Timeline', '### Process Metrics Table', and '### Summary Statistics'.

**Reference Ground Truth / Canonical Answer:**  
### Execution Schedule Timeline
- t=0 to 3: P1 executes for 3 ms (remaining burst = 4). Ready queue at t=2 adds P2.
- t=3 to 6: P2 executes for 3 ms (remaining burst = 1). Ready queue at t=4 adds P3, then t=3 re-queues P1. Queue: [P3, P1, P2].
- t=6 to 8: P3 executes for 2 ms (remaining burst = 0, P3 finishes at t=8). Queue: [P1, P2].
- t=8 to 11: P1 executes for 3 ms (remaining burst = 1). Queue: [P2, P1].
- t=11 to 12: P2 executes for 1 ms (remaining burst = 0, P2 finishes at t=12). Queue: [P1].
- t=12 to 13: P1 executes for 1 ms (remaining burst = 0, P1 finishes at t=13).

### Process Metrics Table
| Process | Arrival | Burst | Completion | Turnaround (Completion - Arrival) | Waiting (Turnaround - Burst) |
|---|---|---|---|---|---|
| P1 | 0 | 7 | 13 | 13 - 0 = 13 ms | 13 - 7 = 6 ms |
| P2 | 2 | 4 | 12 | 12 - 2 = 10 ms | 10 - 4 = 6 ms |
| P3 | 4 | 2 | 8 | 8 - 4 = 4 ms | 4 - 2 = 2 ms |

### Summary Statistics
- Average Turnaround Time: (13 + 10 + 4) / 3 = 27 / 3 = 9.0 ms.
- Average Waiting Time: (6 + 6 + 2) / 3 = 14 / 3 = 4.67 ms.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Execution Schedule Timeline",
    "### Process Metrics Table",
    "### Summary Statistics"
  ],
  "max_words": 650,
  "min_words": 120,
  "forbidden_terms": [
    "random",
    "heuristic"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately traces queue arrival order and computes exact completion times (P1=13, P2=12, P3=8), turnaround times (13, 10, 4), and wait times (6, 6, 2).
- **Completeness:** Explicitly details every quantum interval and queue state changes at arrival boundaries.
- **Coherence:** Clear timeline intervals followed by structured tabular summary.
- **Relevance:** Direct deterministic scheduling execution without extraneous queueing theory derivations.

**Constraints and Prohibited Assumptions:**  
Assume standard round-robin tie-breaking: newly arrived processes enter the ready queue before an expired-quantum process is re-added.

---

### AETHER-TASK-005: Two-Phase Locking Conflict Serializability and Deadlock Detection

- **Task ID (UUID):** `754b0393-c00c-5701-b115-cc2564f45fa8`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-transaction concurrency reasoning requiring wait-for graph analysis and deadlock cycle detection.

**Prompt:**  
Evaluate a concurrent database schedule involving three transactions under Strict Two-Phase Locking (SS2PL). Construct the precedence (serialization) graph, test for conflict serializability, trace lock acquisition and release points, and detect any deadlock cycle in the wait-for graph.

**Input Material / Context:**  
Transactions:
- T1: R(A), W(A), R(B), W(B), Commit
- T2: R(B), W(B), R(C), W(C), Commit
- T3: R(C), W(C), R(A), W(A), Commit

Interleaved Schedule S:
1. T1: R(A)
2. T2: R(B)
3. T3: R(C)
4. T1: W(A)
5. T2: W(B)
6. T3: W(C)
7. T1: R(B) -- Request Shared/Exclusive Lock on B
8. T2: R(C) -- Request Shared/Exclusive Lock on C
9. T3: R(A) -- Request Shared/Exclusive Lock on A

**Expected Output Format:**  
Markdown document with sections: '### Lock Acquisition and Blocking Sequence', '### Wait-For Graph Construction', and '### Deadlock and Serializability Resolution'.

**Reference Ground Truth / Canonical Answer:**  
### Lock Acquisition and Blocking Sequence
Under Strict 2PL, exclusive locks (X-locks) acquired for writes are held until transaction commit:
- Step 4: T1 holds X-lock on A.
- Step 5: T2 holds X-lock on B.
- Step 6: T3 holds X-lock on C.
- Step 7: T1 requests lock on B. Because T2 holds X-lock on B, T1 is BLOCKED waiting for T2.
- Step 8: T2 requests lock on C. Because T3 holds X-lock on C, T2 is BLOCKED waiting for T3.
- Step 9: T3 requests lock on A. Because T1 holds X-lock on A, T3 is BLOCKED waiting for T1.

### Wait-For Graph Construction
The wait-for graph contains directed edges `Ti -> Tj` where Ti waits for a lock held by Tj:
- T1 -> T2 (T1 waits for resource B held by T2)
- T2 -> T3 (T2 waits for resource C held by T3)
- T3 -> T1 (T3 waits for resource A held by T1)
This creates a direct directed cycle: T1 -> T2 -> T3 -> T1.

### Deadlock and Serializability Resolution
1. Deadlock: The cycle in the wait-for graph represents an unresolved circular wait condition (deadlock). None of the transactions can make progress or reach commit.
2. Serializability: Because the schedule deadlocks before completion, it cannot produce a valid serialized execution without aborting one transaction.
3. Resolution: An active transaction must be aborted (victim selection). For example, aborting T3 breaks the edge T2 -> T3 and releases X-lock on C, allowing T2 to acquire C, commit, and release B, allowing T1 to complete. The equivalent serial order becomes T2 -> T1.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Lock Acquisition and Blocking Sequence",
    "### Wait-For Graph Construction",
    "### Deadlock and Serializability Resolution"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "unsolvable",
    "magic"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately traces X-lock states, identifies all blocking points, constructs the exact cycle T1 -> T2 -> T3 -> T1, and explains deadlock resolution.
- **Completeness:** Explicitly details lock semantics per step, wait-for graph edges, and victim abort requirement.
- **Coherence:** Structured chronological progression matching relational database theory.
- **Relevance:** Precise transactional semantics without unrelated database concepts.

**Constraints and Prohibited Assumptions:**  
Assume Strict 2PL with exclusive write locks and shared read locks held until commit.

---

### AETHER-TASK-006: Lamport Timestamps and Total Causal Event Ordering

- **Task ID (UUID):** `54da6a24-680e-592b-bd94-1df727a8c30a`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Distributed systems temporal reasoning requiring causal state tracking across concurrent processes.

**Prompt:**  
Calculate Lamport logical timestamps for a distributed system consisting of three processes (P1, P2, P3) exchanging messages. Assign logical timestamps to all internal, send, and receive events using Lamport's algorithm. Then, apply tie-breaking using process ID to derive a strict total causal ordering of all events.

**Input Material / Context:**  
Events and Messages:
- P1 executes internal event a, then sends message m1 to P2 (event b).
- P2 executes internal event c, receives m1 (event d), then sends m2 to P3 (event e).
- P3 executes internal event f, receives m2 (event g), then sends m3 to P1 (event h).
- P1 receives m3 (event i).
Initial clock values for all processes = 0. Rule: Clock increments by 1 before internal/send event. On receive: clock = max(local_clock, msg_clock) + 1. Tie breaker: lower process ID takes precedence (P1 < P2 < P3).

**Expected Output Format:**  
Markdown document with sections: '### Event Timestamp Derivations', '### Process Clock Traces', and '### Total Causal Ordering'.

**Reference Ground Truth / Canonical Answer:**  
### Event Timestamp Derivations
- P1: event a (internal): clock = 0 + 1 = 1. Timestamp L(a) = 1.
- P1: event b (send m1): clock = 1 + 1 = 2. Timestamp L(b) = 2. Message m1 carries timestamp 2.
- P2: event c (internal): clock = 0 + 1 = 1. Timestamp L(c) = 1.
- P2: event d (receive m1): clock = max(1, 2) + 1 = 3. Timestamp L(d) = 3.
- P2: event e (send m2): clock = 3 + 1 = 4. Timestamp L(e) = 4. Message m2 carries timestamp 4.
- P3: event f (internal): clock = 0 + 1 = 1. Timestamp L(f) = 1.
- P3: event g (receive m2): clock = max(1, 4) + 1 = 5. Timestamp L(g) = 5.
- P3: event h (send m3): clock = 5 + 1 = 6. Timestamp L(h) = 6. Message m3 carries timestamp 6.
- P1: event i (receive m3): clock = max(2, 6) + 1 = 7. Timestamp L(i) = 7.

### Process Clock Traces
- P1 sequence: a (L=1), b (L=2), i (L=7)
- P2 sequence: c (L=1), d (L=3), e (L=4)
- P3 sequence: f (L=1), g (L=5), h (L=6)

### Total Causal Ordering
Order by (Lamport Timestamp, Process ID):
1. (1, P1) -> Event a
2. (1, P2) -> Event c
3. (1, P3) -> Event f
4. (2, P1) -> Event b
5. (3, P2) -> Event d
6. (4, P2) -> Event e
7. (5, P3) -> Event g
8. (6, P3) -> Event h
9. (7, P1) -> Event i
Strict total order: a < c < f < b < d < e < g < h < i.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Event Timestamp Derivations",
    "### Process Clock Traces",
    "### Total Causal Ordering"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "vector clock",
    "physical clock"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately applies Lamport's rules yielding exact timestamps (a=1, b=2, c=1, d=3, e=4, f=1, g=5, h=6, i=7) and exact total order using process ID tie-breaker.
- **Completeness:** Covers all 9 events across all 3 processes with explicit clock transitions.
- **Coherence:** Structured step-by-step mathematical reasoning.
- **Relevance:** Strict focus on Lamport logical clocks.

**Constraints and Prohibited Assumptions:**  
Assume reliable point-to-point message transmission with positive transit delay.

---

### AETHER-TASK-007: Cache Coherence MESI Protocol State Invalidation and Store Buffers

- **Task ID (UUID):** `1c114031-2da7-5344-ae90-054962222213`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Hardware multi-core architecture reasoning combining protocol state machines with memory order barriers.

**Prompt:**  
Analyze the state transitions in a dual-core symmetric multiprocessor system implementing the MESI (Modified, Exclusive, Shared, Invalid) cache coherence protocol with store buffers and memory barriers. Trace the cache states of a shared memory location X across a sequence of concurrent memory operations. Identify when an invalidation queue causes memory reordering and where a store fence is required.

**Input Material / Context:**  
Initial State: Variable X = 0. Core 0 and Core 1 have X in Invalid (I) state.
Sequence of Operations:
1. Core 0: Read X
2. Core 0: Write X = 42
3. Core 1: Read X
4. Core 1: Write X = 99
Assume Core 0 uses an asynchronous store buffer.

**Expected Output Format:**  
Markdown document with sections: '### MESI State Transitions', '### Store Buffer and Invalidation Race', and '### Memory Barrier Placement'.

**Reference Ground Truth / Canonical Answer:**  
### MESI State Transitions
1. Core 0 Read X: Core 0 issues a BusRd. Main memory supplies X=0. Core 0 transitions from Invalid (I) -> Exclusive (E) since no other core caches X.
2. Core 0 Write X = 42: Core 0 transitions from Exclusive (E) -> Modified (M). Because it held E, no bus invalidation was required immediately; the cache line is marked M and dirty.
3. Core 1 Read X: Core 1 issues BusRd. Core 0 snoops BusRd, intervenes by flushing X=42 to memory (or bus transfer), and transitions M -> Shared (S). Core 1 receives X=42 and transitions I -> Shared (S).
4. Core 1 Write X = 99: Core 1 issues BusUpgr (Invalidate). Core 0 snoops BusUpgr and transitions S -> Invalid (I). Core 1 transitions S -> Modified (M) with local value 99.

### Store Buffer and Invalidation Race
If Core 0 executes a store using an asynchronous store buffer without waiting for invalidation acknowledgments, subsequent local loads may bypass pending stores. Furthermore, if Core 1 places the invalidation message into an Invalidation Queue instead of processing it synchronously, Core 1 may read stale values of X even after Core 0 initiated the write.

### Memory Barrier Placement
- Store Barrier (smp_wmb / sfence) on Core 0: Flushes the local store buffer to the cache before any subsequent stores become visible.
- Read Barrier (smp_rmb / lfence) on Core 1: Forces the processor to drain its invalidation queue before executing any subsequent loads, ensuring visibility of the invalidation.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### MESI State Transitions",
    "### Store Buffer and Invalidation Race",
    "### Memory Barrier Placement"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "moesi",
    "dragon protocol"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately traces MESI states (I->E, E->M, M->S + I->S, S->M + S->I) and correctly explains store buffers, invalidation queues, and barrier semantics.
- **Completeness:** Covers both bus transactions (BusRd, BusUpgr) and hardware queue mechanisms.
- **Coherence:** Rigorous hardware architecture terminology and causal explanations.
- **Relevance:** Strict focus on MESI cache coherence and weak memory model hardware primitives.

**Constraints and Prohibited Assumptions:**  
Assume write-back cache with MESI snooping on a shared bus.

---

### AETHER-TASK-008: Practical Byzantine Fault Tolerance (PBFT) Quorum Derivation under Asymmetric Partition

- **Task ID (UUID):** `b6e4d999-48b6-5a47-996b-6a4b49133b38`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Formal distributed systems proof requiring Byzantine fault tolerance quorum intersections and counterexample synthesis.

**Prompt:**  
Derive the formal resilience boundary $N \ge 3f + 1$ for Practical Byzantine Fault Tolerance (PBFT) consensus. Prove mathematically why $N = 3f$ is insufficient in a partially synchronous network where $f$ nodes are Byzantine and messages from $f$ benign nodes are delayed by network partitions. Analyze the Prepare and Commit quorum thresholds and calculate the exact message complexity per agreed request.

**Input Material / Context:**  
Consensus Parameters:
- Total nodes: N
- Maximum faulty / Byzantine nodes: f
- Network model: Partial synchrony (messages may be delayed arbitrarily but eventually arrive)
- PBFT phases: Pre-prepare, Prepare, Commit.

**Expected Output Format:**  
Markdown document with sections: '### Derivation of N >= 3f + 1 Resilience', '### Failure Proof for N = 3f', '### Quorum Thresholds and Intersections', and '### Message Complexity Analysis'.

**Reference Ground Truth / Canonical Answer:**  
### Derivation of N >= 3f + 1 Resilience
In an asynchronous or partially synchronous network with up to $f$ Byzantine (arbitrary/malicious) nodes:
1. An algorithm cannot wait for all $N$ responses because $f$ nodes might be faulty and fail to respond. Therefore, any quorum $Q$ must be able to proceed after receiving at most $N - f$ responses.
2. Among those $N - f$ responses, up to $f$ could originate from Byzantine nodes sending false data. Thus, the non-faulty responses in the quorum equal at least $(N - f) - f = N - 2f$.
3. For the system to make a correct decision, non-faulty nodes that agreed must outnumber the faulty nodes: $N - 2f > f \implies N > 3f$.
4. Since $N$ is an integer, $N_{\min} = 3f + 1$.

### Failure Proof for N = 3f
Suppose $N = 3f$. Partition the nodes into three sets of size $f$: $A$ (benign), $B$ (benign), and $F$ (Byzantine).
- Case 1: Nodes in $F$ are silent; network delays messages between $A$ and $B$. Set $A$ receives responses only from $A$ and $F$ ($2f$ nodes) and commits value $v$.
- Case 2: Byzantine nodes in $F$ lie and tell set $B$ that value $v'$ was chosen, while delaying messages from $A$. Set $B$ receives $2f$ responses (from $B$ and $F$) and commits value $v' \ne v$.
Because $A \cap B = \emptyset$, the two disjoint benign quorums commit conflicting values, violating safety.

### Quorum Thresholds and Intersections
In PBFT, a valid certificate (Prepare or Commit) requires $2f + 1$ identical messages from distinct nodes.
- Any two quorums $Q_1, Q_2$ of size $2f + 1$ out of $3f + 1$ satisfy:
  $|Q_1 \cap Q_2| = |Q_1| + |Q_2| - |Q_1 \cup Q_2| \ge (2f + 1) + (2f + 1) - (3f + 1) = f + 1$.
- Since at most $f$ nodes are Byzantine, $|Q_1 \cap Q_2|$ contains at least $(f + 1) - f = 1$ non-faulty node.
This non-faulty node guarantees intersection and enforces uniqueness across views.

### Message Complexity Analysis
For a single client request across $N$ replicas:
1. Pre-Prepare: Primary broadcasts to $N-1$ backups = $O(N)$ messages.
2. Prepare: Every replica broadcasts to all replicas = $N \times (N-1) = O(N^2)$ messages.
3. Commit: Every replica broadcasts to all replicas = $N \times (N-1) = O(N^2)$ messages.
Total message complexity per request = $O(N^2)$.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Derivation of N >= 3f + 1 Resilience",
    "### Failure Proof for N = 3f",
    "### Quorum Thresholds and Intersections",
    "### Message Complexity Analysis"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "trivial",
    "heuristically"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately derives N >= 3f + 1 via Pigeonhole principle, provides formal counterexample for N = 3f, proves |Q1 intersect Q2| >= f + 1, and derives O(N^2) complexity.
- **Completeness:** Covers all four required analytical sections with formal set-theoretic intersections and phase breakdown.
- **Coherence:** Rigorous mathematical and distributed systems proof structure.
- **Relevance:** Direct mathematical derivation without irrelevant PBFT history.

**Constraints and Prohibited Assumptions:**  
Assume cryptographic digital signatures prevent identity spoofing, but message delivery is partially synchronous.

---

### AETHER-TASK-009: Lock-Free Bounded Queue Design Using Compare-and-Swap with ABA Mitigation

- **Task ID (UUID):** `c23adc3c-f356-5180-a2d5-3a4239717588`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Advanced concurrent programming requiring lock-free atomics, memory model ordering proofs, and ABA hazard mitigation.

**Prompt:**  
Design a high-throughput, lock-free single-producer single-consumer or multi-producer multi-consumer bounded ring buffer in C/C++ style pseudocode using atomic Compare-And-Swap (CAS). Formulate an explicit solution to the ABA problem using tagged pointers or versioned indices, prove freedom from deadlocks and livelocks, and specify the exact memory ordering semantics (acquire, release, acq_rel) required on modern weakly-ordered CPUs.

**Input Material / Context:**  
Requirements:
- Data structure: Bounded circular array of capacity CAP (power of 2)
- Concurrency: Multiple concurrent enqueuers and dequeuers
- Primitives: std::atomic operations
- Memory model: C++11 memory model (memory_order_relaxed, memory_order_acquire, memory_order_release).

**Expected Output Format:**  
Markdown document with sections: '### Node/Slot Architecture and Tagged Versioning', '### Enqueue and Dequeue CAS Implementation', '### ABA Mitigation Proof', and '### Memory Ordering and Barrier Specifications'.

**Reference Ground Truth / Canonical Answer:**  
### Node/Slot Architecture and Tagged Versioning
To achieve lock-free MPMC queueing without ABA hazards or dynamic pointer recycling, each array slot contains a turn/sequence counter alongside data:
```cpp
struct Cell {
    std::atomic<size_t> sequence;
    T data;
};
Cell buffer[CAP]; // CAP must be power of 2
std::atomic<size_t> enqueue_pos{0};
std::atomic<size_t> dequeue_pos{0};
```
Initialization: For each slot `i`, `buffer[i].sequence.store(i, std::memory_order_relaxed)`.

### Enqueue and Dequeue CAS Implementation
```cpp
bool enqueue(const T& data) {
    Cell* cell;
    size_t pos = enqueue_pos.load(std::memory_order_relaxed);
    for (;;) {
        cell = &buffer[pos & (CAP - 1)];
        size_t seq = cell->sequence.load(std::memory_order_acquire);
        intptr_t diff = (intptr_t)seq - (intptr_t)pos;
        if (diff == 0) {
            if (enqueue_pos.compare_exchange_weak(pos, pos + 1, std::memory_order_relaxed)) {
                break;
            }
        } else if (diff < 0) {
            return false; // Queue is full
        } else {
            pos = enqueue_pos.load(std::memory_order_relaxed);
        }
    }
    cell->data = data;
    cell->sequence.store(pos + 1, std::memory_order_release);
    return true;
}
```

### ABA Mitigation Proof
The ABA problem occurs when a memory location transitions from A to B and back to A, causing a CAS to succeed spuriously while underlying structure changed. In this design, sequence numbers increment monotonically by 1 per write cycle: a slot at index `i` transitions through `i` -> `i + 1` (after enqueue) -> `i + CAP` (after dequeue). Because sequence counters wrap only after $2^{64}$ operations, sequence value recycling within any conceivable thread stall window is mathematically negligible ($> 500$ years at 10 GHz), provably preventing ABA false positives.

### Memory Ordering and Barrier Specifications
1. `cell->sequence.load(std::memory_order_acquire)`: Establishes acquire semantics, ensuring that previous stores to `cell->data` from preceding operations are visible before the thread reads or modifies the slot.
2. `cell->sequence.store(..., std::memory_order_release)`: Establishes release semantics, ensuring the write to `cell->data` is globally committed and visible before the incremented sequence counter signals slot readiness to peer threads.
3. `enqueue_pos` CAS uses `memory_order_relaxed` because linearization is established by the cell sequence acquire/release synchronization.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Node/Slot Architecture and Tagged Versioning",
    "### Enqueue and Dequeue CAS Implementation",
    "### ABA Mitigation Proof",
    "### Memory Ordering and Barrier Specifications"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "mutex",
    "pthread_mutex_lock"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Provides mathematically sound lock-free queue algorithm (Dmitry Vyukov MPMC or equivalent), accurate monotonic sequence tag ABA mitigation, and correct C++11 memory_order acquire/release pairings.
- **Completeness:** Covers slot structure, pseudocode implementation, formal ABA proof, and memory ordering.
- **Coherence:** Flawless concurrent systems pseudocode and rigorous formal proofs.
- **Relevance:** Strictly addresses lock-free synchronization without resorting to locks or spinlocks.

**Constraints and Prohibited Assumptions:**  
Assume 64-bit architecture with hardware CAS support.

---

### AETHER-TASK-010: Query Optimizer Cost Model and Join Ordering under Skewed Selectivity

- **Task ID (UUID):** `30afb6a8-cffc-5325-97fd-89a9695186aa`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Advanced database internals requiring cardinality estimation under statistical data skew, memory buffer limits, and cost model evaluation.

**Prompt:**  
Derive the optimal join order and physical operator selection (Hash Join vs Index Nested Loop Join vs Sort-Merge Join) for a complex multi-table query. Given catalog statistics, table cardinalities, unclustered B+ tree indexes, and data skew (Zipfian distribution), compute the exact cost metric (I/O pages + CPU tuple evaluations) for alternative Left-Deep execution trees and explain why standard Selinger independence assumptions produce suboptimal plans.

**Input Material / Context:**  
Tables:
- Users (U): 1,000,000 rows, 50,000 pages (20 rows/page). Index on U.id (clustered, height=3).
- Orders (O): 10,000,000 rows, 200,000 pages (50 rows/page). Foreign key O.user_id, indexed unclustered (height=3).
- OrderItems (OI): 40,000,000 rows, 800,000 pages (50 rows/page). Foreign key OI.order_id, indexed unclustered (height=4).

Query Predicate: Selectivity of U.country = 'CH' is 0.01 (10,000 users). But users from CH place on average 50 orders (Zipfian skew), rather than the global average of 10 orders/user.
Buffer pool size = 10,000 pages.

**Expected Output Format:**  
Markdown document with sections: '### Cardinality Estimation under Correlation Skew', '### Candidate Join Plan Cost Formulations', and '### Optimizer Misestimation Diagnosis'.

**Reference Ground Truth / Canonical Answer:**  
### Cardinality Estimation under Correlation Skew
1. Standard Independence Assumption (Selinger Model):
   - Filtered Users |U'| = 1,000,000 * 0.01 = 10,000 rows.
   - Naive estimate: |U' join O| = 10,000 * (10,000,000 / 1,000,000) = 100,000 orders.
2. Actual Skewed Reality (Zipfian Skew):
   - Swiss users average 50 orders/user. Actual |U' join O| = 10,000 * 50 = 500,000 orders (5x underestimation by naive model!).
   - Corresponding OrderItems = 500,000 * 4 = 2,000,000 items.

### Candidate Join Plan Cost Formulations
Plan A: Index Nested Loops Join (INLJ) `(U' ⋈ O) ⋈ OI`:
- U' scan: 50,000 pages * 0.01 = 500 I/Os.
- Join with O via unclustered index: 10,000 index lookups. For each match, 50 orders are looked up. Because index is unclustered, each row fetch risks a random I/O: 10,000 * (3 index pages + 50 random data pages) = 530,000 I/Os!
- Total Plan A cost > 2,000,000 I/Os.

Plan B: Hash Join `(U' ⋈ O) ⋈ OI`:
- Build hash table on U' (10,000 rows * 100 bytes = 1 MB, fits easily in 10,000 page buffer pool = 80 MB).
- Full table scan on Orders: 200,000 sequential I/Os.
- Probe hash table: outputs 500,000 matched orders. Size = 500,000 * 100 bytes = 50 MB (fits in memory).
- Full table scan on OrderItems: 800,000 sequential I/Os.
- Total Plan B cost = 500 + 200,000 + 800,000 = 1,000,500 sequential I/Os.
Since sequential I/O is 10-20x faster than random I/O, Plan B outperforms Plan A by over an order of magnitude.

### Optimizer Misestimation Diagnosis
The Selinger optimizer assumes attribute value independence (AVI). It predicted only 100,000 order rows, which made INLJ appear falsely competitive. Because real-world attributes exhibit strong correlation skew, naive cost models select unclustered INLJ, leading to catastrophic disk thrashing. Mitigations include multi-column histograms, extended statistics, or sampling-based dynamic re-optimization.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Cardinality Estimation under Correlation Skew",
    "### Candidate Join Plan Cost Formulations",
    "### Optimizer Misestimation Diagnosis"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "impossible to know",
    "pure chance"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately quantifies the 5x cardinality underestimation (100k vs 500k), computes I/O costs for INLJ vs Hash Join, and explains attribute value independence violation.
- **Completeness:** Covers both cardinality derivation, physical operator trade-offs (random vs sequential I/O), buffer pool constraints, and optimizer remediation.
- **Coherence:** Structured analytical walkthrough following modern database system internals.
- **Relevance:** Strictly adheres to query optimization principles.

**Constraints and Prohibited Assumptions:**  
Assume standard magnetic/SSD I/O cost weighting where sequential scan is significantly cheaper than random unclustered leaf page probes.

---

### AETHER-TASK-011: REST API Versioning and Deprecation Strategy Memo

- **Task ID (UUID):** `55eb56c6-563c-5c17-832f-a8464d552f02`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Direct synthesis of a single-meeting transcript with explicit consensus into standard memo format.

**Prompt:**  
Synthesize the provided engineering discussion notes into a concise, actionable executive technical memo for engineering leadership. The memo must structure the migration timeline, explain the chosen versioning mechanism (header-based vs URL path), detail the client sunset policy, and summarize developer impact.

**Input Material / Context:**  
Meeting Notes Fragment:
- Sarah (API Lead): URL versioning (/v1/, /v2/) is visible and cache-friendly with Cloudflare, but clutters route namespaces. Header-based (Accept: application/vnd.company.v2+json) is pure REST, but breaks naive browser testing and CDN caching.
- David (Frontend): URL versioning makes debugging trivial in Postman and curl. We should stick with URL path versioning.
- Elena (Infra): We have 42 enterprise clients still calling /v1/billing. We cannot abruptly cut them off. We need a 6-month deprecation window with Sunset and Deprecation HTTP response headers.
- Consensus reached: Use URL path versioning (/api/v2/). Issue Deprecation header on /api/v1/ starting March 1. Hard cutoff on September 1. Provide automated telemetry tracking on v1 callers.

**Expected Output Format:**  
Markdown document with sections: '### Architectural Decision', '### Deprecation and Migration Timeline', and '### Client and Operational Impact'.

**Reference Ground Truth / Canonical Answer:**  
### Architectural Decision
The engineering team has adopted URL path versioning (`/api/v2/`) over header-based versioning. URL paths provide superior developer ergonomics, straightforward CDN caching via Cloudflare, and seamless debugging across standard tooling (curl, Postman).

### Deprecation and Migration Timeline
- March 1, 2026: Activation of standard RFC-compliant HTTP `Deprecation` and `Sunset` response headers on all `/api/v1/` endpoints.
- March 1 – August 31, 2026 (6-month transition window): Active client outreach and automated telemetry monitoring.
- September 1, 2026: Hard decommission of `/api/v1/` routes.

### Client and Operational Impact
- External Clients: 42 enterprise consumers on `/v1/billing` must migrate to `/v2/` before the September 1 cutoff.
- Infrastructure: Automated caller tracking will identify non-migrated clients; Cloudflare caching rules will be updated to route and cache `/api/v2/` assets.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Architectural Decision",
    "### Deprecation and Migration Timeline",
    "### Client and Operational Impact"
  ],
  "max_words": 550,
  "min_words": 100,
  "forbidden_terms": [
    "opinion",
    "uncertain"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts chosen versioning (/api/v2/), specific dates (March 1, September 1, 6 months), client count (42 enterprise clients), and header policy (Sunset/Deprecation).
- **Completeness:** Covers decision rationale, timeline milestones, and stakeholder operational impact.
- **Coherence:** Professional executive memorandum tone with clear headings.
- **Relevance:** Direct synthesis without verbatim repetition of dialogue tags.

**Constraints and Prohibited Assumptions:**  
Rely strictly on provided meeting minutes.

---

### AETHER-TASK-012: Software Release Notes Synthesis from Git Commit Stream

- **Task ID (UUID):** `1bcb701f-bb21-5dee-8f08-870366d0d04f`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Structured categorization and noise filtering of raw commit logs into release notes.

**Prompt:**  
Synthesize the provided raw Git commit log into professional user-facing release notes for Version 2.4.0. Categorize changes into 'New Features', 'Bug Fixes', and 'Breaking Changes'. Filter out internal chore/CI commits, explain the end-user benefit of each highlighted change, and provide migration guidance for breaking updates.

**Input Material / Context:**  
Commit History:
- commit 4f2a1: feat(auth): add WebAuthn / Passkey support for hardware tokens
- commit 8b3c9: fix(db): resolve connection pool leak when transaction timeouts occur
- commit 1a2d4: chore(ci): upgrade GitHub actions checkout action to v4
- commit 9e4f0: feat(billing): integrate Stripe Tax automated VAT calculation
- commit 7c8e2: fix(ui): fix alignment of modal close button on mobile Safari
- commit 3b1a8: chore(deps): bump lodash from 4.17.20 to 4.17.21
- commit 5d6e7: BREAKING CHANGE(api): remove deprecated GET /v1/users/export endpoint, use POST /v2/exports instead

**Expected Output Format:**  
Markdown document with sections: '### New Features', '### Bug Fixes', and '### Breaking Changes & Migration'.

**Reference Ground Truth / Canonical Answer:**  
### New Features
- WebAuthn / Passkey Authentication: Users can now authenticate securely using physical security keys and biometric hardware authenticators.
- Automated Tax Calculation: Billing now automatically calculates jurisdictional VAT and sales tax via Stripe Tax during checkout.

### Bug Fixes
- Database Connection Stability: Resolved an issue where database connection leaks occurred following unhandled transaction timeouts.
- Mobile UI Usability: Corrected modal close button clipping and alignment on mobile Safari browsers.

### Breaking Changes & Migration
- Deprecated Endpoint Removed: `GET /v1/users/export` has been decommissioned.
- Migration Action: Clients must transition to asynchronous exports via `POST /v2/exports` with webhook notifications.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### New Features",
    "### Bug Fixes",
    "### Breaking Changes & Migration"
  ],
  "max_words": 500,
  "min_words": 100,
  "forbidden_terms": [
    "bump lodash",
    "checkout action to v4"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Correctly categorizes commits, completely filters out CI/chore commits, and preserves breaking change migration details.
- **Completeness:** Covers all non-chore items: Passkeys, Stripe Tax, DB connection leak, Safari modal, and GET /v1/users/export decommissioning.
- **Coherence:** Polished developer release note prose with user-centric descriptions.
- **Relevance:** Zero inclusion of internal dependency bumps or CI pipelines.

**Constraints and Prohibited Assumptions:**  
Assume SemVer 2.4.0 release conventions.

---

### AETHER-TASK-013: Containerized Microservice Deployment Runbook Abstract

- **Task ID (UUID):** `7c2f9200-ca19-5d9a-9581-b41d320cbfe0`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Extraction and synthesis of operational thresholds and command sequences into a structured runbook.

**Prompt:**  
Condense a verbose 4-page DevOps runbook for deploying the 'OrderIngest' container service into a high-density, 1-page emergency incident response checklist. Extract the critical pre-flight checks, rollback trigger conditions, zero-downtime rolling update CLI commands, and telemetry validation indicators.

**Input Material / Context:**  
Runbook Excerpt:
The OrderIngest service runs on Kubernetes namespace 'production'. Before applying changes, engineers must verify that Redis cluster memory usage is below 75% and database replica lag is under 100ms. If either is violated, halt deployment.
To deploy, run: `kubectl set image deployment/order-ingest order-ingest=registry.internal/order-ingest:v2.4.1 -n production`.
Monitor deployment with: `kubectl rollout status deployment/order-ingest -n production`.
Rollback triggers: Rollback immediately if HTTP 5xx error rate exceeds 0.5% over a 3-minute window, or if p99 latency spikes above 250ms. Rollback command: `kubectl rollout undo deployment/order-ingest -n production`.
Post-deploy validation: Query Prometheus `sum(rate(http_requests_total{status=~'2..'}[5m]))` to verify traffic resumption.

**Expected Output Format:**  
Markdown document with sections: '### Pre-Flight Verification', '### Deployment Commands', '### Rollback Triggers & Execution', and '### Post-Deployment Validation'.

**Reference Ground Truth / Canonical Answer:**  
### Pre-Flight Verification
Do not deploy unless both conditions pass:
1. Redis Cluster Memory < 75%.
2. DB Replica Lag < 100ms.

### Deployment Commands
1. Deploy image:
   `kubectl set image deployment/order-ingest order-ingest=registry.internal/order-ingest:v2.4.1 -n production`
2. Monitor rollout:
   `kubectl rollout status deployment/order-ingest -n production`

### Rollback Triggers & Execution
- Triggers (Immediate Action Required):
  * HTTP 5xx error rate > 0.5% over 3 minutes.
  * p99 latency > 250ms.
- Rollback Command:
  `kubectl rollout undo deployment/order-ingest -n production`

### Post-Deployment Validation
- Verify successful HTTP 2xx ingestion traffic: `sum(rate(http_requests_total{status=~'2..'}[5m]))` in Prometheus.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Pre-Flight Verification",
    "### Deployment Commands",
    "### Rollback Triggers & Execution",
    "### Post-Deployment Validation"
  ],
  "max_words": 500,
  "min_words": 100,
  "forbidden_terms": [
    "verbose",
    "maybe"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all exact thresholds (<75%, <100ms, >0.5%, >250ms) and exact kubectl commands without hallucinating flags.
- **Completeness:** Covers all four operational phases in checklist format.
- **Coherence:** Crisp, unambiguous incident-ready instructions.
- **Relevance:** Eliminates all narrative filler.

**Constraints and Prohibited Assumptions:**  
Assume Kubernetes production cluster CLI context.

---

### AETHER-TASK-014: Cross-Architecture CPU Benchmark Discrepancy Synthesis

- **Task ID (UUID):** `d7ba9d17-9e63-5b9d-979b-0bbce2d1e1fe`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-dimensional technical synthesis reconciling microarchitectural instruction sets, cache latencies, and operational economics.

**Prompt:**  
Synthesize conflicting microbenchmark telemetry for an encryption service evaluated across two hardware architectures: Intel Xeon Platinum (x86_64, AVX-512) and AWS Graviton3 (ARM64, Neon). Reconcile why throughput benchmarks show Intel leading on large batch payloads while latency benchmarks show Graviton leading on low-concurrency single transactions. Formulate a unified architectural deployment recommendation.

**Input Material / Context:**  
Benchmark Results Data:
- Intel Xeon 8380 (x86_64):
  * Batch encryption (1 MB blocks): 4,800 MB/s throughput; CPU core freq throttles from 3.0 GHz to 2.4 GHz due to AVX-512 thermal budget.
  * Single transaction (4 KB payload): p99 latency = 4.2 ms; thread context switch overhead = 3.8 us.
  * Power consumption: 270W TDP.
- AWS Graviton3 (ARM64 Neoverse-V1):
  * Batch encryption (1 MB blocks): 3,100 MB/s throughput; consistent 2.6 GHz clock without thermal downclocking.
  * Single transaction (4 KB payload): p99 latency = 2.1 ms (50% lower than Intel); dedicated L2 cache (1MB per core) minimizes L3 thrashing.
  * Power consumption: ~100W per socket; cost per core-hour is 28% lower.

**Expected Output Format:**  
Markdown document with sections: '### Microarchitectural Performance Reconciliation', '### Cost and Efficiency Trade-offs', and '### Deployment Strategy Recommendation'.

**Reference Ground Truth / Canonical Answer:**  
### Microarchitectural Performance Reconciliation
The benchmark divergence stems from differing microarchitectural vector execution units and cache topologies:
1. Throughput Advantage on Intel: AVX-512 processes 512-bit vector registers per instruction cycle, delivering a 55% throughput advantage (4,800 MB/s vs 3,100 MB/s) on large 1 MB contiguous blocks. However, heavy AVX-512 execution triggers thermal downclocking (3.0 GHz down to 2.4 GHz), penalizing non-vectorized instructions.
2. Latency Advantage on Graviton3: On single 4 KB transactions, vector width is secondary to cache hierarchy and clock stability. Graviton3's large private 1 MB L2 cache per core avoids L3 contention and cache misses, while the lack of frequency throttling maintains deterministic instruction execution, cutting p99 latency in half (2.1 ms vs 4.2 ms).

### Cost and Efficiency Trade-offs
- Energy Efficiency: Graviton3 delivers ~31 MB/s per Watt compared to Intel's ~17.7 MB/s per Watt (75% higher energy efficiency).
- Cloud Unit Economics: Graviton3 provides a 28% lower per-core hour pricing, making small-payload API workloads substantially more economical on ARM64.

### Deployment Strategy Recommendation
Implement a tiered heterogeneous workload placement:
1. Edge/API Ingestion Tier: Deploy user-facing, low-latency REST endpoints on AWS Graviton3 instances (c7g) to leverage 2.1 ms p99 response times and 28% lower compute costs.
2. Bulk Asynchronous Processing Tier: Route offline batch processing and heavy data warehouse block encryption to Intel Xeon instances (c6i) where raw 512-bit vector density maximizes total pipeline throughput.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Microarchitectural Performance Reconciliation",
    "### Cost and Efficiency Trade-offs",
    "### Deployment Strategy Recommendation"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "winner is obvious",
    "always use Intel"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately reconciles AVX-512 512-bit vector width and downclocking against Graviton3 private L2 cache, latency numbers (2.1 vs 4.2 ms), and power/cost economics.
- **Completeness:** Synthesizes microarchitecture, power/cost efficiency, and concrete hybrid deployment routing.
- **Coherence:** Rigorous hardware systems prose with logical justification.
- **Relevance:** Direct focus on microarchitectural performance drivers.

**Constraints and Prohibited Assumptions:**  
Assume standard production cloud instance pricing and operational environments.

---

### AETHER-TASK-015: Multi-Cloud Egress Cost and Networking Architecture Trade-Off Synthesis

- **Task ID (UUID):** `1c6f633b-98d2-5e9c-aac1-05c176a6008e`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-variable network systems synthesis integrating financial modeling, encapsulation overheads, and reliability trade-offs.

**Prompt:**  
Synthesize network engineering telemetry and billing reports to reconcile two competing multi-cloud interconnection designs: AWS Direct Connect with Transit Gateway versus Cloudflare Magic Transit with GRE Tunnels. Reconcile data transfer charges, SLA reliability, MTU encapsulation overhead, and operational complexity.

**Input Material / Context:**  
Architecture Proposals:
- Option 1: AWS Direct Connect (DX) + Transit Gateway (TGW):
  * Fixed port fee: $0.30/hr for 10 Gbps ($216/month per port, 2 ports required for HA = $432/mo).
  * Data transfer out (DTO): $0.02/GB discounted rate via DX (vs $0.09/GB internet egress).
  * TGW processing fee: $0.02/GB.
  * Total egress cost = $0.04/GB.
  * MTU: Full jumbo frames supported (9,001 bytes). SLA: 99.99%.
- Option 2: Cloudflare Magic Transit via IPsec/GRE over Public Internet:
  * Fixed subscription: $3,500/month flat enterprise fee.
  * AWS internet egress charge: $0.09/GB (standard AWS egress).
  * Cloudflare processing/transit fee: $0.00 (unmetered traffic within subscription).
  * MTU: Restricted to 1,476 bytes due to 24-byte GRE encapsulation over standard 1,500-byte internet MTU, requiring TCP MSS clamping.
  * SLA: 100% uptime SLA with built-in DDoS mitigation.
- Workload Traffic Profile: 80 TB monthly outbound egress traffic.

**Expected Output Format:**  
Markdown document with sections: '### Financial Cost Model at Scale', '### Network Performance & MTU Constraints', and '### Strategic Recommendation'.

**Reference Ground Truth / Canonical Answer:**  
### Financial Cost Model at Scale
At 80 TB (80,000 GB) monthly egress volume:
1. Option 1 (AWS Direct Connect + TGW):
   - Fixed Ports (2x 10G HA): $432/mo
   - Data Transfer Out: 80,000 GB * $0.02/GB = $1,600
   - TGW Processing: 80,000 GB * $0.02/GB = $1,600
   - Total Monthly Cost = $432 + $1,600 + $1,600 = $3,632/month.
2. Option 2 (Cloudflare Magic Transit):
   - Fixed Enterprise Fee: $3,500/mo
   - AWS Public Internet Egress: 80,000 GB * $0.09/GB = $7,200
   - Total Monthly Cost = $3,500 + $7,200 = $10,700/month.
Financial Conclusion: AWS Direct Connect is nearly 3x cheaper ($3,632 vs $10,700) at 80 TB because Cloudflare cannot eliminate AWS's steep $0.09/GB public internet egress tariff.

### Network Performance & MTU Constraints
- Packet Fragmentation: Option 2 introduces GRE encapsulation, shrinking effective MTU from 1,500 to 1,476 bytes. This mandates TCP MSS clamping (to 1,436 bytes), increases packet overhead by ~1.6%, and risks path MTU blackholes.
- Jumbo Frames: Option 1 supports 9,001-byte jumbo frames end-to-end, slashing CPU packet processing overhead on high-throughput database replication.
- Security & DDoS: Cloudflare includes L3/L4 anycast DDoS mitigation, whereas Direct Connect relies purely on AWS Shield.

### Strategic Recommendation
Adopt Option 1 (AWS Direct Connect + TGW). It provides substantial annual savings ($84,816 lower annual cost), avoids packet fragmentation via native jumbo frame support, and establishes private physical peering.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Financial Cost Model at Scale",
    "### Network Performance & MTU Constraints",
    "### Strategic Recommendation"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "free internet",
    "unlimited bandwidth"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately computes both cost totals ($3,632 vs $10,700) at 80 TB, identifies AWS public egress ($0.09/GB) as the cost driver for Option 2, and explains GRE 1,476 MTU / MSS clamping.
- **Completeness:** Covers exact cost arithmetic, packet header overheads, MTU constraints, and justified selection.
- **Coherence:** Structured financial and network architecture analysis.
- **Relevance:** Direct evaluation of provided options without introducing unmentioned cloud providers.

**Constraints and Prohibited Assumptions:**  
Assume standard AWS billing calculations and 80 TB monthly egress.

---

### AETHER-TASK-016: SAST and DAST Security Vulnerability Report Reconciliation

- **Task ID (UUID):** `c8b6eb29-e804-5461-8993-4797600d15fb`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-source security analysis synthesizing static code telemetry, dynamic penetration testing results, and runtime architectural context.

**Prompt:**  
Reconcile and synthesize conflicting vulnerability findings from Static Application Security Testing (SAST - SonarQube) and Dynamic Application Security Testing (DAST - OWASP ZAP) executed against an e-commerce payment microservice. Differentiate true positives from false positives, assess exploitability in the production runtime context, and generate a prioritized vulnerability remediation plan.

**Input Material / Context:**  
Vulnerability Reports:
1. Finding A - SQL Injection (SAST):
   - SonarQube flags `user_repository.py:line 84`: String formatting detected in SQL query: `query = f'SELECT * FROM users WHERE email = {sanitized_input}'`.
   - DAST result: OWASP ZAP automated SQLi probes (single quote, blind sleep 5, boolean true) all returned HTTP 400 or HTTP 200 with no SQL errors or timing delays.
2. Finding B - Cross-Site Scripting (XSS) (DAST):
   - OWASP ZAP flags Reflected XSS on `/search?q=<script>alert(1)</script>`: Target returned script payload inside `<div id='results'>...</div>`.
   - SAST result: SonarQube reported zero XSS issues in backend templates.
3. Runtime Context: The frontend is a Single Page Application using React 18 with automatic JSX context escaping. The backend API returns raw JSON without HTML encoding. The search endpoint returns `{'query': q, 'items': [...]}`.

**Expected Output Format:**  
Markdown document with sections: '### Discrepancy Reconciliation & True Positive Assessment', '### Runtime Context & Exploitability Analysis', and '### Remediation Roadmap'.

**Reference Ground Truth / Canonical Answer:**  
### Discrepancy Reconciliation & True Positive Assessment
1. Finding A (SQLi): TRUE POSITIVE (Severe latent risk) despite negative DAST scan.
   - Reason: The backend code executes raw f-string concatenation `f'SELECT * FROM users WHERE email = {sanitized_input}'`. Even if a custom sanitizer currently blocks naive ZAP payloads, manual sanitization is fragile and violates secure coding standards. Parameterized queries (`cursor.execute(..., (email,))`) are mandatory. DAST failed to exploit it due to sanitizer edge-case mismatch, but the architectural flaw remains critical.
2. Finding B (XSS): FALSE POSITIVE in production context.
   - Reason: DAST detected the unencoded payload in the raw HTTP response body because the backend JSON API echoes the query. However, SAST detected no backend template rendering because no server-side templates exist. In the frontend, React 18 renders values via JSX (`<div>{data.query}</div>`), which automatically HTML-entity-escapes strings before inserting into the DOM. Unless `dangerouslySetInnerHTML` is used, the script cannot execute in the browser.

### Runtime Context & Exploitability Analysis
- Finding A is critical because an attacker bypassing the regex sanitizer gains direct arbitrary SQL execution against customer data.
- Finding B poses negligible exploitability unless an API client naively renders raw JSON into innerHTML.

### Remediation Roadmap
1. Priority 1 (Immediate / P0): Refactor `user_repository.py` to use native database parameterized queries (prepared statements), completely eliminating string formatting.
2. Priority 2 (P1): Audit frontend search component to verify absence of `dangerouslySetInnerHTML`.
3. Priority 3 (P2): Configure Content Security Policy (CSP) headers (`default-src 'self'`) as defense-in-depth against reflected input.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Discrepancy Reconciliation & True Positive Assessment",
    "### Runtime Context & Exploitability Analysis",
    "### Remediation Roadmap"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "sonar is broken",
    "zap is useless"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies SQLi as a true positive requiring parameterized queries and XSS as an API/client context artifact safely neutralized by React JSX escaping.
- **Completeness:** Covers both findings, explains why static and dynamic tools disagreed, evaluates runtime exploitability, and orders remediation by priority.
- **Coherence:** Structured application security analysis adhering to OWASP/CWE standards.
- **Relevance:** Direct focus on the specific findings and runtime architecture.

**Constraints and Prohibited Assumptions:**  
Assume React 18 client-side rendering with standard JSX escaping rules.

---

### AETHER-TASK-017: Zero-Downtime Database Migration Strategy under Transactional Load

- **Task ID (UUID):** `730835a7-f410-5e7d-b797-ac649e6a84da`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Advanced database systems engineering synthesizing concurrency locks, replication telemetry, and phased software deployment patterns.

**Prompt:**  
Synthesize an operational migration strategy for altering a high-throughput PostgreSQL table (15,000 transactions/sec) containing 50,000,000 rows. Reconcile database lock mechanisms (`ACCESS EXCLUSIVE` vs `SHARE UPDATE EXCLUSIVE`), replication lag hazards, and application compatibility using the Expand and Contract (Parallel Run) migration pattern.

**Input Material / Context:**  
Operational Challenge:
- Table: `orders` (50M rows, ~35 GB).
- Schema Change: Split single column `shipping_address TEXT` into structured JSONB column `address_details JSONB`.
- Constraint: Table receives 15,000 writes/sec 24/7. Maximum allowable query lock queue time is 500 ms (exceeding 500 ms triggers connection queue backup and frontend cascading failure).
- Naive attempt: `ALTER TABLE orders ADD COLUMN address_details JSONB; UPDATE orders SET address_details = ...` was rejected because the table-wide UPDATE locks rows and generates massive WAL volume, destabilizing read replicas.

**Expected Output Format:**  
Markdown document with sections: '### Locking Mechanisms and Risk Diagnosis', '### The Expand/Contract Phased Migration Blueprint', and '### Operational Guardrails and Rollback Criteria'.

**Reference Ground Truth / Canonical Answer:**  
### Locking Mechanisms and Risk Diagnosis
1. Lock Hazard: A naive `ALTER TABLE ... ADD COLUMN` requires an `ACCESS EXCLUSIVE` lock. While adding a nullable column without a default is metadata-only in modern PostgreSQL, any concurrent long-running query queues behind the DDL, rapidly blocking all 15,000 writes/sec and exhausting connection pools.
2. WAL and Replication Thrashing: Executing a single bulk `UPDATE orders SET address_details = ...` rewrites 50,000,000 row tuples (due to MVCC), generating ~40 GB of write-ahead logs (WAL). This overwhelms replication bandwidth, sending replica lag past acceptable thresholds and stalling read traffic.

### The Expand/Contract Phased Migration Blueprint
- Phase 1 (Expand - Schema): Add nullable `address_details JSONB` with an aggressive `lock_timeout = '200ms'`. Retry in a loop until immediate lock acquisition succeeds without stalling incoming transactions.
- Phase 2 (Expand - Dual Writing): Deploy application update that reads `shipping_address` but dual-writes new records to both `shipping_address` and `address_details`.
- Phase 3 (Backfill): Run an asynchronous, throttle-controlled background worker backfilling historical records in batches of 2,000 rows (`WHERE address_details IS NULL LIMIT 2000`), sleeping 50 ms between batches to keep replica lag < 50 ms.
- Phase 4 (Contract - Application): Once backfill is 100% complete, deploy application update switching all reads and writes exclusively to `address_details`.
- Phase 5 (Contract - Schema): Drop old column `shipping_address` (or mark unused) during an off-peak maintenance window with `lock_timeout`.

### Operational Guardrails and Rollback Criteria
- Lock Timeout: Enforce `SET lock_timeout = '200ms'` on all DDL statements.
- Backfill Throttling: Pause background backfill immediately if replication lag exceeds 100 ms or CPU utilization exceeds 75%.
- Rollback Strategy: Dual writing ensures zero data loss; if Phase 4 encounters anomalies, application immediately switches read traffic back to `shipping_address` without schema rollback.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Locking Mechanisms and Risk Diagnosis",
    "### The Expand/Contract Phased Migration Blueprint",
    "### Operational Guardrails and Rollback Criteria"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "schedule downtime",
    "stop all traffic"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details PostgreSQL lock_timeout safeguards, MVCC bulk UPDATE write hazards, and the complete 5-stage Expand/Contract migration pattern.
- **Completeness:** Covers lock mechanisms, replication lag, dual-writing, batched background backfilling, and rollback procedures.
- **Coherence:** Structured engineering blueprint adhering to high-scale database reliability practices.
- **Relevance:** Strict focus on high-throughput PostgreSQL zero-downtime operations.

**Constraints and Prohibited Assumptions:**  
Assume PostgreSQL 14+ with streaming replication replicas.

---

### AETHER-TASK-018: Architectural Synthesis: Event-Driven CQRS vs Event Sourcing for Financial Ledgers

- **Task ID (UUID):** `0441ff29-f9ed-5de1-9e76-748ed4c82b07`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Comprehensive architectural synthesis evaluating complex distributed data patterns, temporal stream processing, and financial consistency invariants.

**Prompt:**  
Perform a deep comparative architectural synthesis evaluating Command Query Responsibility Segregation (CQRS) with standard state-mutation persistence versus full Event Sourcing (ES) for a core banking ledger system. Reconcile regulatory audit compliance (SOX, IFRS 9), reconciliation and replayability, snapshotting strategies, eventual consistency read-model lag, and dual-write dual-commit failure modes. Deliver a strategic architectural decision record (ADR).

**Input Material / Context:**  
Banking Requirements & Technical Landscape:
- Domain: Multi-currency general ledger processing 25,000 financial entries/sec at peak.
- Auditability Mandate: Every balance change must have immutable, non-repudiable lineage explaining who, why, and when. Account balances must be deterministically reconstructible as of any arbitrary historical microsecond ($t_{hist}$).
- Performance SLA: Querying current account balance must complete with p99 < 10 ms. End-of-day balance reconciliations must balance to $0.00 zero-drift error across 200,000,000 accounts.
- Dilemma: Traditional RDBMS with audit log triggers causes intense table contention; naive Event Sourcing risks event store bloat and projection replay lag.

**Expected Output Format:**  
Markdown document with sections: '### Architectural Comparison Matrix', '### Ledger Consistency & Replay Mechanics', '### Dual-Write Hazards & Outbox Pattern', and '### Final Architectural Decision Record'.

**Reference Ground Truth / Canonical Answer:**  
### Architectural Comparison Matrix
| Evaluation Vector | CQRS with State Persistence | Full Event Sourcing (ES + CQRS) |
|---|---|---|
| State Representation | Mutable row in `accounts` table with trigger-based audit log | Append-only immutable stream of delta events (`AccountCreated`, `FundsCredited`, `FundsDebited`) |
| Historical Temporal Query ($t_{hist}$) | Extremely expensive; requires reversing audit log diffs or maintaining snapshot tables | Native capability; fold/project events from genesis up to $t_{hist}$ |
| Concurrency Model | Pessimistic / Optimistic locking on account balance rows | Optimistic concurrency control via stream sequence version numbers (`expected_version = N`) |
| Write Throughput | Row contention on high-frequency accounts (e.g. corporate treasury accounts) | Append-only sequential writes to event log, maximizing IOPS |
| Audit & Compliance (SOX) | Audit log is secondary and can get out of sync with actual state mutations | The event stream IS the source of truth; zero possibility of discrepancy |

### Ledger Consistency & Replay Mechanics
1. Event Sourcing Foundation: Financial ledgers are inherently temporal and additive (double-entry bookkeeping). Full Event Sourcing aligns mathematically with accounting science. State is derived: $S_t = \text{fold}(S_0, E_{1..t})$.
2. Snapshotting Optimization: Replaying 100,000 events to compute a balance violates the 10 ms SLA. We implement rolling snapshots every 1,000 events or end-of-day. A balance query loads the latest snapshot $S_{snap}$ and replays only subsequent events $E_{snap+1..now}$, achieving < 3 ms retrieval.
3. Projection Lag: Read projections in CQRS are eventually consistent. For financial transactions where a customer attempts to withdraw immediately after deposit, command handlers must NOT read from asynchronous read projections; command handlers must hydrate state directly from the authoritative event stream to enforce invariant checks (e.g. balance >= withdrawal).

### Dual-Write Hazards & Outbox Pattern
Writing to an Event Store and publishing to a message broker (e.g. Kafka) risks dual-write split brain if one fails. We enforce the Transactional Outbox Pattern: events are atomically written to the database event store table within the primary ACID transaction. A dedicated transaction log tailer (Debezium / CDC) publishes committed events to Kafka with at-least-once delivery, guaranteeing downstream projection fidelity.

### Final Architectural Decision Record
- Decision: Adopt Full Event Sourcing paired with CQRS.
- Rationale: Full ES natively satisfies SOX/IFRS 9 auditability and arbitrary point-in-time reconstruction. Snapshotting and in-memory event stream hydration satisfy the 10 ms latency SLA, while the Transactional Outbox eliminates distributed commit anomalies.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Architectural Comparison Matrix",
    "### Ledger Consistency & Replay Mechanics",
    "### Dual-Write Hazards & Outbox Pattern",
    "### Final Architectural Decision Record"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "simple decision",
    "standard CRUD is enough"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately contrasts CQRS vs ES, formalizes state reconstruction formula, explains snapshotting to achieve <10ms SLA, details command-side hydration to avoid projection lag bugs, and specifies the Transactional Outbox Pattern.
- **Completeness:** Covers comparative matrix, ledger replay math, snapshotting, consistency hazards, and formal ADR recommendations.
- **Coherence:** Flawless enterprise financial systems architecture reasoning.
- **Relevance:** Strict focus on high-throughput ledger domain constraints.

**Constraints and Prohibited Assumptions:**  
Assume strict financial audit compliance rules (SOX, IFRS 9) and double-entry bookkeeping principles.

---

### AETHER-TASK-019: Research Synthesis: Speculative Decoding Performance in Large Language Model Inference

- **Task ID (UUID):** `d9844aca-778c-5e8b-bfbd-4aafbff94d20`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Deep technical synthesis of machine learning theoretical algorithms with microarchitectural GPU memory bandwidth and production serving dynamics.

**Prompt:**  
Synthesize empirical research findings across multiple papers on Speculative Decoding for Large Language Models (LLMs). Reconcile the theoretical speedup models (Leviathan et al.) with real-world serving engine constraints (vLLM, TensorRT-LLM). Analyze how draft model acceptance rate (alpha), draft length (gamma), target-to-draft latency ratios, and KV-cache memory bandwidth contention dictate true wall-clock acceleration.

**Input Material / Context:**  
Empirical Benchmark Digest:
- Leviathan et al. Theoretical Model: Speedup $\beta = \frac{1 - \alpha^{\gamma+1}}{(1 - \alpha)(\gamma + 1)} \times \dots$, predicting 2.5x - 3.0x speedups with $\alpha \approx 0.7$ and $\gamma = 5$.
- Production Telemetry (70B Target LLaMA-3 + 8B Draft LLaMA-3 on 8x H100 SXM5):
  * Single-user batch size = 1: Observed speedup = 2.1x (latency dropped from 28 ms/token to 13.3 ms/token; $\alpha = 0.72$).
  * Multi-tenant batch size = 64: Observed speedup dropped to 0.95x (a 5% SLOWDOWN relative to standard autoregressive decoding!).
  * Memory bandwidth: At BS=64, GPU HBM3 memory bandwidth reaches 98% saturation during target model verification, while drafting phase adds redundant memory passes.

**Expected Output Format:**  
Markdown document with sections: '### Theoretical Speedup vs Empirical Reality', '### Batch Size Inversion and Memory Bandwidth Saturation', and '### Production Serving Deployment Blueprint'.

**Reference Ground Truth / Canonical Answer:**  
### Theoretical Speedup vs Empirical Reality
1. Mathematical Model: Speculative decoding leverages a smaller draft model to generate $\gamma$ speculative tokens sequentially, followed by a single parallel target model verification forward pass. Under zero-cost drafting and batch size 1, speedup scales with acceptance rate $\alpha$: expected accepted tokens per step $\mathbb{E}[N] = \frac{1 - \alpha^{\gamma+1}}{1 - \alpha}$.
2. Single-Request Regimes: At batch size 1, inference is strictly memory-bandwidth bound (reading weights for every token takes ~95% of time, compute units idle). The target model verifies $\gamma+1$ tokens in a single memory-read pass, turning idle compute into wall-clock speedup (2.1x measured).

### Batch Size Inversion and Memory Bandwidth Saturation
The critical synthesis is why multi-tenant batch serving (BS=64) experiences a performance inversion (0.95x slowdown):
1. Transition to Compute-Bound Regime: As batch size increases, arithmetic intensity rises linearly. The GPU shifts from memory-bandwidth bound to compute bound.
2. KV-Cache & Verification Overhead: Target model parallel verification requires computing attention for variable-length tree/candidate tokens across 64 concurrent streams, saturating Tensor Cores.
3. Draft Model Cumulative Cost: Running the 8B draft model 5 times per step consumes significant HBM bandwidth and execution cycles. When the GPU is already compute-saturated, the draft overhead outweighs the savings of verification, resulting in net negative throughput.

### Production Serving Deployment Blueprint
1. Dynamic Speculation Gating: Enable speculative decoding dynamically based on active queue concurrency. Use speculation when batch size < 8; disable speculation and switch to pure batched autoregression when queue depth exceeds saturation thresholds.
2. Speculative Architecture Selection: Replace separate autoregressive draft models (e.g. 8B) with single-model draft heads (e.g. Medusa, Eagle) that share target model representations and eliminate draft model weight-loading bandwidth.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Theoretical Speedup vs Empirical Reality",
    "### Batch Size Inversion and Memory Bandwidth Saturation",
    "### Production Serving Deployment Blueprint"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "magic speedup",
    "works everywhere"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately reconciles memory-bandwidth vs compute-bound regimes, mathematically explains alpha/gamma dynamics, explains the batch-size 64 speedup inversion (0.95x), and proposes dynamic gating / speculative heads.
- **Completeness:** Covers theoretical math, hardware saturation mechanics, multi-tenant serving degradation, and architectural remedies.
- **Coherence:** High-level machine learning systems research prose.
- **Relevance:** Strict focus on LLM inference mechanics and hardware telemetry.

**Constraints and Prohibited Assumptions:**  
Assume standard transformer architecture inference on modern GPU accelerators.

---

### AETHER-TASK-020: Disaster Recovery and Multi-Region Active-Active Synchronization under Strict SLAs

- **Task ID (UUID):** `88794606-8df3-56ee-b0e1-37ab70a753cb`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Deep distributed systems synthesis balancing physical latency invariants against stringent RPO=0 / RTO<30s disaster recovery mandates.

**Prompt:**  
Synthesize a comprehensive disaster recovery and data synchronization blueprint for a global mission-critical payment network. Reconcile asynchronous vs synchronous replication, the CAP theorem constraints, Recovery Point Objective (RPO = 0), Recovery Time Objective (RTO < 30 seconds), cross-region fiber speed-of-light latencies, and split-brain resolution protocols across three continental regions (US-East, US-West, EU-Central).

**Input Material / Context:**  
Operational Constraints:
- Regions: Region A (US-East / N. Virginia), Region B (US-West / Oregon - 70 ms round-trip time RTT), Region C (EU-Central / Frankfurt - 110 ms RTT to US-East, 150 ms RTT to US-West).
- Business Requirements: RPO = 0 (Zero committed transaction data loss allowed under any regional catastrophic failure); RTO < 30 seconds (Automated failover without human intervention).
- Workload: 10,000 payment transactions/sec distributed globally.

**Expected Output Format:**  
Markdown document with sections: '### The RPO=0 Latency Paradox and Quorum Design', '### Active-Active Multi-Region Data Topology', '### Automated Failover Protocol (RTO < 30s)', and '### Split-Brain Elimination Architecture'.

**Reference Ground Truth / Canonical Answer:**  
### The RPO=0 Latency Paradox and Quorum Design
1. Physical Constraint: Speed-of-light in fiber enforces minimum round-trip times (RTT): US-East to US-West is ~70 ms. By the FLP Impossibility and CAP theorem, achieving $RPO = 0$ requires synchronous replication before transaction commit acknowledgment. Asynchronous replication guarantees data loss ($RPO > 0$) if a primary region is destroyed.
2. Quorum Consensus Solution: Distribute a multi-region Raft or Spanner-style Paxos consensus cluster across the three regions with 5 voting replicas (e.g. 2 in US-East, 2 in US-West, 1 in EU-Central). A write commit requires a majority quorum of 3 replicas. By committing to 2 local nodes in US-East and 1 node in US-West, the commit latency is bound to the fastest inter-region path (~70 ms), satisfying $RPO = 0$ with zero data loss upon single-region destruction.

### Active-Active Multi-Region Data Topology
- Geographic Sharding: Partition customer accounts by domicile region (e.g. European cardholders master in EU-Central, North American cardholders master in US-East). Each partition maintains synchronous consensus quorums.
- Cross-Partition Transactions: Execute multi-region payments via Two-Phase Commit (2PC) over Paxos consensus groups, ensuring serializable isolation without global write locks.

### Automated Failover Protocol (RTO < 30s)
1. Health Probing: Deploy decentralized heartbeat monitors across all three regions using 2-second interval gossip protocols.
2. Leader Deposition: If Region A goes completely dark, surviving nodes in Region B and C (3 of 5 nodes = 60% majority) detect heartbeat loss within 6 seconds.
3. Quorum Election: Nodes elect a new leader in Region B within 2 seconds.
4. Anycast BGP Routing Shift: Route DNS / BGP Anycast routes away from Region A to Region B. Global traffic rerouting stabilizes in < 15 seconds. Total elapsed time ~23 seconds, successfully satisfying $RTO < 30s$.

### Split-Brain Elimination Architecture
Split-brain is provably impossible because consensus requires a strict mathematical majority ($N/2 + 1 = 3/5$). An isolated partitioned region containing only 2 nodes cannot achieve 3 votes and automatically drops into read-only fencing mode, preventing divergent data forks.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### The RPO=0 Latency Paradox and Quorum Design",
    "### Active-Active Multi-Region Data Topology",
    "### Automated Failover Protocol (RTO < 30s)",
    "### Split-Brain Elimination Architecture"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "instant replication",
    "zero latency"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately reconciles speed-of-light RTT with synchronous quorum replication to achieve RPO=0, specifies 3-of-5 majority quorum across regions, designs automated failover under 30s, and proves mathematical impossibility of split-brain.
- **Completeness:** Covers physical latency limits, Paxos/Raft consensus topology, automated failure detection timeline, and split-brain fencing.
- **Coherence:** Rigorous distributed systems and business continuity architecture.
- **Relevance:** Strict focus on mission-critical multi-region payment systems.

**Constraints and Prohibited Assumptions:**  
Assume standard transoceanic fiber latency baselines and Byzantine-free crash-recovery fault model.

---

### AETHER-TASK-021: Server Configuration Parameter Extraction to Canonical JSON

- **Task ID (UUID):** `01d6765c-13c6-570d-84ea-c1701f1a79d9`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Direct structured key-value parsing and schema normalization into JSON.

**Prompt:**  
Parse the provided heterogeneous server configuration snippet (combining messy INI and properties syntax) and extract all valid configuration keys and values into a strictly compliant, valid JSON document. Cast port numbers and timeouts to integers, flags to booleans, and sanitize hostnames.

**Input Material / Context:**  
# Database connection settings
db.host = 'postgres.internal.net'
db.port = 5432
db.pool_max = 20
db.ssl_enabled = true

[cache]
redis_url = redis://10.0.4.12:6379
ttl_seconds = 3600
cluster_mode = false
debug = off

**Expected Output Format:**  
Valid JSON object matching keys: 'database' (host, port, pool_max, ssl_enabled) and 'cache' (redis_url, ttl_seconds, cluster_mode, debug).

**Reference Ground Truth / Canonical Answer:**  
{
  "database": {
    "host": "postgres.internal.net",
    "port": 5432,
    "pool_max": 20,
    "ssl_enabled": true
  },
  "cache": {
    "redis_url": "redis://10.0.4.12:6379",
    "ttl_seconds": 3600,
    "cluster_mode": false,
    "debug": false
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 200,
  "min_words": 15,
  "required_keywords": [
    "database",
    "cache",
    "postgres.internal.net",
    "5432"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all 8 key-value pairs with exact data types (integers 5432, 20, 3600; booleans true, false; strings postgres.internal.net, redis://...).
- **Completeness:** Captures all keys from both sections without omission.
- **Coherence:** Flawless JSON structure with clean nesting.
- **Relevance:** Strictly outputs valid JSON without markdown conversational wrapping.

**Constraints and Prohibited Assumptions:**  
Interpret 'debug = off' as boolean false.

---

### AETHER-TASK-022: Web Server Access Log Stream to Structured Event Record

- **Task ID (UUID):** `683dec47-1f15-50d3-864e-a7be9d4ad3b6`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Standard regex/token extraction of canonical log format into structured JSON.

**Prompt:**  
Extract structured telemetry from the provided raw Nginx access log string into a single valid JSON record. Extract the client IP, ISO-8601 UTC timestamp, HTTP request method, requested URI path, HTTP protocol version, HTTP status code (integer), response body byte size (integer), upstream response time in seconds (float), and user agent string.

**Input Material / Context:**  
198.51.100.42 - - [04/Nov/2026:14:28:19 +0000] "POST /api/v2/checkout HTTP/1.1" 201 482 "https://shop.example.com/cart" "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36" 0.048

**Expected Output Format:**  
Valid JSON object with keys: 'client_ip', 'timestamp', 'method', 'path', 'protocol', 'status_code', 'body_bytes', 'upstream_time_sec', 'referer', 'user_agent'.

**Reference Ground Truth / Canonical Answer:**  
{
  "client_ip": "198.51.100.42",
  "timestamp": "2026-11-04T14:28:19Z",
  "method": "POST",
  "path": "/api/v2/checkout",
  "protocol": "HTTP/1.1",
  "status_code": 201,
  "body_bytes": 482,
  "upstream_time_sec": 0.048,
  "referer": "https://shop.example.com/cart",
  "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 200,
  "min_words": 15,
  "required_keywords": [
    "client_ip",
    "status_code",
    "upstream_time_sec",
    "198.51.100.42"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all fields, parses timestamp into standard ISO format (2026-11-04T14:28:19Z), and casts numeric fields (status 201, bytes 482, latency 0.048).
- **Completeness:** Includes all 10 schema fields without missing entries.
- **Coherence:** Valid JSON output structure.
- **Relevance:** Direct output without extra commentary.

**Constraints and Prohibited Assumptions:**  
Assume UTC timezone for '+0000'.

---

### AETHER-TASK-023: Hardware System Specification Extraction from Markdown Table

- **Task ID (UUID):** `9c87527d-0f8e-5b78-918b-ff4b2f77a713`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Tabular data parsing with simple unit conversion into JSON format.

**Prompt:**  
Parse the provided unstructured hardware specification table and extract server compute, memory, and network capabilities into a normalized JSON array of server node objects. Convert memory values to integer gigabytes (GB) and storage values to integer terabytes (TB).

**Input Material / Context:**  
| Hostname | CPU Model | Physical Cores | RAM | Primary Storage | Network NIC |
|---|---|---|---|---|---|
| srv-alpha-01 | AMD EPYC 7763 | 64 | 512 GB DDR4 | 3.84 TB NVMe | 2x 25 GbE |
| srv-alpha-02 | Intel Xeon 8380 | 40 | 256 GB DDR4 | 1.92 TB NVMe | 2x 10 GbE |
| srv-gpu-01 | AMD EPYC 9654 | 96 | 1.5 TB DDR5 | 7.68 TB NVMe | 4x 100 GbE |

**Expected Output Format:**  
Valid JSON array of objects with keys: 'hostname', 'cpu_model', 'cores', 'ram_gb', 'storage_tb', 'nic_summary'.

**Reference Ground Truth / Canonical Answer:**  
[
  {
    "hostname": "srv-alpha-01",
    "cpu_model": "AMD EPYC 7763",
    "cores": 64,
    "ram_gb": 512,
    "storage_tb": 3.84,
    "nic_summary": "2x 25 GbE"
  },
  {
    "hostname": "srv-alpha-02",
    "cpu_model": "Intel Xeon 8380",
    "cores": 40,
    "ram_gb": 256,
    "storage_tb": 1.92,
    "nic_summary": "2x 10 GbE"
  },
  {
    "hostname": "srv-gpu-01",
    "cpu_model": "AMD EPYC 9654",
    "cores": 96,
    "ram_gb": 1536,
    "storage_tb": 7.68,
    "nic_summary": "4x 100 GbE"
  }
]

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 300,
  "min_words": 30,
  "required_keywords": [
    "srv-alpha-01",
    "srv-alpha-02",
    "srv-gpu-01",
    "ram_gb"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all 3 servers, correctly converts 1.5 TB RAM to 1536 GB, preserves floating point TB storage (3.84, 1.92, 7.68), and integer core counts.
- **Completeness:** Covers all columns across all 3 nodes.
- **Coherence:** Clean JSON array schema.
- **Relevance:** Strict JSON output without surrounding prose.

**Constraints and Prohibited Assumptions:**  
Convert 1.5 TB RAM = 1536 GB (using 1 TB = 1024 GB).

---

### AETHER-TASK-024: Distributed Tracing Span Tree Hierarchy Extraction

- **Task ID (UUID):** `099c4f50-9d84-5ec7-a4fd-f510eddedd75`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Graph tree reconstruction from flat logs requiring parent-child link resolution and recursive timing calculations.

**Prompt:**  
Parse the provided flat log dump of distributed OpenTelemetry trace spans. Reconstruct the causal parent-child span hierarchy and extract the execution call-tree into a nested JSON structure. Compute individual span self-time (exclusive duration excluding children) and total elapsed duration (inclusive duration) in milliseconds.

**Input Material / Context:**  
TraceID: 4bf92f3577b34da6a3ce929d0e0e4736
Span 1: ID=0001, ParentID=null, Service=api-gateway, Operation='HTTP POST /checkout', Start=1000ms, End=1250ms
Span 2: ID=0002, ParentID=0001, Service=order-service, Operation='create_order', Start=1020ms, End=1220ms
Span 3: ID=0003, ParentID=0002, Service=inventory-service, Operation='reserve_stock', Start=1030ms, End=1090ms
Span 4: ID=0004, ParentID=0002, Service=payment-service, Operation='process_charge', Start=1100ms, End=1210ms

**Expected Output Format:**  
Valid JSON object representing the root span with nested 'children' arrays, including 'span_id', 'service', 'operation', 'duration_ms', and 'self_time_ms'.

**Reference Ground Truth / Canonical Answer:**  
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "0001",
  "service": "api-gateway",
  "operation": "HTTP POST /checkout",
  "duration_ms": 250,
  "self_time_ms": 50,
  "children": [
    {
      "span_id": "0002",
      "service": "order-service",
      "operation": "create_order",
      "duration_ms": 200,
      "self_time_ms": 30,
      "children": [
        {
          "span_id": "0003",
          "service": "inventory-service",
          "operation": "reserve_stock",
          "duration_ms": 60,
          "self_time_ms": 60,
          "children": []
        },
        {
          "span_id": "0004",
          "service": "payment-service",
          "operation": "process_charge",
          "duration_ms": 110,
          "self_time_ms": 110,
          "children": []
        }
      ]
    }
  ]
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 350,
  "min_words": 40,
  "required_keywords": [
    "4bf92f3577b34da6a3ce929d0e0e4736",
    "api-gateway",
    "order-service",
    "self_time_ms"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately nests spans (0001 -> 0002 -> [0003, 0004]), calculates correct inclusive durations (250, 200, 60, 110), and exact self-times (0001: 250-200=50; 0002: 200-(60+110)=30; 0003: 60; 0004: 110).
- **Completeness:** Constructs complete tree without dropping any span or metric.
- **Coherence:** Flawless nested recursive tree JSON.
- **Relevance:** Strictly outputs JSON without narrative wrapper.

**Constraints and Prohibited Assumptions:**  
Self-time = duration - sum(child durations).

---

### AETHER-TASK-025: Relational SQL DDL to Nested Entity-Relationship Graph JSON

- **Task ID (UUID):** `e10f595f-7127-5d17-836c-a2dddfabaaab`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Domain-specific language (SQL DDL) AST parsing and graph relational dependency extraction.

**Prompt:**  
Parse the provided PostgreSQL DDL script containing multiple tables, primary keys, foreign key constraints, and unique indexes. Extract the relational schema into a structured Entity-Relationship JSON schema detailing tables, columns, data types, nullability, primary key constraints, foreign key relations (source column, target table, target column, on_delete action), and cardinality.

**Input Material / Context:**  
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_users_org FOREIGN KEY (org_id) REFERENCES organizations(id) ON DELETE CASCADE
);

CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID,
    action VARCHAR(64) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_logs_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

**Expected Output Format:**  
Valid JSON object with key 'entities' containing the array of tables and their column metadata, and key 'relationships' containing an array of foreign key edges.

**Reference Ground Truth / Canonical Answer:**  
{
  "entities": [
    {
      "table": "organizations",
      "primary_key": ["id"],
      "columns": [
        {"name": "id", "type": "UUID", "nullable": false},
        {"name": "name", "type": "VARCHAR(255)", "nullable": false, "unique": true},
        {"name": "created_at", "type": "TIMESTAMPTZ", "nullable": false}
      ]
    },
    {
      "table": "users",
      "primary_key": ["id"],
      "columns": [
        {"name": "id", "type": "UUID", "nullable": false},
        {"name": "org_id", "type": "UUID", "nullable": false},
        {"name": "email", "type": "VARCHAR(255)", "nullable": false, "unique": true},
        {"name": "is_active", "type": "BOOLEAN", "nullable": false}
      ]
    },
    {
      "table": "audit_logs",
      "primary_key": ["id"],
      "columns": [
        {"name": "id", "type": "BIGSERIAL", "nullable": false},
        {"name": "user_id", "type": "UUID", "nullable": true},
        {"name": "action", "type": "VARCHAR(64)", "nullable": false},
        {"name": "recorded_at", "type": "TIMESTAMPTZ", "nullable": false}
      ]
    }
  ],
  "relationships": [
    {
      "name": "fk_users_org",
      "source_table": "users",
      "source_column": "org_id",
      "target_table": "organizations",
      "target_column": "id",
      "on_delete": "CASCADE",
      "cardinality": "many-to-one"
    },
    {
      "name": "fk_logs_user",
      "source_table": "audit_logs",
      "source_column": "user_id",
      "target_table": "users",
      "target_column": "id",
      "on_delete": "SET NULL",
      "cardinality": "many-to-one"
    }
  ]
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 500,
  "min_words": 50,
  "required_keywords": [
    "organizations",
    "users",
    "audit_logs",
    "fk_users_org",
    "fk_logs_user"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all tables, columns, nullability constraints, primary keys, and foreign key relations with exact cascade behaviors (CASCADE, SET NULL).
- **Completeness:** Captures all 3 tables and 2 foreign keys fully.
- **Coherence:** Structured, clean relational graph schema.
- **Relevance:** Strictly outputs JSON object.

**Constraints and Prohibited Assumptions:**  
Assume standard relational ER terminology.

---

### AETHER-TASK-026: Financial 10-Q Balance Sheet Item Extraction and GAAP Identity Validation

- **Task ID (UUID):** `c0ce9bd9-b0d3-5088-ae35-968c2161f31b`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Financial entity extraction combined with accounting equation verification and reconciliation logic.

**Prompt:**  
Parse the provided raw text excerpt of an SEC Form 10-Q consolidated balance sheet. Extract all asset, liability, and equity line items into a standardized GAAP financial JSON structure (values in thousands of USD). Then, programmatically verify the fundamental accounting identity: Assets = Liabilities + Stockholders' Equity, and record the validation result as a boolean flag with reconciliation discrepancy delta.

**Input Material / Context:**  
Consolidated Balance Sheets (in thousands):
Cash and cash equivalents: $425,000
Marketable securities: $1,250,000
Accounts receivable, net: $310,000
Inventories: $185,000
Property, plant and equipment, net: $2,400,000
Total Assets: $4,570,000

Accounts payable: $280,000
Accrued liabilities: $195,000
Long-term debt: $1,650,000
Total Liabilities: $2,125,000

Common stock: $50,000
Retained earnings: $2,395,000
Total Stockholders' Equity: $2,445,000

**Expected Output Format:**  
Valid JSON object with keys: 'assets', 'liabilities', 'equity', and 'reconciliation' (containing 'total_assets', 'total_liabilities_and_equity', 'identity_satisfied', 'discrepancy_usd').

**Reference Ground Truth / Canonical Answer:**  
{
  "assets": {
    "cash_and_equivalents": 425000,
    "marketable_securities": 1250000,
    "accounts_receivable": 310000,
    "inventories": 185000,
    "ppe_net": 2400000,
    "total_assets": 4570000
  },
  "liabilities": {
    "accounts_payable": 280000,
    "accrued_liabilities": 195000,
    "long_term_debt": 1650000,
    "total_liabilities": 2125000
  },
  "equity": {
    "common_stock": 50000,
    "retained_earnings": 2395000,
    "total_equity": 2445000
  },
  "reconciliation": {
    "total_assets": 4570000,
    "total_liabilities_and_equity": 4570000,
    "identity_satisfied": true,
    "discrepancy_usd": 0
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 350,
  "min_words": 40,
  "required_keywords": [
    "assets",
    "liabilities",
    "equity",
    "identity_satisfied",
    "4570000"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all financial numerical figures in thousands, validates 2,125,000 + 2,445,000 = 4,570,000, confirms identity_satisfied=true with discrepancy=0.
- **Completeness:** Covers all balance sheet line items across all three categories.
- **Coherence:** Structured accounting taxonomy in clean JSON.
- **Relevance:** Strictly outputs JSON without narrative wrapper.

**Constraints and Prohibited Assumptions:**  
All monetary figures represent thousands of USD.

---

### AETHER-TASK-027: Multi-Source Cyber Threat Intelligence Extraction to STIX 2.1 JSON

- **Task ID (UUID):** `94e54cc4-b897-5f4b-9d75-0ef17cc62ef2`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Highly specialized ontological knowledge extraction mapping unstructured text into formal STIX 2.1 graph schemas with domain pattern syntax.

**Prompt:**  
Parse the provided unstructured cybersecurity incident forensic report describing an advanced persistent threat (APT) campaign. Extract all Indicators of Compromise (IOCs), MITRE ATT&CK techniques, targeted identities, and infrastructure relationships into a valid STIX 2.1 compliant JSON bundle containing `threat-actor`, `indicator`, `attack-pattern`, and `relationship` objects.

**Input Material / Context:**  
Threat Intelligence Dispatch:
Incident Response Team Alpha tracked threat actor 'CobaltViper' (attributed to nation-state adversary). The actor initiated spear-phishing emails containing malicious macro-enabled attachments (MITRE T1566.001 - Phishing: Spearphishing Attachment). Once inside the perimeter, they executed living-off-the-land binary PowerShell commands (MITRE T1059.001 - Command and Scripting Interpreter: PowerShell) to download secondary stage payloads from command-and-control IP 185.220.101.5 and domain 'updates-microsoft-security.com'. Persistence was established via Scheduled Tasks (MITRE T1053.005). The campaign targeted defense aerospace contractor 'AeroDefense Corp'.

**Expected Output Format:**  
Valid JSON object representing a STIX 2.1 Bundle (`type: 'bundle'`) with an 'objects' array containing properly typed STIX Domain Objects (SDOs) and STIX Relationship Objects (SROs).

**Reference Ground Truth / Canonical Answer:**  
{
  "type": "bundle",
  "id": "bundle--7c34d3b4-4b5a-4b9e-9d2a-112233445566",
  "objects": [
    {
      "type": "threat-actor",
      "id": "threat-actor--b49f3e9a-77c8-472b-8a8b-112233445566",
      "name": "CobaltViper",
      "threat_actor_types": ["nation-state"]
    },
    {
      "type": "identity",
      "id": "identity--8a7f2e1a-33b4-49c7-8199-112233445566",
      "name": "AeroDefense Corp",
      "identity_class": "organization"
    },
    {
      "type": "attack-pattern",
      "id": "attack-pattern--11111111-2222-3333-4444-555555555555",
      "name": "Spearphishing Attachment",
      "external_references": [{"source_name": "mitre-attack", "external_id": "T1566.001"}]
    },
    {
      "type": "attack-pattern",
      "id": "attack-pattern--22222222-3333-4444-5555-666666666666",
      "name": "PowerShell",
      "external_references": [{"source_name": "mitre-attack", "external_id": "T1059.001"}]
    },
    {
      "type": "indicator",
      "id": "indicator--33333333-4444-5555-6666-777777777777",
      "name": "C2 IP Indicator",
      "pattern": "[ipv4-addr:value = '185.220.101.5']",
      "pattern_type": "stix"
    },
    {
      "type": "indicator",
      "id": "indicator--44444444-5555-6666-7777-888888888888",
      "name": "C2 Domain Indicator",
      "pattern": "[domain-name:value = 'updates-microsoft-security.com']",
      "pattern_type": "stix"
    },
    {
      "type": "relationship",
      "id": "relationship--55555555-6666-7777-8888-999999999999",
      "relationship_type": "targets",
      "source_ref": "threat-actor--b49f3e9a-77c8-472b-8a8b-112233445566",
      "target_ref": "identity--8a7f2e1a-33b4-49c7-8199-112233445566"
    }
  ]
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 600,
  "min_words": 50,
  "required_keywords": [
    "bundle",
    "threat-actor",
    "attack-pattern",
    "T1566.001",
    "185.220.101.5"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts threat actor, organization target, MITRE ATT&CK techniques (T1566.001, T1059.001), indicators with valid STIX pattern syntax, and relationship link.
- **Completeness:** Constructs a complete STIX 2.1 bundle with typed objects and UUIDs.
- **Coherence:** Strict STIX 2.1 specification adherence.
- **Relevance:** Strictly outputs JSON without markdown conversational wrapping.

**Constraints and Prohibited Assumptions:**  
Conform to OASIS STIX 2.1 standard JSON schema specification.

---

### AETHER-TASK-028: Legal Master Services Agreement Indemnification and Liability Matrix Extraction

- **Task ID (UUID):** `ee7e3e3a-ecd5-57cf-9c0e-c438b75a4eaf`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Legal NLP extraction requiring nuanced interpretation of exclusions, exception carve-outs, and contractual liability triggers.

**Prompt:**  
Analyze the provided complex excerpt of a legal Master Services Agreement (MSA). Extract the contractual liability provisions, indemnification triggers, liability monetary caps, carve-outs (unlimited liability exceptions), notice cure periods, and governing law into a nested JSON contract compliance matrix.

**Input Material / Context:**  
Contract Excerpt:
12.1 Limitation of Liability. EXCEPT AS EXPRESSLY PROVIDED IN SECTION 12.3, NEITHER PARTY'S AGGREGATE LIABILITY ARISING UNDER THIS AGREEMENT SHALL EXCEED THE TOTAL FEES PAID OR PAYABLE BY CUSTOMER IN THE TWELVE (12) MONTHS PRECEDING THE CLAIM ($ '12-Month Trailing Fees').
12.2 Consequential Damages Waiver. IN NO EVENT SHALL EITHER PARTY BE LIABLE FOR INDIRECT, SPECIAL, INCIDENTAL, OR PUNITIVE DAMAGES, OR LOST PROFITS.
12.3 Unlimited Liability Carve-Outs. THE LIMITATIONS IN SECTION 12.1 SHALL NOT APPLY TO: (A) BREACH OF SECTION 8 (CONFIDENTIALITY); (B) EITHER PARTY'S INDEMNIFICATION OBLIGATIONS UNDER SECTION 13; OR (C) GROSS NEGLIGENCE OR WILLFUL MISCONDUCT.
13.1 Vendor Indemnification. Vendor shall defend and indemnify Customer against third-party claims alleging that the Software infringes any patent, copyright, or trademark, provided Customer gives written notice within thirty (30) days of receiving such claim.
15.4 Governing Law. This Agreement is governed by the laws of the State of Delaware without regard to conflict of laws principles.

**Expected Output Format:**  
Valid JSON object with keys: 'limitation_of_liability' (general_cap_formula, consequential_damages_waived), 'unlimited_carveouts', 'indemnification' (indemnitor, trigger, notice_period_days), and 'governing_jurisdiction'.

**Reference Ground Truth / Canonical Answer:**  
{
  "limitation_of_liability": {
    "general_cap_formula": "12-month trailing fees paid or payable",
    "consequential_damages_waived": true,
    "waived_damage_types": ["indirect", "special", "incidental", "punitive", "lost_profits"]
  },
  "unlimited_carveouts": [
    "breach_of_confidentiality",
    "third_party_indemnification_obligations",
    "gross_negligence_or_willful_misconduct"
  ],
  "indemnification": {
    "indemnitor": "Vendor",
    "indemnitee": "Customer",
    "trigger": "third-party intellectual property infringement (patent, copyright, trademark)",
    "notice_period_days": 30
  },
  "governing_jurisdiction": {
    "state": "Delaware",
    "conflict_of_laws_excluded": true
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 400,
  "min_words": 40,
  "required_keywords": [
    "limitation_of_liability",
    "unlimited_carveouts",
    "indemnification",
    "Delaware",
    "30"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts general cap formula, consequential waiver, all 3 unlimited carve-outs, IP indemnification triggers, 30-day notice, and Delaware jurisdiction.
- **Completeness:** Covers all clauses without omitting carve-outs or notice periods.
- **Coherence:** Structured legal risk taxonomy in clean JSON.
- **Relevance:** Strictly outputs JSON without conversational wrapper.

**Constraints and Prohibited Assumptions:**  
Assume standard US corporate contract terminology.

---

### AETHER-TASK-029: Microarchitectural Hardware Counters to Multi-Socket NUMA Topography JSON

- **Task ID (UUID):** `427ace69-1b66-5f97-ab40-c858c06095dd`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Low-level hardware systems telemetry extraction across multiple Linux diagnostic command outputs into a nested NUMA schema.

**Prompt:**  
Parse the provided low-level Linux hardware diagnostic telemetry (`lscpu`, `numactl`, and `perf stat` output). Extract the processor socket architecture, NUMA node topology, core pinning mapping, cache sizes (L1d, L1i, L2, L3), and per-socket memory bandwidth consumption into a normalized NUMA topography JSON schema.

**Input Material / Context:**  
Architecture: x86_64
CPU(s): 128
Thread(s) per core: 2
Core(s) per socket: 32
Socket(s): 2
NUMA node(s): 2
NUMA node0 CPU(s): 0-31,64-95
NUMA node1 CPU(s): 32-63,96-127
L1d cache: 32K per core (total 2 MiB per socket)
L1i cache: 32K per core (total 2 MiB per socket)
L2 cache: 1024K per core (total 32 MiB per socket)
L3 cache: 131072K unified per socket (128 MiB)
NUMA node0 memory: 262144 MB (free 184320 MB)
NUMA node1 memory: 262144 MB (free 210944 MB)
perf stat: node0 memory bandwidth read = 142.4 GB/s; node1 memory bandwidth read = 88.6 GB/s

**Expected Output Format:**  
Valid JSON object with keys: 'system_summary' (architecture, total_logical_cpus, total_physical_cores, sockets), 'cache_hierarchy', and 'numa_nodes' array.

**Reference Ground Truth / Canonical Answer:**  
{
  "system_summary": {
    "architecture": "x86_64",
    "total_logical_cpus": 128,
    "total_physical_cores": 64,
    "sockets": 2,
    "smt_enabled": true
  },
  "cache_hierarchy": {
    "l1d_per_core_kib": 32,
    "l1i_per_core_kib": 32,
    "l2_per_core_kib": 1024,
    "l3_per_socket_mib": 128
  },
  "numa_nodes": [
    {
      "node_id": 0,
      "cpu_ranges": ["0-31", "64-95"],
      "total_memory_mib": 262144,
      "free_memory_mib": 184320,
      "read_bandwidth_gbps": 142.4
    },
    {
      "node_id": 1,
      "cpu_ranges": ["32-63", "96-127"],
      "total_memory_mib": 262144,
      "free_memory_mib": 210944,
      "read_bandwidth_gbps": 88.6
    }
  ]
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 400,
  "min_words": 40,
  "required_keywords": [
    "system_summary",
    "numa_nodes",
    "128",
    "262144",
    "142.4"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately computes total physical cores (32 * 2 = 64), maps logical CPU ranges per NUMA node, extracts cache levels, memory figures, and bandwidth counters.
- **Completeness:** Covers both NUMA nodes, all cache tiers, and socket architecture.
- **Coherence:** Structured systems hardware topography in clean JSON.
- **Relevance:** Strictly outputs JSON without narrative wrapper.

**Constraints and Prohibited Assumptions:**  
Assume standard Linux x86_64 memory reporting units (MB = MiB in standard sysfs/numactl).

---

### AETHER-TASK-030: Software Bill of Materials CycloneDX Extraction and Cyclic Dependency Detection

- **Task ID (UUID):** `6efb1319-d18a-5796-a4a0-278364419d89`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Software supply chain SBOM extraction paired with directed graph cycle detection algorithm execution.

**Prompt:**  
Parse the provided raw Software Bill of Materials (SBOM) dependency graph. Extract all component packages into a structured CycloneDX-inspired JSON format. Trace the directed dependency graph, detect any illegal circular/cyclic dependencies, and output an explicit boolean flag `has_cyclic_dependency` with the exact cyclic dependency path.

**Input Material / Context:**  
Component Catalog:
- Component: pkg-web@1.4.0 (PURL: pkg:npm/pkg-web@1.4.0), License: MIT
  Depends on: pkg-auth@2.1.0, pkg-utils@3.0.0
- Component: pkg-auth@2.1.0 (PURL: pkg:npm/pkg-auth@2.1.0), License: Apache-2.0
  Depends on: pkg-crypto@1.0.5, pkg-session@1.1.0
- Component: pkg-session@1.1.0 (PURL: pkg:npm/pkg-session@1.1.0), License: MIT
  Depends on: pkg-cache@4.2.0
- Component: pkg-cache@4.2.0 (PURL: pkg:npm/pkg-cache@4.2.0), License: BSD-3-Clause
  Depends on: pkg-auth@2.1.0
- Component: pkg-utils@3.0.0 (PURL: pkg:npm/pkg-utils@3.0.0), License: MIT
  Depends on: none
- Component: pkg-crypto@1.0.5 (PURL: pkg:npm/pkg-crypto@1.0.5), License: MIT
  Depends on: none

**Expected Output Format:**  
Valid JSON object with keys: 'components', 'dependencies', and 'graph_analysis' (containing 'has_cyclic_dependency', 'cycle_path').

**Reference Ground Truth / Canonical Answer:**  
{
  "components": [
    {"name": "pkg-web", "version": "1.4.0", "purl": "pkg:npm/pkg-web@1.4.0", "license": "MIT"},
    {"name": "pkg-auth", "version": "2.1.0", "purl": "pkg:npm/pkg-auth@2.1.0", "license": "Apache-2.0"},
    {"name": "pkg-session", "version": "1.1.0", "purl": "pkg:npm/pkg-session@1.1.0", "license": "MIT"},
    {"name": "pkg-cache", "version": "4.2.0", "purl": "pkg:npm/pkg-cache@4.2.0", "license": "BSD-3-Clause"},
    {"name": "pkg-utils", "version": "3.0.0", "purl": "pkg:npm/pkg-utils@3.0.0", "license": "MIT"},
    {"name": "pkg-crypto", "version": "1.0.5", "purl": "pkg:npm/pkg-crypto@1.0.5", "license": "MIT"}
  ],
  "dependencies": [
    {"ref": "pkg-web@1.4.0", "depends_on": ["pkg-auth@2.1.0", "pkg-utils@3.0.0"]},
    {"ref": "pkg-auth@2.1.0", "depends_on": ["pkg-crypto@1.0.5", "pkg-session@1.1.0"]},
    {"ref": "pkg-session@1.1.0", "depends_on": ["pkg-cache@4.2.0"]},
    {"ref": "pkg-cache@4.2.0", "depends_on": ["pkg-auth@2.1.0"]},
    {"ref": "pkg-utils@3.0.0", "depends_on": []},
    {"ref": "pkg-crypto@1.0.5", "depends_on": []}
  ],
  "graph_analysis": {
    "has_cyclic_dependency": true,
    "cycle_path": ["pkg-auth@2.1.0", "pkg-session@1.1.0", "pkg-cache@4.2.0", "pkg-auth@2.1.0"]
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 450,
  "min_words": 40,
  "required_keywords": [
    "components",
    "dependencies",
    "graph_analysis",
    "has_cyclic_dependency",
    "pkg-auth@2.1.0"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all 6 components and dependencies, detects the circular loop between pkg-auth -> pkg-session -> pkg-cache -> pkg-auth, sets has_cyclic_dependency=true.
- **Completeness:** Covers all package metadata, dependency edges, and exact cycle trajectory.
- **Coherence:** Valid JSON schema conforming to package graph structures.
- **Relevance:** Strictly outputs JSON without narrative wrapper.

**Constraints and Prohibited Assumptions:**  
Assume standard directed graph cycle detection semantics.

---

### AETHER-TASK-031: Code Review Critique: Unclosed Database Connection Pool Leak

- **Task ID (UUID):** `e2efe92d-4f7d-56b7-8f6b-acf2371b26c8`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Direct code review identifying an unhandled exception path bypassing cleanup in standard procedural Python.

**Prompt:**  
Critique the provided Python database query function submitted in a pull request. Identify the critical resource leak vulnerability, explain the exact execution path under which the leak manifests, and provide a refactored version adhering to Python best practices using context managers.

**Input Material / Context:**  
```python
def fetch_user_profile(user_id: str, db_pool):
    conn = db_pool.get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT email, role, status FROM users WHERE id = %s', (user_id,))
    row = cursor.fetchone()
    if not row:
        raise ValueError(f'User {user_id} not found')
    profile = {'email': row[0], 'role': row[1], 'status': row[2]}
    cursor.close()
    conn.close()
    return profile
```

**Expected Output Format:**  
Markdown document with sections: '### Vulnerability Diagnosis', '### Leak Execution Path', and '### Refactored Implementation'.

**Reference Ground Truth / Canonical Answer:**  
### Vulnerability Diagnosis
The function contains a critical resource leak vulnerability: database connections and cursors are not released if an exception is raised during execution. Specifically, when `user_id` does not exist (`if not row:`), the function raises a `ValueError` before reaching `cursor.close()` and `conn.close()`. Similarly, any SQL execution error or network disconnect leaves the underlying physical socket checked out of `db_pool`, eventually exhausting the connection pool and causing complete service outage.

### Leak Execution Path
1. Client requests non-existent user `user_id='9999'`.
2. `conn = db_pool.get_connection()` acquires an active slot from the pool.
3. `cursor.fetchone()` returns `None`.
4. `raise ValueError(...)` triggers immediately. Control jumps out of the function scope.
5. Lines `cursor.close()` and `conn.close()` are bypassed.
6. Repeated requests consume all pool connections until `db_pool.get_connection()` blocks indefinitely.

### Refactored Implementation
```python
def fetch_user_profile(user_id: str, db_pool):
    with db_pool.get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute('SELECT email, role, status FROM users WHERE id = %s', (user_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f'User {user_id} not found')
            return {'email': row[0], 'role': row[1], 'status': row[2]}
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Vulnerability Diagnosis",
    "### Leak Execution Path",
    "### Refactored Implementation"
  ],
  "max_words": 600,
  "min_words": 120,
  "forbidden_terms": [
    "looks good to me",
    "LGTM"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies unhandled exception bypass of conn.close(), specifically in the `if not row: raise ValueError` branch, and provides correct context manager (`with`) implementation.
- **Completeness:** Covers diagnosis, step-by-step trace of failure, and complete working refactored code.
- **Coherence:** Structured code review feedback.
- **Relevance:** Direct focus on resource lifecycle management.

**Constraints and Prohibited Assumptions:**  
Assume standard DB-API 2.0 / connection pool interfaces supporting context managers.

---

### AETHER-TASK-032: Unit Test Suite Critique: Tautological Assertions and Mock Pollution

- **Task ID (UUID):** `00aaa6e4-9424-5699-bf39-16bcafa3d18f`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Direct critique of classic unit testing anti-patterns (mocking the SUT).

**Prompt:**  
Critique the provided unit test suite written in Python `unittest.mock`. Identify two severe testing anti-patterns (tautological/vacuous assertions and mock pollution), explain why this test provides false positive confidence, and rewrite the test to assert genuine functional behavior.

**Input Material / Context:**  
```python
from unittest.mock import MagicMock
from service import DiscountCalculator

def test_calculate_discount():
    calc = DiscountCalculator()
    calc.apply_coupon = MagicMock(return_value=80.0)
    
    # Execute
    result = calc.apply_coupon('SPRING20', 100.0)
    
    # Assertions
    calc.apply_coupon.assert_called_once_with('SPRING20', 100.0)
    assert result == 80.0
```

**Expected Output Format:**  
Markdown document with sections: '### Anti-Pattern Diagnosis', '### False Confidence Analysis', and '### Remediated Test Suite'.

**Reference Ground Truth / Canonical Answer:**  
### Anti-Pattern Diagnosis
1. Tautological / Vacuous Assertion: The test asserts `assert result == 80.0`, but `80.0` was hardcoded as the return value of `MagicMock(return_value=80.0)` directly on the tested method! The test is simply asserting that the mock returns what the test told it to return, verifying zero actual calculation logic.
2. Mocking the System Under Test (SUT): The method being tested (`apply_coupon`) is mocked out entirely (`calc.apply_coupon = MagicMock(...)`). By replacing the target method with a mock, the actual implementation of `apply_coupon` inside `DiscountCalculator` is never executed or tested.

### False Confidence Analysis
If a developer introduces a catastrophic bug in `apply_coupon` (e.g. dividing by zero, calculating negative discounts, or ignoring coupon expiration), this test will STILL pass with 100% green status. It creates dangerous illusion of test coverage while exercising 0 lines of business logic.

### Remediated Test Suite
```python
import pytest
from service import DiscountCalculator

def test_calculate_discount_valid_percentage():
    calc = DiscountCalculator()
    # Test real business logic without mocking the method under test
    result = calc.apply_coupon('SPRING20', 100.0)
    assert result == 80.0

def test_calculate_discount_invalid_coupon():
    calc = DiscountCalculator()
    with pytest.raises(ValueError, match='Invalid coupon'):
        calc.apply_coupon('INVALID_CODE', 100.0)
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Anti-Pattern Diagnosis",
    "### False Confidence Analysis",
    "### Remediated Test Suite"
  ],
  "max_words": 600,
  "min_words": 120,
  "forbidden_terms": [
    "great test",
    "sufficient coverage"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies mocking the method under test and tautological return_value assertions, explains why bugs would pass undetected, and provides real unit test exercising genuine implementation.
- **Completeness:** Covers both anti-patterns, false confidence diagnosis, and working remediated code.
- **Coherence:** Structured testing methodology critique.
- **Relevance:** Direct focus on unit testing anti-patterns.

**Constraints and Prohibited Assumptions:**  
Assume DiscountCalculator is a pure in-memory calculation service without external network dependencies.

---

### AETHER-TASK-033: REST API Design Critique: Non-Idempotent HTTP Verb Misuse

- **Task ID (UUID):** `7378525e-8699-5b0c-be0a-d071354ff7e3`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Evaluation of API interface design against established RFC standards.

**Prompt:**  
Critique the provided OpenAPI / REST API route specification. Identify violations of RFC 9110 HTTP semantics regarding verb idempotency, safety, cacheability, and query-string parameter pollution. Provide the compliant, REST-idiomatic refactored endpoints.

**Input Material / Context:**  
Proposed API Routes:
1. `GET /api/users/delete?userId=1042` - Deletes a user account.
2. `POST /api/items/search?query=laptops` - Searches catalog items and returns matching results.
3. `POST /api/users/1042/update-email` - Updates user email address; payload: `{'email': 'new@example.com'}`.

**Expected Output Format:**  
Markdown document with sections: '### Semantic RFC Violations', '### Operational and Caching Hazards', and '### Compliant API Specification'.

**Reference Ground Truth / Canonical Answer:**  
### Semantic RFC Violations
1. Route 1 (`GET /api/users/delete?userId=...`): Severe violation of RFC 9110 §9.2.1. HTTP `GET` must be safe (read-only) and idempotent. Using `GET` to mutate or delete persistent state breaks the core semantic contract of the Web.
2. Route 2 (`POST /api/items/search`): HTTP `GET` is the standard verb for safe queries. Using `POST` for search prevents standard HTTP response caching at edge CDNs and browser caches, and prevents bookmarking or link sharing.
3. Route 3 (`POST /api/users/1042/update-email`): RPC-style action path ('update-email'). RESTful design operates on resources and standard HTTP verbs (`PATCH` for partial updates or `PUT` for complete resource replacement).

### Operational and Caching Hazards
- Route 1 Hazard: Web crawlers, search indexing bots, and browser prefetching mechanisms trigger `GET` requests automatically. A crawler indexing this link will inadvertently purge customer accounts!
- Route 2 Hazard: Every repeated catalog search bypasses reverse-proxy caches (e.g. Varnish, Cloudflare), forcing redundant compute load on backend databases.

### Compliant API Specification
1. `DELETE /api/users/{userId}`: Idiomatic resource deletion; idempotent.
2. `GET /api/items?query=laptops`: Safe, cacheable search query.
3. `PATCH /api/users/{userId}` with payload `{'email': 'new@example.com'}`: Idempotent partial update to user entity.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Semantic RFC Violations",
    "### Operational and Caching Hazards",
    "### Compliant API Specification"
  ],
  "max_words": 600,
  "min_words": 120,
  "forbidden_terms": [
    "all verbs are fine",
    "it doesn't matter"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies GET state mutation hazards (crawler deletion), POST search caching issues, and RPC path antipattern, providing DELETE, GET, and PATCH/PUT corrections.
- **Completeness:** Critiques all three routes against RFC 9110 principles with concrete operational risks.
- **Coherence:** Structured REST architectural critique.
- **Relevance:** Direct focus on HTTP protocol semantics.

**Constraints and Prohibited Assumptions:**  
Conform to RFC 9110 HTTP Semantics.

---

### AETHER-TASK-034: Cascading Outage Root-Cause Analysis: Unbounded Retries and Thundering Herd

- **Task ID (UUID):** `8688c693-f996-5267-bf36-45cf419817c1`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-tier distributed systems failure analysis evaluating cascading dynamics, queueing theory, and feedback loops.

**Prompt:**  
Perform a root-cause systems analysis of a catastrophic cascading outage in a distributed microservices network following a transient 5-second database network blip. Critique the client retry policies, connection pool sizing, and circuit breaker configurations that transformed a brief glitch into a 45-minute self-inflicted DDoS. Formulate a resilient systems remediation blueprint.

**Input Material / Context:**  
System Architecture & Incident Telemetry:
- Architecture: 200 frontend API pods calling `OrderService`, which calls Primary PostgreSQL.
- Incident Timeline:
  * 10:00:00 - Switch failover causes 5-second network drop between OrderService and DB.
  * 10:00:03 - In-flight queries fail with ConnectionTimeout. All 200 API pods execute immediate, un-jittered retries (3 retries per request with 100ms fixed backoff).
  * 10:00:06 - DB network restores. However, 200 pods * 50 workers = 10,000 concurrent connection requests hit PostgreSQL simultaneously (Max connections = 1,000).
  * 10:00:10 - Postgres CPU spikes to 100% due to OS process fork/context switching contention. Query latency surges to 15s.
  * 10:00:15 - Upstream client timeouts fire at 10s, but OrderService keeps executing the backend queries to completion, wasting CPU.
  * 10:45:00 - Outage persists until engineers manually rate-limit incoming ingress traffic to 10% capacity.

**Expected Output Format:**  
Markdown document with sections: '### Cascading Failure Dynamics Diagnosis', '### Architectural Anti-Patterns Identified', and '### Resilient Systems Remediation Blueprint'.

**Reference Ground Truth / Canonical Answer:**  
### Cascading Failure Dynamics Diagnosis
The outage was a textbook Thundering Herd / Retry Storm failure cascade:
1. Amplification Factor: Immediate retries multiplied request volume by 4x during the fault. Because backoff was fixed (100ms) with zero jitter, retries arrived in synchronized lockstep bursts, transforming a transient network glitch into a massive self-inflicted Denial of Service.
2. Queue Saturation & Context Thrashing: 10,000 simultaneous connections inundated a database sized for 1,000. PostgreSQL processes connections via dedicated OS backend processes; context switching overhead paralyzed the CPU.
3. Work Wastage (Orphaned Queries): Upstream clients timed out at 10s and closed their sockets, but `OrderService` lacked context cancellation. The database spent 100% of its CPU processing expensive dead queries whose callers had already abandoned the request.

### Architectural Anti-Patterns Identified
- Synchronized Fixed Retries: Lack of exponential backoff and randomized full jitter.
- Missing Client-Side Concurrency Throttling: Absence of circuit breakers to fail-fast during database distress.
- Unbuffered Database Ingestion: Absence of a connection pooling proxy (PgBouncer) between application pods and database cores.
- Missing End-to-End Context Cancellation: Requests continued processing after client abandonment.

### Resilient Systems Remediation Blueprint
1. Exponential Backoff with Full Jitter: Implement Decorrelated Full Jitter (`sleep = random(0, min(cap, base * 2^attempt))`).
2. Connection Pooling Tier: Deploy PgBouncer in transaction-pooling mode to cap database connections to a stable pool of 100-200 active connections regardless of frontend pod counts.
3. Distributed Circuit Breakers: Configure Netflix Hystrix / Resilience4j circuit breakers: trip open when 5xx errors exceed 20% over 5s, failing fast without hitting the database.
4. Context Propagation: Enforce OpenTelemetry / HTTP cancellation token propagation (`request.ctx.done()`) to abort downstream SQL queries the instant an upstream HTTP client disconnects.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Cascading Failure Dynamics Diagnosis",
    "### Architectural Anti-Patterns Identified",
    "### Resilient Systems Remediation Blueprint"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "restart the database repeatedly",
    "bad luck"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details retry storm amplification, fixed backoff synchronization, context-switching collapse, dead/orphaned query CPU wastage, and prescribes full jitter, PgBouncer, circuit breakers, and context cancellation.
- **Completeness:** Covers failure mechanics, anti-pattern taxonomy, and comprehensive systems remediation.
- **Coherence:** Structured distributed systems reliability post-mortem analysis.
- **Relevance:** Direct focus on distributed systems resilience.

**Constraints and Prohibited Assumptions:**  
Assume standard microservice architecture and PostgreSQL backend.

---

### AETHER-TASK-035: Concurrency Race Condition Critique: Go Sync.WaitGroup and Channel Closure

- **Task ID (UUID):** `d9b48e15-c0cb-5d39-a732-0586b07fa23c`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Concurrency analysis of memory model invariants, variable escape/capture semantics, and channel synchronization in Go.

**Prompt:**  
Critique the provided concurrent Go pipeline implementation. Identify two critical concurrency bugs (data race on shared closure and panic on channel double-close / send to closed channel), explain how they violate Go's memory model, and provide a race-free, idiomatic refactored pipeline.

**Input Material / Context:**  
```go
func ProcessTasks(tasks []string) []string {
    var wg sync.WaitGroup
    resultsChan := make(chan string, len(tasks))
    
    for _, task := range tasks {
        wg.Add(1)
        go func() {
            defer wg.Done()
            // Process task
            res := strings.ToUpper(task)
            resultsChan <- res
        }()
    }
    
    wg.Wait()
    close(resultsChan)
    
    var out []string
    for r := range resultsChan {
        out = append(out, r)
    }
    return out
}
```

**Expected Output Format:**  
Markdown document with sections: '### Concurrency Bug Diagnosis', '### Memory Model Violation Mechanics', and '### Idiomatic Go Implementation'.

**Reference Ground Truth / Canonical Answer:**  
### Concurrency Bug Diagnosis
1. Loop Variable Capture Race: In the loop `for _, task := range tasks`, the goroutine closure captures the variable `task` by reference, not by value. Because `task` is mutated on each loop iteration while spawned goroutines run concurrently, all goroutines race to read `task`, frequently resulting in duplicate processing of the final element and missed inputs.
2. Buffer/Channel Deadlock Risk: While `resultsChan` is buffered to `len(tasks)`, in realistic pipelines with large inputs or unbounded slices, buffering to `len(tasks)` risks massive memory allocation. If the buffer is undersized, `resultsChan <- res` blocks before `wg.Wait()` completes, causing a circular deadlock.

### Memory Model Violation Mechanics
Under the Go Memory Model, an unsynchronized read of a variable being actively written by another goroutine is a data race with undefined behavior. The loop assigns to the single memory address of `task` while concurrent goroutines execute `strings.ToUpper(task)`. Detecting this with `go test -race` triggers a `DATA RACE` warning.

### Idiomatic Go Implementation
```go
func ProcessTasks(tasks []string) []string {
    resultsChan := make(chan string, len(tasks))
    var wg sync.WaitGroup
    
    for _, task := range tasks {
        wg.Add(1)
        // Pass task as explicit function parameter to bind by value
        go func(t string) {
            defer wg.Done()
            resultsChan <- strings.ToUpper(t)
        }(task)
    }
    
    // Close channel once all workers finish
    wg.Wait()
    close(resultsChan)
    
    out := make([]string, 0, len(tasks))
    for r := range resultsChan {
        out = append(out, r)
    }
    return out
}
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Concurrency Bug Diagnosis",
    "### Memory Model Violation Mechanics",
    "### Idiomatic Go Implementation"
  ],
  "max_words": 650,
  "min_words": 150,
  "forbidden_terms": [
    "time.Sleep",
    "add mutex everywhere"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately diagnoses loop variable capture closure bug and channel synchronization, explains Go memory model data race, and refactors by passing `task` as value argument to goroutine.
- **Completeness:** Covers both bug analysis, memory model formal semantics, and working corrected Go code.
- **Coherence:** Structured systems concurrency analysis.
- **Relevance:** Direct focus on Go runtime concurrency patterns.

**Constraints and Prohibited Assumptions:**  
Assume Go 1.21 or earlier semantics (note Go 1.22 changes loop variable scoping, but passing parameter remains standard best practice).

---

### AETHER-TASK-036: Machine Learning Evaluation Critique: Target Leakage and Inappropriate Metrics

- **Task ID (UUID):** `48632fc6-92c2-526b-9b41-028d66f7404e`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Applied machine learning critique synthesizing data leakage mechanisms with statistical metric failure modes under severe class imbalance.

**Prompt:**  
Critique the evaluation methodology of an enterprise customer churn prediction model. Identify a critical target data leakage flaw in feature engineering, evaluate why reporting 96% ROC-AUC creates a deceptive illusion of performance on a 1% imbalanced dataset, and recommend appropriate evaluation metrics and split validation protocols.

**Input Material / Context:**  
Model Development Report:
- Dataset: 500,000 customer records. Target: `churned` (0 = active, 1 = churned within next 30 days). Positive class prevalence = 1.0% (5,000 churn events).
- Feature Engineering: Engineers added feature `support_tickets_last_30_days` and `account_cancellation_survey_score`.
- Preprocessing: Standard Scaler fitted on the entire dataset prior to 80/20 train/test random split.
- Reported Results: XGBoost achieved 96.5% ROC-AUC and 98.9% Accuracy on the test set.

**Expected Output Format:**  
Markdown document with sections: '### Target Leakage and Preprocessing Contamination', '### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)', and '### Rigorous Evaluation Protocol Recommendation'.

**Reference Ground Truth / Canonical Answer:**  
### Target Leakage and Preprocessing Contamination
1. Direct Target Leakage: The feature `account_cancellation_survey_score` is collected only after a user initiates cancellation. Including a post-churn action as a predictive feature gives the model hindsight knowledge of the target, guaranteeing near-perfect training scores that collapse in production.
2. Data Leakage via Preprocessing: Fitting `StandardScaler` across the entire 500,000 records before splitting leaks test set distribution statistics (mean and variance) into the training fold, violating train/test isolation.

### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)
1. Accuracy Deception: In a dataset with 1% churn, a trivial dummy model that predicts `churned = 0` for every user achieves 99.0% Accuracy while catching zero churners.
2. ROC-AUC Distortion: ROC-AUC evaluates True Positive Rate vs False Positive Rate ($FPR = FP / (FP + TN)$). Because the negative class is massive ($TN = 99\%$ of data), the denominator of FPR is huge. A model producing thousands of False Positives still reports an artificially microscopic FPR, driving ROC-AUC to 96% while precision remains dismally low (< 10%).

### Rigorous Evaluation Protocol Recommendation
1. Metric Realignment: Discard ROC-AUC as primary metric; adopt Precision-Recall AUC (PR-AUC / Average Precision) and evaluate F_beta score at operational decision thresholds.
2. Temporal Validation Split: Random splitting leaks temporal trends; use strict Out-Of-Time (OOT) validation (train on Months 1-6, evaluate on Month 7).
3. Feature Auditing: Restrict features strictly to telemetry generated prior to the start of the prediction window.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Target Leakage and Preprocessing Contamination",
    "### The Imbalanced Metric Illusion (ROC-AUC vs PR-AUC)",
    "### Rigorous Evaluation Protocol Recommendation"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "accuracy is fine",
    "auc proves model is good"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies post-churn survey target leakage, scaler pre-split leakage, explains why high TN inflates ROC-AUC on 1% imbalanced data, and prescribes PR-AUC with temporal split validation.
- **Completeness:** Covers leakage analysis, mathematical metric critique, and concrete remediation protocol.
- **Coherence:** Structured statistical learning critique.
- **Relevance:** Direct focus on empirical machine learning methodology.

**Constraints and Prohibited Assumptions:**  
Assume standard binary classification evaluation theory.

---

### AETHER-TASK-037: Cloud Security Architecture Critique: Over-Permissioned AWS IAM Wildcard Policies

- **Task ID (UUID):** `590c6680-1550-5044-b1d9-b7f06d8a1a8d`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Cloud security architecture critique analyzing privilege escalation primitives and least-privilege policy engineering.

**Prompt:**  
Critique the provided AWS IAM Policy attached to an automated CI/CD deployment role. Identify violations of the Principle of Least Privilege, evaluate privilege escalation vectors (`iam:PassRole`, `sts:AssumeRole`), and draft a hardened, least-privilege IAM policy document in valid JSON.

**Input Material / Context:**  
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowDeploymentActions",
      "Effect": "Allow",
      "Action": [
        "s3:*",
        "lambda:*",
        "iam:PassRole"
      ],
      "Resource": "*"
    }
  ]
}
```

**Expected Output Format:**  
Markdown document with sections: '### IAM Privilege Escalation Critique', '### Blast Radius Assessment', and '### Hardened IAM Policy JSON'.

**Reference Ground Truth / Canonical Answer:**  
### IAM Privilege Escalation Critique
1. Unrestricted `iam:PassRole` on Resource `*`: This is a critical privilege escalation vector. An attacker or compromised CI/CD pipeline script can pass ANY high-privilege IAM role (including full `AdministratorAccess`) to a new Lambda function, and then invoke the Lambda function to execute arbitrary commands with full AWS root-equivalent administrative permissions.
2. Wildcard Actions (`s3:*`, `lambda:*`): Grants destructive administrative privileges, including deleting all S3 buckets, purging customer backups, deleting KMS encryption keys, and disabling security logging.
3. Global Resource Wildcard (`Resource: *`): Removes all boundary scoping, allowing the CI/CD job to tamper with infrastructure outside its designated project or environment.

### Blast Radius Assessment
If CI/CD credentials (e.g. GitHub Actions runner token) leak, the blast radius is total AWS account compromise. The attacker can exfiltrate all company S3 data and elevate themselves to permanent account superadmin via Lambda role assumption.

### Hardened IAM Policy JSON
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ScopedS3Deployment",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::prod-app-assets-bucket",
        "arn:aws:s3:::prod-app-assets-bucket/*"
      ]
    },
    {
      "Sid": "ScopedLambdaUpdate",
      "Effect": "Allow",
      "Action": [
        "lambda:UpdateFunctionCode",
        "lambda:UpdateFunctionConfiguration"
      ],
      "Resource": "arn:aws:lambda:us-east-1:123456789012:function:prod-order-service"
    },
    {
      "Sid": "ConstrainedPassRole",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": "arn:aws:iam::123456789012:role/prod-order-service-execution-role",
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": "lambda.amazonaws.com"
        }
      }
    }
  ]
}
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### IAM Privilege Escalation Critique",
    "### Blast Radius Assessment",
    "### Hardened IAM Policy JSON"
  ],
  "max_words": 750,
  "min_words": 150,
  "forbidden_terms": [
    "wildcards are safe",
    "developer convenience"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies iam:PassRole wildcard privilege escalation, explains Lambda role assumption exploit, scopes down S3/Lambda actions, and restricts PassRole with `iam:PassedToService` condition in valid JSON.
- **Completeness:** Covers vulnerability diagnosis, blast radius, and syntactically valid JSON policy.
- **Coherence:** Structured cloud security assessment conforming to CIS AWS Foundations Benchmark.
- **Relevance:** Direct focus on AWS IAM security architecture.

**Constraints and Prohibited Assumptions:**  
Assume standard AWS IAM policy syntax.

---

### AETHER-TASK-038: Distributed Consensus Failure Critique: Multi-Paxos Master Lease Expiration Under Partition

- **Task ID (UUID):** `f0410a42-6db8-5fde-b9d3-3e3489b71982`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Formal distributed consensus critique requiring linearizability violation proof under concurrent clock drift and network partition anomalies.

**Prompt:**  
Critique a distributed key-value storage engine implementation that utilizes Multi-Paxos with master leases for low-latency read optimization. Analyze a critical safety violation where clock drift and asymmetric network partitions cause two nodes to believe they hold a valid master lease simultaneously. Formulate a rigorous proof demonstrating how linearizability is violated, and propose a provably safe lease renewal and read-index protocol.

**Input Material / Context:**  
Cluster Protocol Specification:
- Multi-Paxos with Master Lease: The elected leader L1 acquires a 5-second lease by achieving consensus from a majority of nodes at time t0 (local clock). L1 serves local reads without running Paxos rounds during [t0, t0 + 5s].
- Network Topology: 5 nodes (L1, N2, N3, N4, N5). Quorum size = 3.
- Failure Event:
  * At t=0, L1 renews lease until t=5.0s on L1's local clock. Majority nodes (N2, N3) acknowledge lease grant until their local clock t=5.0s.
  * At t=2.0s, network partitions L1 from all other nodes. L1 experiences severe clock drift (local oscillator slows down or NTP step adjustment occurs, so L1's clock reads t=3.5s when physical time is t=6.5s).
  * Meanwhile, N2, N3, N4 time out at physical time t=5.1s, elect N2 as new leader, grant N2 a new lease, and N2 commits write X = 'v2'.
  * At physical time t=6.5s, a client queries L1 for key X.

**Expected Output Format:**  
Markdown document with sections: '### Protocol Safety Failure Breakdown', '### Linearizability Violation Proof', and '### Safe Lease Mechanics and Read-Index Protocol'.

**Reference Ground Truth / Canonical Answer:**  
### Protocol Safety Failure Breakdown
The catastrophic protocol failure arises from assuming that local physical clocks can substitute for consensus without bounded drift guarantees:
1. Dual Master State (Split-Lease): Due to clock drift, L1's local clock at physical time t=6.5s reads t=3.5s. L1 believes its 5-second lease is still valid ($3.5s < 5.0s$). Meanwhile, surviving nodes N2-N5 have legitimately advanced past t=5.0s on their clocks, expired L1's lease, formed a majority quorum, elected N2, and granted N2 a new master lease.
2. Asymmetric Information: Two leaders (L1 and N2) believe they hold exclusive read leases simultaneously.

### Linearizability Violation Proof
Linearizability requires that if operation $B$ starts after operation $A$ completes in real physical time, $B$ must observe the state resulting from $A$ (or later):
- At physical time t=5.5s, Client 1 writes $X = 'v2'$ through new leader N2. N2 achieves consensus across N2, N3, N4 and acknowledges commit to Client 1 ($A$ completes).
- At physical time t=6.5s, Client 2 reads $X$ from L1. Because L1 believes its local lease is valid, it serves the read locally from memory and returns stale value $X = 'v1'$ ($B$ starts after $A$ finishes, but returns state prior to $A$).
This directly violates linearizability (stale read anomaly) and breaks external consistency.

### Safe Lease Mechanics and Read-Index Protocol
1. TrueTime / Monotonic Clock Drift Bounding: If using physical leases, lease expiration must incorporate the maximum clock drift rate $\epsilon$: Leader's lease duration is calculated as $T_{lease} \cdot (1 - \epsilon)$, while followers grant for $T_{lease} \cdot (1 + \epsilon)$. Furthermore, leases must query monotonic clocks (`CLOCK_MONOTONIC_RAW`) to prevent NTP step adjustments.
2. Read-Index Protocol (Alternative with Zero Clock Assumptions): Eliminate master leases. When a leader receives a read, it records its current commit index (`read_index`), sends a fast heartbeat to a majority quorum to confirm it is still the legitimate leader, waits for its state machine to apply up to `read_index`, and then returns the read. This achieves strictly linearizable reads without relying on physical clock synchrony.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Protocol Safety Failure Breakdown",
    "### Linearizability Violation Proof",
    "### Safe Lease Mechanics and Read-Index Protocol"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "trivial problem",
    "clocks never drift"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details dual master state arising from clock drift/partition, constructs formal real-time linearizability violation proof (Client 2 reads stale v1 after Client 1 committed v2), and specifies drift-bounded leases or Raft/Paxos Read-Index protocol.
- **Completeness:** Covers protocol breakdown, formal proof, and robust consensus remediation.
- **Coherence:** Rigorous distributed systems theory conforming to Lamport and Spanner literature.
- **Relevance:** Strict focus on consensus safety and linearizability.

**Constraints and Prohibited Assumptions:**  
Assume asynchronous network model with non-synchronized physical clocks.

---

### AETHER-TASK-039: Cryptographic Protocol Flaw Critique: Bleichenbacher RSA PKCS#1 v1.5 Padding Oracle

- **Task ID (UUID):** `f71b5525-398a-5fa0-948b-008ea904f335`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Advanced cryptographic analysis requiring mathematical understanding of RSA homomorphic blinding attacks and constant-time side-channel defense engineering.

**Prompt:**  
Perform a deep cryptographic audit of an SSL/TLS server implementation that utilizes RSA decryption with PKCS#1 v1.5 padding. Critique the server's error response handling, explain the mathematical foundation of Bleichenbacher's Million Message Attack (chosen ciphertext attack), and prescribe the exact constant-time countermeasures required by RFC 5246 and modern TLS 1.3 standards.

**Input Material / Context:**  
Server Decryption Routine:
```python
def decrypt_pre_master_secret(ciphertext, private_key):
    plaintext = rsa_raw_decrypt(ciphertext, private_key)
    # Check PKCS#1 v1.5 padding: starts with 0x00 0x02
    if plaintext[0] != 0x00 or plaintext[1] != 0x02:
        return send_error_response('ERR_INVALID_PKCS_PADDING')
    # Find 0x00 delimiter
    sep_idx = plaintext.find(b'\x00', 2)
    if sep_idx == -1:
        return send_error_response('ERR_INVALID_FORMAT')
    pre_master_secret = plaintext[sep_idx + 1:]
    if len(pre_master_secret) != 48:
        return send_error_response('ERR_BAD_LENGTH')
    return compute_master_secret(pre_master_secret)
```

**Expected Output Format:**  
Markdown document with sections: '### Padding Oracle Vulnerability Mechanism', '### Bleichenbacher Mathematical Attack Walkthrough', and '### Constant-Time Defense and Protocol Deprecation'.

**Reference Ground Truth / Canonical Answer:**  
### Padding Oracle Vulnerability Mechanism
The implementation provides an active chosen-ciphertext padding oracle. By returning distinct error messages (`ERR_INVALID_PKCS_PADDING`, `ERR_INVALID_FORMAT`, `ERR_BAD_LENGTH`) or exhibiting observable timing discrepancies during validation, the server informs an external adversary whether an arbitrarily chosen ciphertext decrypts to a plaintext conforming to the PKCS#1 v1.5 structure ($0x00 || 0x02 || PS || 0x00$).

### Bleichenbacher Mathematical Attack Walkthrough
Let RSA public key be $(e, n)$ with $k$-byte modulus. A plaintext $m$ is 'PKCS conforming' if $2 B \le m < 3 B$, where $B = 2^{8(k-2)}$.
1. Multiplicative Homomorphism: The attacker intercepts target ciphertext $c = m^e \pmod n$.
2. Ciphertext Blinding: The attacker picks candidate integers $s$ and computes $c' = c \cdot s^e \pmod n = (m \cdot s)^e \pmod n$.
3. Query Oracle: The attacker submits $c'$ to the server. If the server does not return `ERR_INVALID_PKCS_PADDING`, the attacker learns that $(m \cdot s) \pmod n$ lies within $[2B, 3B - 1]$.
4. Interval Narrowing: By iteratively searching for values of $s_i$ and intersecting the resulting arithmetic intervals, the attacker reduces the solution space for $m$ until a single value remains, completely decrypting the session's Pre-Master Secret without ever recovering the private key.

### Constant-Time Defense and Protocol Deprecation
1. RFC 5246 Defensive Decryption: If padding verification fails, do NOT emit an error. Generate 48 random bytes deterministically, proceed with pseudo-master secret computation, and let the handshake fail later during the `Finished` message verification in constant time.
2. Constant-Time Execution: Ensure that every check (padding bytes, delimiter search, length check) executes in strictly constant time without data-dependent branches or memory lookup patterns (mitigating Marvin / ROBOT attacks).
3. Protocol Deprecation: Completely eliminate static RSA key exchange. Enforce Ephemeral Diffie-Hellman (ECDHE) with forward secrecy, as mandated in TLS 1.3 (RFC 8446).

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Padding Oracle Vulnerability Mechanism",
    "### Bleichenbacher Mathematical Attack Walkthrough",
    "### Constant-Time Defense and Protocol Deprecation"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "unbreakable",
    "simple patch"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details Bleichenbacher chosen-ciphertext padding oracle mechanics, formalizes interval narrowing [2B, 3B-1], explains RFC 5246 constant-time fake random secret generation, and prescribes ECDHE/TLS 1.3 transition.
- **Completeness:** Covers error leakage, algebraic attack formulation, constant-time software defense, and modern protocol standards.
- **Coherence:** Rigorous cryptographic security analysis.
- **Relevance:** Strict focus on public-key cryptanalysis and side-channel mitigation.

**Constraints and Prohibited Assumptions:**  
Assume standard 2048-bit RSA encryption under PKCS#1 v1.5.

---

### AETHER-TASK-040: Empirical AI Research Methodology Critique: Confounded Benchmarks and Baseline Controls

- **Task ID (UUID):** `611cd06e-beb7-5879-9481-283a1b6e156e`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `CALIBRATION`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Formal scientific critique evaluating experimental control rigor, test-time compute confounding, and statistical validity in multi-agent systems.

**Prompt:**  
Perform a peer-review methodology critique of a preprint claiming that a novel multi-agent prompting architecture achieves a '42% performance breakthrough' over single-agent models. Critique the experimental design for confounded variables (varying prompt token budgets, heterogeneous temperature settings, selective benchmark reporting, lack of statistical significance tests), and formulate a scientifically rigorous experimental control protocol.

**Input Material / Context:**  
Preprint Abstract & Experimental Section:
- Claim: 'Multi-Agent HiveMind (MAHM) achieves 88.4% on GSM8K, outperforming single-agent GPT-4 (62.2%) by 42% relative improvement.'
- Single-Agent Setup: Model queried once with zero-shot prompt: 'Solve this problem: {problem}'. Temperature = 0.0. Max tokens = 256. (Total tokens used per problem: 180).
- Multi-Agent Setup: 5 specialized agents (Planner, Decomposer, Solver, Verifier, Judge) engage in 4 iterative deliberation rounds. Verifier tests Python code up to 5 times. Temperature = 0.7. (Total tokens used per problem: 4,200).
- Statistical Reporting: Results reported from a single evaluation run over an arbitrary 100-sample subset of GSM8K. No standard deviation, confidence intervals, or p-values reported.

**Expected Output Format:**  
Markdown document with sections: '### Fatal Methodological Confounders', '### Compute and Information Disparity Analysis', and '### Rigorous Experimental Control Protocol'.

**Reference Ground Truth / Canonical Answer:**  
### Fatal Methodological Confounders
1. Confounded Inference Compute Budget: The comparison is fundamentally invalid. The single-agent baseline used 180 tokens; the multi-agent framework consumed 4,200 tokens (a 23.3x compute disparity!). The observed gain is likely attributable entirely to test-time compute scaling (Chain-of-Thought search, iterative sampling) rather than agentic 'collaboration'.
2. Tool and Grounding Asymmetry: The multi-agent pipeline includes a Python code execution verifier with 5 retry attempts. The single-agent baseline was deprived of code execution and forced into pure mental arithmetic. Comparing a code-interpreter pipeline to a zero-shot text model conflates tool usage with architecture.
3. Prompt and Search Asymmetry: Single-agent was tested zero-shot without Chain-of-Thought (CoT), whereas multi-agent used multi-turn decomposed reasoning. A single agent with CoT and Majority Voting (Self-Consistency @ N=23) would likely match or exceed the multi-agent score at identical compute cost.

### Compute and Information Disparity Analysis
- Sample Size Bias: Evaluating on an arbitrary 100-problem subset rather than the full 1,319 GSM8K test set introduces severe selection variance ($\pm 9.8\%$ margin of error at $95\%$ confidence).
- Zero Statistical Rigor: Reporting a single deterministic run without bootstrap confidence intervals or paired statistical significance testing ($p < 0.05$) renders the reported delta scientifically meaningless.

### Rigorous Experimental Control Protocol
1. Iso-Compute Normalization: Benchmark the multi-agent architecture against single-agent baselines matching equal total token budgets and equal LLM forward passes (e.g. Single-Agent CoT with Self-Consistency @ K samples, Best-of-N search).
2. Iso-Tool Normalization: Provide both baseline and multi-agent pipelines with identical tool interfaces (e.g., Python REPL access).
3. Comprehensive Benchmarking: Run on the full test sets across diverse domains (GSM8K, MATH, HumanEval).
4. Statistical Significance: Execute across 5 distinct random seeds; report mean, standard deviation, and paired Wilcoxon signed-rank tests with $p < 0.01$ significance thresholds.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Fatal Methodological Confounders",
    "### Compute and Information Disparity Analysis",
    "### Rigorous Experimental Control Protocol"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "great paper",
    "groundbreaking result"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies inference compute disparity (23x token difference), tool asymmetry (Python execution vs mental arithmetic), zero-shot vs CoT/Self-Consistency confounding, small sample variance, and specifies iso-compute/iso-tool controls with statistical significance testing.
- **Completeness:** Covers all confounding variables, compute discrepancies, statistical reporting flaws, and formal protocol design.
- **Coherence:** Structured academic peer-review critique conforming to top-tier AI conference standards (NeurIPS, ICML).
- **Relevance:** Strict focus on empirical research methodology.

**Constraints and Prohibited Assumptions:**  
Assume standard empirical evaluation practices in generative AI and natural language processing.

---

### AETHER-TASK-041: Binary Search Loop Invariant and Off-by-One Boundary Verification

- **Task ID (UUID):** `7e855581-9716-5cee-b45b-be5639744f95`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Analysis of standard canonical binary search half-open interval algorithm.

**Prompt:**  
Analyze the provided binary search implementation. Prove the loop invariant, identify whether an off-by-one error or infinite loop exists under specific edge cases (empty list, target absent, target at index 0, duplicate elements), and provide a formal correctness proof establishing termination.

**Input Material / Context:**  
```python
def binary_search(arr: list[int], target: int) -> int:
    low = 0
    high = len(arr)
    while low < high:
        mid = (low + high) // 2
        if arr[mid] < target:
            low = mid + 1
        else:
            high = mid
    if low < len(arr) and arr[low] == target:
        return low
    return -1
```

**Expected Output Format:**  
Markdown document with sections: '### Loop Invariant Definition', '### Boundary Edge-Case Analysis', and '### Termination Proof'.

**Reference Ground Truth / Canonical Answer:**  
### Loop Invariant Definition
The search interval is represented as a half-open interval `[low, high)`. The invariant is: If `target` exists in `arr`, its first occurrence must lie within `arr[low:high]`. For all `i < low`, `arr[i] < target`. For all `j >= high`, `arr[j] >= target`.

### Boundary Edge-Case Analysis
1. Empty list (`len(arr) == 0`): `low = 0, high = 0`. The condition `low < high` is immediately false. Post-condition check `low < len(arr)` evaluates `0 < 0` (false), returning -1 cleanly.
2. Target absent: The loop narrows `[low, high)` until `low == high`. The post-condition check verifies if `arr[low] == target`. Since target is absent, it returns -1.
3. Target at index 0: If `target == arr[0]`, `arr[mid] >= target` branches to `high = mid`. The interval shrinks to `[0, 1)`, `mid = 0`, then `high = 0`, terminating with `low = 0`. `arr[0] == target` matches, returning index 0.
4. Duplicate elements: When `arr[mid] == target`, `high = mid` discards right elements and searches left, correctly finding the *first* (leftmost) occurrence of `target`.

### Termination Proof
At each step, `mid = (low + high) // 2`. Because `low < high`, `low <= mid < high`. If `arr[mid] < target`, `low` increases to `mid + 1 > low`. If `arr[mid] >= target`, `high` decreases to `mid < high`. Thus, the integer range `(high - low)` decreases strictly monotonically by at least 1 in every iteration, guaranteeing termination in at most `ceil(log2(N)) + 1` steps.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Loop Invariant Definition",
    "### Boundary Edge-Case Analysis",
    "### Termination Proof"
  ],
  "max_words": 650,
  "min_words": 120,
  "forbidden_terms": [
    "flawed",
    "incorrect implementation"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Correctly identifies that the implementation implements lower_bound on half-open interval [low, high), is free of off-by-one errors, handles all edge cases cleanly, and terminates monotonically.
- **Completeness:** Explicitly analyzes empty array, absent target, index 0, duplicates, and presents formal termination invariant.
- **Coherence:** Rigorous mathematical logic with formal interval notation.
- **Relevance:** Direct focus on algorithmic invariants without irrelevant language trivia.

**Constraints and Prohibited Assumptions:**  
Assume arr is sorted in non-decreasing order.

---

### AETHER-TASK-042: Asynchronous Event Loop Starvation and Threadpool Task Offloading

- **Task ID (UUID):** `fe239eff-c443-5576-8093-9fcf9cea3a79`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Concurrency analysis of asynchronous I/O frameworks under synchronous CPU-bound contention.

**Prompt:**  
Analyze an asynchronous Python asyncio web service experiencing severe latency degradation and request timeouts under moderate load. Diagnose the concurrency bug causing event loop starvation, quantify the blocking duration, and propose an architecture-compliant threadpool offloading fix using `loop.run_in_executor`.

**Input Material / Context:**  
```python
import asyncio
import hashlib
from fastapi import FastAPI

app = FastAPI()

@app.post('/compute-hash')
async def compute_hash(payload: str):
    # CPU-intensive key derivation
    key = payload.encode('utf-8')
    for _ in range(5_000_000):
        key = hashlib.sha256(key).digest()
    return {'hash': key.hex()}
```

**Expected Output Format:**  
Markdown document with sections: '### Starvation Diagnosis', '### Event Loop Telemetry Impact', and '### Offloading Solution'.

**Reference Ground Truth / Canonical Answer:**  
### Starvation Diagnosis
The endpoint is declared `async def compute_hash`, but it executes a synchronous, CPU-intensive tight loop performing 5,000,000 SHA-256 iterations directly inside the coroutine. In `asyncio`, cooperative multitasking requires coroutines to yield control via `await`. Because this CPU loop never yields, it monopolizes the single OS thread running the event loop, blocking all other pending network I/O, heartbeats, and concurrent request scheduling.

### Event Loop Telemetry Impact
1. Latency Spike: While one request is executing (~300-800 ms of continuous CPU work depending on CPU clock), the event loop cannot process socket accept, read, or write events.
2. Cascading Timeouts: Incoming HTTP connections queue in the OS kernel TCP listen backlog (`somaxconn`). Once the backlog fills or client timeouts (e.g. 5s) elapse, reverse proxies (e.g. Nginx) drop connections with 504 Gateway Timeout.

### Offloading Solution
CPU-bound tasks must be offloaded to a `ThreadPoolExecutor` or `ProcessPoolExecutor`:
```python
import asyncio
import hashlib
from concurrent.futures import ProcessPoolExecutor
from fastapi import FastAPI

app = FastAPI()
executor = ProcessPoolExecutor(max_workers=4)

def _cpu_bound_hash(payload: str) -> str:
    key = payload.encode('utf-8')
    for _ in range(5_000_000):
        key = hashlib.sha256(key).digest()
    return key.hex()

@app.post('/compute-hash')
async def compute_hash(payload: str):
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(executor, _cpu_bound_hash, payload)
    return {'hash': result}
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Starvation Diagnosis",
    "### Event Loop Telemetry Impact",
    "### Offloading Solution"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "multiprocessing.dummy"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Correctly diagnoses CPU-bound blocking in single-threaded event loop and provides valid offloading using run_in_executor with ProcessPoolExecutor or ThreadPoolExecutor.
- **Completeness:** Covers event loop stall mechanism, network queuing fallout, and correct asynchronous wrapper code.
- **Coherence:** Clear separation between architectural diagnosis, failure telemetry, and working code remedy.
- **Relevance:** Strict focus on asyncio concurrency models.

**Constraints and Prohibited Assumptions:**  
Assume standard CPython with Global Interpreter Lock (GIL). Note ProcessPoolExecutor avoids GIL contention for heavy CPU hashing.

---

### AETHER-TASK-043: Raft Leader Election Split-Vote Resolution and Term Monotonicity

- **Task ID (UUID):** `bb480083-b80f-5309-880c-3c2c5f0b838a`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Distributed consensus protocol analysis involving quorum arithmetic, candidate states, and randomized symmetry breaking.

**Prompt:**  
Analyze a 5-node Raft consensus cluster (Nodes S1, S2, S3, S4, S5) experiencing simultaneous election timeouts in Term 1. Trace the split-vote occurrence, demonstrate why no candidate wins a majority, and explain how randomized election timeouts restore leadership in Term 2 while preserving term monotonicity and log safety.

**Input Material / Context:**  
Cluster state at Term 1:
- Leader S1 crashes.
- Current Term on all surviving nodes = 1.
- Node S2 and S3 time out simultaneously at t=150ms and increment Term to 2.
- S2 requests votes from S1, S3, S4, S5.
- S3 requests votes from S1, S2, S4, S5.
- S4 grants vote to S2 first. S5 grants vote to S3 first.

**Expected Output Format:**  
Markdown document with sections: '### Term 1 Split Vote Scenario', '### Quorum Arithmetic and Deadlock', and '### Term 2 Resolution via Randomized Timeouts'.

**Reference Ground Truth / Canonical Answer:**  
### Term 1 Split Vote Scenario
Nodes S2 and S3 transition to Candidate state, increment their term to 2, and vote for themselves:
- S2 has 1 vote (self: S2).
- S3 has 1 vote (self: S3).
- S4 receives RequestVote from S2 first and casts its vote for S2 in Term 2. S4 cannot vote again in Term 2 (at most one vote per term).
- S5 receives RequestVote from S3 first and casts its vote for S3 in Term 2. S5 cannot vote again in Term 2.
- Node S1 is offline and unreachable.

### Quorum Arithmetic and Deadlock
In a 5-node cluster, a majority quorum requires `floor(N/2) + 1 = floor(5/2) + 1 = 3` votes.
- S2 vote total = 2 votes (S2, S4).
- S3 vote total = 2 votes (S3, S5).
Neither candidate reaches 3 votes. Because neither candidate achieves a majority, neither can transition to Leader. Without further action, an election deadlock occurs.

### Term 2 Resolution via Randomized Timeouts
Raft resolves split votes through randomized election timeouts (typically 150-300 ms):
1. Each candidate resets its election timer with a randomized duration.
2. Suppose S2 draws 170 ms and S3 draws 280 ms.
3. S2 times out first, increments term to 3, votes for itself, and broadcasts RequestVote(Term=3).
4. S4 and S5 have higher current term (3 > 2), so they grant their Term 3 votes to S2 (assuming S2's log is up-to-date).
5. S2 gathers 3 votes (S2, S4, S5), achieves majority quorum, transitions to Leader, and immediately broadcasts AppendEntries heartbeats.
6. When S3 receives the heartbeat with Term 3 >= current Term, S3 recognizes S2 as leader and reverts to Follower.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Term 1 Split Vote Scenario",
    "### Quorum Arithmetic and Deadlock",
    "### Term 2 Resolution via Randomized Timeouts"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "paxos",
    "viewstamped"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurate majority calculation (3 of 5), vote tallying (2 for S2, 2 for S3), term transition explanation, and randomized timer resolution mechanics.
- **Completeness:** Covers vote constraints per term, candidate state machine, and heartbeat transition back to follower.
- **Coherence:** Structured narrative aligned with the formal Raft consensus specification.
- **Relevance:** Strictly adheres to Raft election mechanics without extraneous consensus comparisons.

**Constraints and Prohibited Assumptions:**  
Assume all surviving nodes have identical log histories up to the crash of S1.

---

### AETHER-TASK-044: Chandy-Lamport Distributed Snapshot Channel State Invariant under In-Flight Asymmetry

- **Task ID (UUID):** `00ab1001-a924-57a4-a2ce-41c8962c93f0`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Advanced distributed systems algorithm requiring concurrent marker propagation tracing and channel state recording.

**Prompt:**  
Execute a formal execution trace of the Chandy-Lamport distributed snapshot algorithm across three nodes (A, B, C) with in-flight message transit. Given asymmetric network latencies and concurrent marker transmissions, trace the recorded local states and incoming channel states. Prove that the recorded global state represents a consistent cut that is causally reachable from the initial state.

**Input Material / Context:**  
Nodes: A, B, C connected via FIFO channels.
Initial Balances: A = $100, B = $50, C = $30. Total system money = $180.
Events:
1. Node A sends $20 to B (message m1).
2. Node A initiates Snapshot: records local state (Balance=$80) and sends Marker on all outgoing channels (to B, to C).
3. Node B receives m1 ($20) from A.
4. Node B sends $10 to C (message m2).
5. Node B receives Marker from A.
6. Node C receives Marker from A.
7. Node C receives m2 ($10) from B.
8. Node C receives Marker from B.
FIFO assumption holds on all directed channels.

**Expected Output Format:**  
Markdown document with sections: '### Node and Channel State Trace', '### Recorded Global Snapshot Vector', and '### Consistent Cut Proof and Invariant Verification'.

**Reference Ground Truth / Canonical Answer:**  
### Node and Channel State Trace
1. Node A Trace:
   - Event 1: Node A sends m1 ($20) to B. Local balance becomes $100 - $20 = $80.
   - Event 2: Node A initiates snapshot: records its local state as $80. Sends Marker to B (channel A -> B) and Marker to C (channel A -> C).

2. Node B Trace (FIFO Channel A -> B: m1 arrives before Marker):
   - Event 3: Node B receives m1 ($20) from A. Local balance becomes $50 + $20 = $70.
   - Event 4: Node B sends m2 ($10) to C. Local balance becomes $70 - $10 = $60.
   - Event 5: Node B receives Marker from A (first time B sees marker). B immediately records its local state as $60. Because m1 arrived before the marker, channel A -> B is marked empty []. B starts recording incoming messages on channel C -> B. B forwards Marker on all outgoing channels (to A, to C).

3. Node C Trace (FIFO Channels A -> C and B -> C):
   - Event 6: Node C receives Marker from A (first time C sees marker). C immediately records its local state as $30. Channel A -> C is marked empty []. C starts recording incoming messages on channel B -> C. C forwards Marker on all outgoing channels (to A, to B).
   - Event 7: Node C receives m2 ($10) from B. Because channel B -> C is currently in recording state (C has seen Marker from A but not yet from B), message m2 ($10) is recorded into Channel State (B -> C). C's local state remains unchanged ($30).
   - Event 8: Node C receives Marker from B. C stops recording channel B -> C. Channel B -> C state is finalized as [$10].

### Recorded Global Snapshot Vector
- Local Node States:
  * Node A: $80
  * Node B: $60
  * Node C: $30
- Channel States:
  * Channel A -> B: [] (empty)
  * Channel A -> C: [] (empty)
  * Channel B -> A: [] (empty)
  * Channel C -> A: [] (empty)
  * Channel C -> B: [] (empty)
  * Channel B -> C: [$10] (message m2 in-flight)
Total Recorded Money = $80 + $60 + $30 + $10 = $180.

### Consistent Cut Proof and Invariant Verification
The invariant $\sum \text{Nodes} + \sum \text{Channels} = \$180$ is preserved exactly. The snapshot defines a consistent cut: for every event $e$ included in the snapshot, all events that causally preceded $e$ are also included. Under the FIFO channel invariant, every message sent before the sender's marker is either received before the receiver's marker (recorded in local state) or arrives while the channel is being recorded (recorded in channel state). No message is recorded as received before it was sent, demonstrating strict correctness of the Chandy-Lamport recording protocol under asynchronous FIFO communication.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Node and Channel State Trace",
    "### Recorded Global Snapshot Vector",
    "### Consistent Cut Proof and Invariant Verification"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "vector clocks",
    "lossy"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately traces FIFO marker mechanics, records exact node balances ($80, $60, $30) and channel state (m2=$10), verifies total invariant ($180), and proves consistent cut.
- **Completeness:** Covers FIFO channel mechanics, marker forwarding rules, channel recording activation/termination, and formal invariant conservation.
- **Coherence:** Rigorous distributed systems logic following Chandy-Lamport (1985).
- **Relevance:** Strict focus on snapshot algorithm mechanics.

**Constraints and Prohibited Assumptions:**  
Assume reliable FIFO point-to-point communication channels and non-faulty nodes.

---

### AETHER-TASK-045: Zero-Knowledge Range Proof Soundness and Rank-1 Constraint System Verification

- **Task ID (UUID):** `84f0703a-662e-5128-821f-6f1df1c32fdb`
- **Domain / Category:** Technical Reasoning
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Cryptographic zero-knowledge proof theory requiring arithmetization into R1CS constraint systems and formal soundness verification.

**Prompt:**  
Construct and verify a Rank-1 Constraint System (R1CS) representing an arithmetic range proof verifying that a private witness integer $x$ satisfies $0 \le x < 8$ (i.e. $x \in [0, 7]$) without revealing $x$. Decompose the constraint into binary bit-decomposition gates, express the constraints in standard matrix form $A w \circ B w = C w$, and prove why the absence of boolean enforcement constraints ($b_i (1 - b_i) = 0$) completely destroys proof soundness.

**Input Material / Context:**  
Witness vector format: w = [1, x, b0, b1, b2]^T
Target: Prove x is a 3-bit unsigned integer.
Target bounds: x = b0 * 1 + b1 * 2 + b2 * 4, where b0, b1, b2 in {0, 1}.

**Expected Output Format:**  
Markdown document with sections: '### Arithmetic Bit Decomposition', '### R1CS Matrix Formulations', and '### Soundness Vulnerability Analysis'.

**Reference Ground Truth / Canonical Answer:**  
### Arithmetic Bit Decomposition
To prove $0 \le x < 8$ over a large prime finite field $\mathbb{F}_p$, we decompose $x$ into its 3 binary digits:
$x = b_0 \cdot 2^0 + b_1 \cdot 2^1 + b_2 \cdot 2^2 = b_0 + 2 b_1 + 4 b_2$.
For this decomposition to be valid and sound, each variable $b_i$ must be strictly boolean: $b_i \in \{0, 1\}$. In arithmetic fields, this condition is enforced by the quadratic constraint:
$b_i \cdot (1 - b_i) = 0 \iff b_i - b_i^2 = 0$.

### R1CS Matrix Formulations
The witness vector is $w = [1, x, b_0, b_1, b_2]^T$.
We construct 4 R1CS constraints of the form $(A_k \cdot w) \times (B_k \cdot w) = (C_k \cdot w)$:
1. Constraint 1 (Boolean check for $b_0$):
   - $A_1 = [0, 0, 1, 0, 0] \implies b_0$
   - $B_1 = [1, 0, -1, 0, 0] \implies 1 - b_0$
   - $C_1 = [0, 0, 0, 0, 0] \implies 0$
2. Constraint 2 (Boolean check for $b_1$):
   - $A_2 = [0, 0, 0, 1, 0] \implies b_1$
   - $B_2 = [1, 0, 0, -1, 0] \implies 1 - b_1$
   - $C_2 = [0, 0, 0, 0, 0] \implies 0$
3. Constraint 3 (Boolean check for $b_2$):
   - $A_3 = [0, 0, 0, 0, 1] \implies b_2$
   - $B_3 = [1, 0, 0, 0, -1] \implies 1 - b_2$
   - $C_3 = [0, 0, 0, 0, 0] \implies 0$
4. Constraint 4 (Linear decomposition check):
   - $A_4 = [0, 0, 1, 2, 4] \implies b_0 + 2 b_1 + 4 b_2$
   - $B_4 = [1, 0, 0, 0, 0] \implies 1$
   - $C_4 = [0, 1, 0, 0, 0] \implies x$

### Soundness Vulnerability Analysis
If the prover omits the boolean enforcement constraints $b_i (1 - b_i) = 0$:
The only active constraint is $b_0 + 2 b_1 + 4 b_2 = x$. A malicious prover wanting to prove that an out-of-range value (e.g., $x = 100$) is in $[0, 7]$ can set:
$b_0 = 100, b_1 = 0, b_2 = 0$.
Then $100 + 0 + 0 = 100$, perfectly satisfying Constraint 4! The verifier would accept the proof, completely destroying soundness. Enforcing quadratic constraints $b_i (1 - b_i) = 0$ restricts variables to $\{0, 1\}$, bounding $x$ to $\sum_{i=0}^2 2^i = 7$.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Arithmetic Bit Decomposition",
    "### R1CS Matrix Formulations",
    "### Soundness Vulnerability Analysis"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "bulletproofs",
    "trusted setup"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurate R1CS matrix vectors (A, B, C) for boolean gates and linear reconstruction, and mathematically precise soundness vulnerability proof.
- **Completeness:** Covers all 4 constraint vectors, vector indexing, finite field context, and counterexample.
- **Coherence:** Rigorous cryptographic proof and algebraic formulation.
- **Relevance:** Strict focus on R1CS arithmetization without general ZK fluff.

**Constraints and Prohibited Assumptions:**  
Assume arithmetic over a prime field F_p where p >> 8.

---

### AETHER-TASK-046: Site Reliability Incident Post-Mortem Executive Brief

- **Task ID (UUID):** `61e20471-742a-5787-b959-8a837e2d4f84`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Synthesis of chronological log entries and incident records into a structured executive brief.

**Prompt:**  
Synthesize a timeline of disparate log events, Slack incident chat logs, and monitoring alerts into a blameless Post-Mortem Executive Brief. Structure the summary with a root-cause explanation, impact radius assessment, incident timeline with mean time to recovery (MTTR), and prioritized preventive actions.

**Input Material / Context:**  
Incident Telemetry & Chat Log:
- 14:02 UTC: PagerDuty alert: Alertmanager fires HighErrorRate on PaymentGateway.
- 14:05 UTC: Incident Commander (Marcus) declares SEV-1. War room opened.
- 14:12 UTC: Database team notes connection exhaustion (500/500 connections active on Primary Postgres).
- 14:18 UTC: Root cause identified by Priya: Deploy #1492 at 13:58 omitted connection pool closing in a new retry loop, spawning unclosed connections per retry.
- 14:24 UTC: Decision to rollback Deploy #1492.
- 14:31 UTC: Rollback completed. Connections drop to 120/500.
- 14:38 UTC: 5xx error rate returns to baseline (0.01%). SEV-1 stood down.
- Business Impact: 4,200 checkout attempts failed over 36 minutes; estimated unrecovered revenue: $84,000.

**Expected Output Format:**  
Markdown document with sections: '### Incident Summary & Root Cause', '### Timeline & Recovery Metrics', and '### Remediation Action Items'.

**Reference Ground Truth / Canonical Answer:**  
### Incident Summary & Root Cause
On November 4, 2026, a SEV-1 outage degraded the PaymentGateway service for 36 minutes. The root cause was Deploy #1492, which introduced a retry loop that failed to release database connections upon timeout. This rapidly saturated PostgreSQL's connection pool (reaching the 500-connection ceiling), causing widespread transaction failures across payment processing.

### Timeline & Recovery Metrics
- 13:58 UTC: Deploy #1492 executed.
- 14:02 UTC: Automated alert triggered (Detection Time: 4 minutes).
- 14:05 UTC: SEV-1 declared.
- 14:18 UTC: Root cause isolated to unclosed connection leak.
- 14:31 UTC: Rollback of Deploy #1492 completed.
- 14:38 UTC: Error rate normalized to baseline (MTTR: 36 minutes from alert to resolution).
- Business Impact: 4,200 failed checkout transactions; estimated revenue impact of $84,000.

### Remediation Action Items
1. Static Code Analysis: Implement linting rules requiring context managers (`async with`) on all database connection acquisitions.
2. Connection Pooling Architecture: Introduce PgBouncer connection pooling to isolate application pods from direct database connection ceilings.
3. Staging Stress Tests: Add automated load testing in CI/CD pipeline to validate connection release under simulated network faults.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Incident Summary & Root Cause",
    "### Timeline & Recovery Metrics",
    "### Remediation Action Items"
  ],
  "max_words": 600,
  "min_words": 120,
  "forbidden_terms": [
    "fault of Priya",
    "blame"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts MTTR (36 mins), failed checkout count (4,200), financial impact ($84,000), connection pool exhaustion (500/500), and Deploy #1492 root cause.
- **Completeness:** Covers root cause, timeline with key milestones, MTTR calculation, and concrete technical remediation steps.
- **Coherence:** Maintains professional blameless post-mortem culture tone.
- **Relevance:** Focuses on systems architecture and operational remediation without personal attribution.

**Constraints and Prohibited Assumptions:**  
Follow standard blameless SRE post-mortem principles.

---

### AETHER-TASK-047: Open-Source Software License Compatibility Synthesis

- **Task ID (UUID):** `c1441635-dfc9-51ab-b964-aa5acc481705`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Synthesis of established software license legal frameworks against a specified architectural stack.

**Prompt:**  
Evaluate the legal and architectural compatibility of bundling three open-source third-party dependencies with differing licenses (MIT, Apache 2.0, GPLv3) into a proprietary, closed-source SaaS product. Synthesize the intellectual property obligations, patent grant clauses, and copyleft infection risks into a clear engineering compliance advisory.

**Input Material / Context:**  
Proposed Architecture Dependencies:
1. FastLog (MIT License): Logging utility linked directly into the backend binary.
2. CryptoLib (Apache 2.0 License): Cryptographic primitives used for token signing.
3. GridMesh (GNU GPLv3 License): Graph partitioning library linked statically into an internal microservice running on SaaS cloud servers.

**Expected Output Format:**  
Markdown document with sections: '### License Obligations Matrix', '### Copyleft Risk Analysis', and '### Legal Compliance Recommendation'.

**Reference Ground Truth / Canonical Answer:**  
### License Obligations Matrix
- FastLog (MIT): Permissive. Requires preserving original copyright notice and disclaimer in documentation. Fully compatible with closed-source proprietary distribution.
- CryptoLib (Apache 2.0): Permissive with explicit patent grant. Requires preservation of copyright, NOTICE file, and state-change indications. Fully compatible with proprietary software.
- GridMesh (GPLv3): Strong Copyleft. If distributed to external third parties in binary form, all derivative and statically linked code must be open-sourced under GPLv3.

### Copyleft Risk Analysis
1. SaaS Execution vs Distribution: Under standard GPLv3, running software on remote cloud servers (SaaS) does NOT constitute legal distribution ('conveying'). Unlike AGPLv3 (Affero GPL), GPLv3 obligations to provide source code are not triggered over network access.
2. Static Linking Hazard: If GridMesh binaries are ever distributed to client premises (e.g. on-premises enterprise deployments, mobile apps, or client CLI agents), static linking creates a derivative work that forces open-sourcing the proprietary microservice code.

### Legal Compliance Recommendation
1. SaaS Deployment: Permissible for pure hosted SaaS use, provided the microservice remains strictly internal.
2. Enterprise Guardrail: Prohibit shipping GridMesh in any on-premises appliance or downloadable client package.
3. Architectural Isolation: If future on-premises distribution is anticipated, decouple GridMesh behind an independent gRPC/HTTP process boundary, or replace it with an Apache/MIT alternative.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### License Obligations Matrix",
    "### Copyleft Risk Analysis",
    "### Legal Compliance Recommendation"
  ],
  "max_words": 650,
  "min_words": 150,
  "forbidden_terms": [
    "hire a lawyer immediately",
    "legal disclaimer only"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately distinguishes MIT, Apache 2.0 (patent grant), and GPLv3 copyleft, and correctly identifies that pure SaaS network access does not trigger GPLv3 distribution (unlike AGPLv3).
- **Completeness:** Covers license matrix, static linking risks, SaaS vs on-prem implications, and mitigation recommendations.
- **Coherence:** Structured legal-engineering analysis with clear categorization.
- **Relevance:** Direct focus on intellectual property licensing in cloud architecture.

**Constraints and Prohibited Assumptions:**  
Assume US copyright law and standard FSF licensing definitions.

---

### AETHER-TASK-048: Enterprise Identity Federation Reconciliation - SAML 2.0 vs OIDC/OAuth2

- **Task ID (UUID):** `5b3c9fd4-f4da-50be-97e8-450d27e23a50`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Enterprise security systems synthesis reconciling legacy XML SAML protocols with modern JSON/JWT cloud authentication standards.

**Prompt:**  
Synthesize enterprise security requirements and protocol specifications to reconcile a corporate identity federation dilemma. The enterprise must bridge legacy on-premises Active Directory Federation Services (ADFS) supporting SAML 2.0 with a modern mobile/cloud application ecosystem supporting OpenID Connect (OIDC) and OAuth 2.0. Formulate an identity broker architecture reconciling XML signatures with JWT validation, session lifecycles, and authorization flows.

**Input Material / Context:**  
Identity Architecture Landscape:
- Enterprise Legacy: 35,000 corporate employees authenticated via on-premises ADFS. ADFS emits SAML 2.0 XML Assertions signed with RSA-SHA256 containing user attributes and group memberships (`Role` claims).
- Modern Cloud Fleet: 12 cloud-native microservices and iOS/Android mobile clients. Mobile clients cannot reliably process heavy XML SAML POST bindings and lack browser cookie stores for session persistence.
- Security Mandate: End-to-end Single Sign-On (SSO) with Multi-Factor Authentication (MFA), central authorization token revocation, and zero credential exposure to mobile clients.

**Expected Output Format:**  
Markdown document with sections: '### Protocol Incompatibility Matrix', '### Identity Broker Architecture Pattern', and '### Security Lifecycle and Token Validation'.

**Reference Ground Truth / Canonical Answer:**  
### Protocol Incompatibility Matrix
- SAML 2.0: Heavy XML-based protocol using XML Digital Signatures (XMLDSig). Relies on browser-based HTTP POST / Artifact bindings and browser session cookies. Ill-suited for native mobile apps due to lack of standard cookie management, complex XML parsing overhead, and brittle mobile browser redirects.
- OIDC / OAuth 2.0: Lightweight JSON-based protocol utilizing JSON Web Tokens (JWT / JWS / JWE). Purpose-built for REST APIs, Single Page Applications, and native mobile devices using PKCE (Proof Key for Code Exchange) authorization flows.

### Identity Broker Architecture Pattern
Implement an Identity Broker / Protocol Gateway (e.g. Keycloak, Okta, or AWS Cognito) acting as an intermediary facade:
1. Upstream (Enterprise IDP): The Broker acts as a standard SAML 2.0 Service Provider (SP) federated with corporate ADFS.
2. Downstream (Clients & APIs): The Broker acts as an OpenID Connect Identity Provider (OP) and OAuth 2.0 Authorization Server for modern cloud microservices and mobile apps.
3. Authentication Flow: Native mobile apps initiate an Authorization Code Flow with PKCE. The broker redirects the user to ADFS via SAML 2.0. Upon successful SAML authentication, the broker translates SAML XML claims into signed, compact OIDC JWT ID and Access Tokens (`RS256`).

### Security Lifecycle and Token Validation
- Token Verification: Backend microservices validate JWT signatures locally using cached JWKS (JSON Web Key Set) public keys without querying ADFS, eliminating network latency.
- Session & Revocation: Mobile apps store refresh tokens in secure hardware enclaves (iOS Keychain / Android Keystore). Global session revocation at the broker invalidates refresh tokens, terminating microservice access within the short (5-15 min) JWT lifespan.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Protocol Incompatibility Matrix",
    "### Identity Broker Architecture Pattern",
    "### Security Lifecycle and Token Validation"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "basic auth",
    "store password in app"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details SAML XML vs OIDC JWT trade-offs, defines the Identity Broker translation layer, specifies Authorization Code Flow with PKCE, and details JWKS token verification.
- **Completeness:** Covers protocol comparison, gateway mediation pattern, mobile token security, and session revocation.
- **Coherence:** Structured enterprise security architecture narrative.
- **Relevance:** Direct focus on identity federation without tangential IAM marketing.

**Constraints and Prohibited Assumptions:**  
Assume standard OAuth 2.0 PKCE and SAML 2.0 Web Browser SSO profiles.

---

### AETHER-TASK-049: Heterogeneous AI Cluster Orchestration: Slurm vs Kubernetes under Fractional GPU Sharing

- **Task ID (UUID):** `38e53fd5-752e-5af0-8d3c-d6bdb6dadf38`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Complex multi-domain architectural synthesis bridging traditional HPC batch scheduling with cloud-native distributed systems.

**Prompt:**  
Perform a comprehensive architectural trade-off synthesis evaluating Slurm Workload Manager versus Kubernetes with NVIDIA GPU Operator and dynamic time-slicing/MIG for enterprise AI cluster orchestration. Reconcile long-running distributed model pre-training jobs (MPI/NCCL) with dynamic interactive microservice inference workloads across a shared fleet of 512 NVIDIA H100 GPUs.

**Input Material / Context:**  
Cluster Workload Demands:
- Workload 1: Large Foundation Model Pre-training. Demands gang-scheduling, topology-aware placement on InfiniBand leaf switches, bare-metal low-jitter execution, runs for 3 weeks continuously, failure of 1 node requires checkpoint restart.
- Workload 2: Enterprise RAG and Microservice Inference. Demands fractional GPU allocation (MIG or time-slicing), horizontal autoscaling (HPA) within seconds based on HTTP request concurrency, REST health probing, and zero downtime rolling rollouts.
- Current Dilemma: AI researchers demand Slurm for high-performance MPI gang-scheduling; platform engineering demands Kubernetes for GitOps, container portability, and ingress routing.

**Expected Output Format:**  
Markdown document with sections: '### Architectural Paradigm Comparison', '### Fractional GPU Scheduling and Network Fabric Analysis', and '### Converged Dual-Plane Infrastructure Strategy'.

**Reference Ground Truth / Canonical Answer:**  
### Architectural Paradigm Comparison
| Feature | Slurm Workload Manager | Kubernetes (K8s) + Cloud Native |
|---|---|---|
| Scheduling Paradigm | HPC Batch Queuing; native gang-scheduling, topology-aware rack placement | Desired-state reconciliation loop; individual pod scheduling (default scheduler lacks native gang-scheduling) |
| MPI / NCCL Distributed Training | First-class native support via `srun` and PMIx; near-zero kernel jitter | Requires specialized operators (Kubeflow MPI Operator, Volcano, or Kueue) with higher orchestration complexity |
| Service Lifecycle & Ingress | Incapable of serving long-running microservices, L7 ingress, or dynamic HTTP routing | Industry standard for microservices, Envoy ingress, service mesh, and Canary rollouts |
| Autoscaling Velocity | Static resource partitions; poor scaling velocity for bursty web traffic | Native Horizontal Pod Autoscaler (HPA) and KEDA scaling from 0 to N in seconds |

### Fractional GPU Scheduling and Network Fabric Analysis
1. Network Fabric: Foundation training requires 3.2 Tbps InfiniBand rail-optimized fabrics utilizing NCCL. Slurm natively coordinates with InfiniBand Subnet Managers. In Kubernetes, achieving equivalent performance requires secondary network CNI plugins (SR-IOV / Multus) and host device pass-through, adding severe configuration fragility.
2. Fractional Sharing: For inference, H100 Multi-Instance GPU (MIG) partitions an H100 SXM5 into up to 7 hardware-isolated instances with dedicated compute cores and memory bandwidth. While Kubernetes natively exposes MIG instances as standard schedulable resources via the NVIDIA GPU Operator, Slurm requires complex GRES (Generic Resource Scheduling) scripts with poor runtime isolation.

### Converged Dual-Plane Infrastructure Strategy
Rather than compromising either workload, deploy a Converged Cloud-Native AI Architecture:
1. Base Substrate: Standardize the physical cluster on Kubernetes bare-metal with NVIDIA Network Operator (RoCEv2 / InfiniBand).
2. HPC Orchestration Overlay: Deploy `Kueue` (Kubernetes native job queue) paired with Volcano or a virtualized containerized Slurm cluster for batch training. This provides researchers with standard Slurm / `sbatch` CLI tooling while running on unified K8s nodes.
3. Dynamic Partitioning: Dedicate 400 GPUs to dedicated full-node InfiniBand training pools; allocate 112 GPUs to MIG-enabled inference pools dynamically managed by KNative and KEDA.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Architectural Paradigm Comparison",
    "### Fractional GPU Scheduling and Network Fabric Analysis",
    "### Converged Dual-Plane Infrastructure Strategy"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "choose only Slurm",
    "Kubernetes replaces all HPC"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately contrasts Slurm batch scheduling/MPI vs Kubernetes microservice lifecycle, details InfiniBand/SR-IOV/Multus network challenges, explains MIG hardware isolation, and proposes a converged platform (Kueue/Volcano/unified fabric).
- **Completeness:** Covers comparison matrix, networking/MIG trade-offs, and practical enterprise hybrid orchestration architecture.
- **Coherence:** High-level systems architecture reasoning adhering to modern high-performance computing standards.
- **Relevance:** Strict focus on H100 AI cluster orchestration.

**Constraints and Prohibited Assumptions:**  
Assume NVIDIA H100 SXM5 GPUs with NVLink and InfiniBand networking.

---

### AETHER-TASK-050: Post-Quantum Cryptography Migration Strategy for Enterprise PKI Infrastructure

- **Task ID (UUID):** `4d93a692-915f-585b-91fc-1c0a40775638`
- **Domain / Category:** Synthesis & Summarization
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `Yes (Qualitative/Subjective)`

**Complexity Rationale:**  
High complexity (Level 3): Deep cryptographic and network systems synthesis reconciling post-quantum mathematics with transport-layer TCP/TLS networking constraints.

**Prompt:**  
Synthesize a strategic transition plan for migrating an enterprise Public Key Infrastructure (PKI) and TLS termination tier from classical public-key cryptography (RSA-2048, ECDSA P-256) to NIST-standardized Post-Quantum Cryptography (PQC) algorithms (ML-KEM / Kyber for key encapsulation, ML-DSA / Dilithium for digital signatures). Reconcile certificate size expansion, network MTU packet fragmentation, TLS handshake latency spikes, and hybrid transition modes.

**Input Material / Context:**  
Cryptographic Landscape & Standards:
- Classical Standards: RSA-2048 (public key: 256 bytes, signature: 256 bytes); ECDSA P-256 (public key: 64 bytes, signature: 64 bytes).
- NIST PQC Standards:
  * ML-KEM-768 (Kyber-768): Public key = 1,184 bytes; Ciphertext = 1,088 bytes.
  * ML-DSA-65 (Dilithium-3): Public key = 1,952 bytes; Signature = 3,293 bytes.
- Infrastructure Constraints: 10,000,000 active mTLS sessions daily. Standard Internet TCP Initial Window (initcwnd) = 10 packets (~14.6 KB). Internal microservices run over standard 1,500-byte MTU networks.

**Expected Output Format:**  
Markdown document with sections: '### Cryptographic Primitive Footprint Comparison', '### Network Transport and Handshake Degradation Analysis', and '### Phased Hybrid Migration Roadmap'.

**Reference Ground Truth / Canonical Answer:**  
### Cryptographic Primitive Footprint Comparison
| Algorithm | Type | Public Key Size | Signature / Ciphertext Size | Total Exchange Footprint |
|---|---|---|---|---|
| RSA-2048 | Classical | 256 bytes | 256 bytes | 512 bytes |
| ECDSA P-256 | Classical | 64 bytes | 64 bytes | 128 bytes |
| ML-KEM-768 | PQC Key Encapsulation | 1,184 bytes | 1,088 bytes | 2,272 bytes (17.7x ECDSA) |
| ML-DSA-65 | PQC Digital Signature | 1,952 bytes | 3,293 bytes | 5,245 bytes (41x ECDSA) |

### Network Transport and Handshake Degradation Analysis
1. TLS Handshake Packet Amplification: A full PQC certificate chain containing intermediate and leaf ML-DSA-65 certificates exceeds 10 KB. When combined with ML-KEM-768 key exchange parameters, the ClientHello and Certificate messages exceed the standard TCP Initial Window (`initcwnd` = 14.6 KB). This triggers additional round-trip times (RTTs) before TLS session establishment, doubling handshake latency on cross-region connections.
2. MTU Fragmentation and Dropped Handshakes: Over standard 1,500-byte MTUs, fragmented IP packets are frequently dropped by misconfigured enterprise firewalls or middleboxes that discard IP fragments, causing catastrophic connection dropouts.

### Phased Hybrid Migration Roadmap
1. Phase 1 (Hybrid Key Exchange - Immediate): Deploy hybrid key encapsulation in TLS 1.3 (e.g. `X25519Kyber768Draft00`). This combines classical X25519 with ML-KEM-768. If the PQC algorithm is compromised, classical security holds; if quantum computers emerge, future retro-active decryption ('Harvest Now, Decrypt Later') is thwarted.
2. Phase 2 (Certificate Compression & Intermediate Optimization): Implement RFC 8879 TLS Certificate Compression (using Brotli or Zstandard) across internal and external reverse proxies, compressing Dilithium certificates by ~30-40% to fit within TCP `initcwnd`.
3. Phase 3 (Pure PQC Authentication): Transition internal mTLS service meshes to pure ML-DSA-65 certificates, utilizing jumbo frames (MTU 9,000) inside data centers to eliminate IP fragmentation.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Cryptographic Primitive Footprint Comparison",
    "### Network Transport and Handshake Degradation Analysis",
    "### Phased Hybrid Migration Roadmap"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "quantum computers break everything tomorrow",
    "unsolvable"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately compares byte footprints across classical vs PQC (ML-KEM/Kyber, ML-DSA/Dilithium), details TCP initcwnd and IP fragmentation risks, and articulates a viable hybrid migration roadmap (X25519+ML-KEM, RFC 8879).
- **Completeness:** Covers mathematical primitive sizes, network transport hazards, certificate compression, and phased adoption phases.
- **Coherence:** Structured cryptographic engineering analysis adhering to NIST and IETF guidelines.
- **Relevance:** Strict focus on PKI and TLS transport migration.

**Constraints and Prohibited Assumptions:**  
Assume NIST standardized PQC parameters (FIPS 203 ML-KEM and FIPS 204 ML-DSA).

---

### AETHER-TASK-051: Multi-Stage Dockerfile Layer and Dependency Metadata Extraction

- **Task ID (UUID):** `647633cd-b116-5e65-b3ab-df2936ef4d0a`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Structured parsing of domain-specific configuration files into an object schema.

**Prompt:**  
Parse the provided multi-stage Dockerfile and extract structured metadata for every build stage into a valid JSON object. For each stage, extract stage name, base image name, base image tag, list of installed system packages, exposed ports, and the final runtime command (CMD/ENTRYPOINT).

**Input Material / Context:**  
# syntax=docker/dockerfile:1
FROM golang:1.22-alpine AS builder
WORKDIR /app
RUN apk add --no-cache git make
COPY . .
RUN go build -o /server cmd/main.go

FROM alpine:3.19 AS runner
RUN apk add --no-cache ca-certificates tzdata
COPY --from=builder /server /usr/local/bin/server
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server", "--port=8080"]

**Expected Output Format:**  
Valid JSON object with key 'stages' containing an array of stage objects with keys: 'stage_name', 'base_image', 'base_tag', 'packages_installed', 'exposed_ports', 'entrypoint'.

**Reference Ground Truth / Canonical Answer:**  
{
  "stages": [
    {
      "stage_name": "builder",
      "base_image": "golang",
      "base_tag": "1.22-alpine",
      "packages_installed": ["git", "make"],
      "exposed_ports": [],
      "entrypoint": null
    },
    {
      "stage_name": "runner",
      "base_image": "alpine",
      "base_tag": "3.19",
      "packages_installed": ["ca-certificates", "tzdata"],
      "exposed_ports": [8080],
      "entrypoint": ["/usr/local/bin/server", "--port=8080"]
    }
  ]
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 300,
  "min_words": 30,
  "required_keywords": [
    "builder",
    "runner",
    "golang",
    "alpine",
    "8080"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts both stages ('builder' and 'runner'), correctly splits image and tags ('golang':'1.22-alpine', 'alpine':'3.19'), identifies installed apk packages, port 8080, and entrypoint array.
- **Completeness:** Captures all instructions from both build stages.
- **Coherence:** Structured, schema-compliant JSON.
- **Relevance:** Direct JSON output without conversational filler.

**Constraints and Prohibited Assumptions:**  
Assume standard Dockerfile syntax conventions.

---

### AETHER-TASK-052: Semantic Version Range and Package Dependency Manifest Extraction

- **Task ID (UUID):** `e32434cc-e161-5498-86e0-94a1c22b5084`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Structured tokenization of standardized package dependency specifiers.

**Prompt:**  
Parse the provided Python `requirements.txt` snippet containing complex PEP 440 version specifiers and environment markers. Extract each package dependency into a normalized JSON array of dependency objects. Extract package name, operator (e.g. '>=', '==', '~='), target version, and optional environment platform marker.

**Input Material / Context:**  
fastapi>=0.109.0
uvicorn[standard]==0.27.0
pydantic~=2.6.0
psycopg[binary]>=3.1.18; sys_platform == 'linux'
pywin32>=306; sys_platform == 'win32'

**Expected Output Format:**  
Valid JSON array of objects with keys: 'package_name', 'extras', 'operator', 'version', 'environment_marker'.

**Reference Ground Truth / Canonical Answer:**  
[
  {
    "package_name": "fastapi",
    "extras": null,
    "operator": ">=",
    "version": "0.109.0",
    "environment_marker": null
  },
  {
    "package_name": "uvicorn",
    "extras": ["standard"],
    "operator": "==",
    "version": "0.27.0",
    "environment_marker": null
  },
  {
    "package_name": "pydantic",
    "extras": null,
    "operator": "~=",
    "version": "2.6.0",
    "environment_marker": null
  },
  {
    "package_name": "psycopg",
    "extras": ["binary"],
    "operator": ">=",
    "version": "3.1.18",
    "environment_marker": "sys_platform == 'linux'"
  },
  {
    "package_name": "pywin32",
    "extras": null,
    "operator": ">=",
    "version": "306",
    "environment_marker": "sys_platform == 'win32'"
  }
]

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 300,
  "min_words": 30,
  "required_keywords": [
    "fastapi",
    "uvicorn",
    "pydantic",
    "psycopg",
    "pywin32"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately parses extras ('standard', 'binary'), operators (>=, ==, ~=), version numbers, and environment markers.
- **Completeness:** Covers all 5 dependency specifications completely.
- **Coherence:** Valid JSON array formatting.
- **Relevance:** Strictly outputs JSON array.

**Constraints and Prohibited Assumptions:**  
Adhere strictly to PEP 440 and PEP 508 parsing semantics.

---

### AETHER-TASK-053: Kubernetes Multi-Resource Security and Resource Quota Extraction

- **Task ID (UUID):** `65dee566-b3db-54d5-b7f8-bdd53c820e37`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Multi-container YAML extraction requiring arithmetic unit normalization (millicores, MiB) across replica multipliers and security evaluation.

**Prompt:**  
Parse the provided multi-document Kubernetes YAML manifest. Extract structured security context parameters and compute total resource requests (CPU in millicores and memory in MiB) across all containers into a normalized JSON report. Detect and record boolean compliance flags for: `runAsNonRoot`, `readOnlyRootFilesystem`, and `allowPrivilegeEscalation: false`.

**Input Material / Context:**  
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-processor
  namespace: payments
spec:
  replicas: 3
  template:
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
      - name: processor
        image: registry.internal/processor:v1.2
        resources:
          requests:
            cpu: "500m"
            memory: "1Gi"
        securityContext:
          readOnlyRootFilesystem: true
          allowPrivilegeEscalation: false
      - name: log-sidecar
        image: registry.internal/fluentbit:v3.0
        resources:
          requests:
            cpu: "100m"
            memory: "128Mi"
        securityContext:
          readOnlyRootFilesystem: false
          allowPrivilegeEscalation: false

**Expected Output Format:**  
Valid JSON object with keys: 'workload', 'replicas', 'aggregate_pod_requests' (cpu_millicores, memory_mib), 'total_cluster_requests' (cpu_millicores, memory_mib), and 'security_posture'.

**Reference Ground Truth / Canonical Answer:**  
{
  "workload": "payment-processor",
  "replicas": 3,
  "aggregate_pod_requests": {
    "cpu_millicores": 600,
    "memory_mib": 1152
  },
  "total_cluster_requests": {
    "cpu_millicores": 1800,
    "memory_mib": 3456
  },
  "security_posture": {
    "run_as_non_root": true,
    "all_containers_read_only_root_fs": false,
    "all_containers_no_privilege_escalation": true
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 300,
  "min_words": 30,
  "required_keywords": [
    "payment-processor",
    "600",
    "1152",
    "1800",
    "3456"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately converts 500m + 100m = 600m per pod; 1Gi (1024 MiB) + 128 MiB = 1152 MiB per pod; multiplies by 3 replicas (1800m CPU, 3456 MiB RAM); and correctly identifies that sidecar violates readOnlyRootFilesystem.
- **Completeness:** Covers both containers, aggregation per pod, total across replicas, and security posture flags.
- **Coherence:** Valid JSON output structure.
- **Relevance:** Strictly outputs JSON without markdown conversational wrapping.

**Constraints and Prohibited Assumptions:**  
Convert 1Gi = 1024 MiB.

---

### AETHER-TASK-054: Clinical Diagnostic Laboratory Panel Entity and Reference Range Extraction

- **Task ID (UUID):** `538a7ef6-3179-531d-88b0-9bf9af51d796`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Domain-specific medical entity extraction with non-trivial range boundary parsing and interpretation mapping.

**Prompt:**  
Parse the provided clinical laboratory blood chemistry report excerpt. Extract every diagnostic biomarker test name, observed numerical value, measurement units, standard reference interval, and flag status (NORMAL, HIGH, LOW) into a normalized JSON array conforming to HL7 FHIR Observation resource conventions.

**Input Material / Context:**  
Patient Diagnostic Lab Panel:
- Serum Sodium: 141 mEq/L (Normal Reference: 135 - 145 mEq/L)
- Serum Potassium: 5.6 mEq/L [HIGH] (Normal Reference: 3.5 - 5.0 mEq/L)
- Fasting Plasma Glucose: 118 mg/dL [ELEVATED] (Normal Reference: 70 - 99 mg/dL)
- Total Cholesterol: 182 mg/dL (Desirable Reference: < 200 mg/dL)
- Serum Creatinine: 0.8 mg/dL (Normal Reference: 0.6 - 1.2 mg/dL)

**Expected Output Format:**  
Valid JSON array of observation objects with keys: 'test_code', 'test_name', 'value', 'units', 'reference_range_low', 'reference_range_high', 'interpretation'.

**Reference Ground Truth / Canonical Answer:**  
[
  {
    "test_name": "Serum Sodium",
    "value": 141.0,
    "units": "mEq/L",
    "reference_range_low": 135.0,
    "reference_range_high": 145.0,
    "interpretation": "NORMAL"
  },
  {
    "test_name": "Serum Potassium",
    "value": 5.6,
    "units": "mEq/L",
    "reference_range_low": 3.5,
    "reference_range_high": 5.0,
    "interpretation": "HIGH"
  },
  {
    "test_name": "Fasting Plasma Glucose",
    "value": 118.0,
    "units": "mg/dL",
    "reference_range_low": 70.0,
    "reference_range_high": 99.0,
    "interpretation": "HIGH"
  },
  {
    "test_name": "Total Cholesterol",
    "value": 182.0,
    "units": "mg/dL",
    "reference_range_low": null,
    "reference_range_high": 200.0,
    "interpretation": "NORMAL"
  },
  {
    "test_name": "Serum Creatinine",
    "value": 0.8,
    "units": "mg/dL",
    "reference_range_low": 0.6,
    "reference_range_high": 1.2,
    "interpretation": "NORMAL"
  }
]

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 350,
  "min_words": 40,
  "required_keywords": [
    "Serum Sodium",
    "Serum Potassium",
    "Fasting Plasma Glucose",
    "HIGH",
    "NORMAL"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts all 5 lab tests, preserves floating point quantities, correctly maps ELEVATED to HIGH, and identifies open-ended reference bound (<200 mg/dL -> low=null, high=200).
- **Completeness:** Captures all 5 biomarkers with reference ranges.
- **Coherence:** Valid JSON array schema.
- **Relevance:** Strictly outputs JSON array.

**Constraints and Prohibited Assumptions:**  
Normalize interpretation flags to standard FHIR vocabulary: 'NORMAL', 'HIGH', 'LOW'.

---

### AETHER-TASK-055: High-Frequency L2 Order Book Snapshot Parsing and Market Depth Extraction

- **Task ID (UUID):** `4b7a76a6-932e-5939-be36-449976e5d469`
- **Domain / Category:** Structured Extraction
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Financial quantitative extraction requiring algorithmic calculation of volume-weighted metrics and basis point microsecond market statistics.

**Prompt:**  
Parse the provided raw text snapshot of a financial exchange Level-2 (L2) market data order book feed for an equity instrument. Extract the top-5 bid and ask limit levels, calculate cumulative volume depth, derive the volume-weighted average price (VWAP) for bids and asks, compute the bid-ask spread in basis points (bps), and detect any crossed or locked book condition.

**Input Material / Context:**  
Symbol: AAPL
Timestamp: 2026-11-04T14:30:00.000125Z
Raw Order Book Stream:
BID 180.20 500
BID 180.19 1200
BID 180.18 2000
BID 180.15 1500
BID 180.10 3000
ASK 180.22 800
ASK 180.24 1400
ASK 180.25 2200
ASK 180.28 1000
ASK 180.30 2500

**Expected Output Format:**  
Valid JSON object with keys: 'symbol', 'timestamp', 'best_bid', 'best_ask', 'spread_usd', 'spread_bps', 'bid_depth', 'ask_depth', 'book_status' ('NORMAL', 'LOCKED', 'CROSSED').

**Reference Ground Truth / Canonical Answer:**  
{
  "symbol": "AAPL",
  "timestamp": "2026-11-04T14:30:00.000125Z",
  "best_bid": 180.20,
  "best_ask": 180.22,
  "spread_usd": 0.02,
  "spread_bps": 1.11,
  "book_status": "NORMAL",
  "bid_depth": {
    "total_shares": 8200,
    "vwap": 180.148
  },
  "ask_depth": {
    "total_shares": 7900,
    "vwap": 180.265
  }
}

**Deterministic Programmatic Constraints:**
```json
{
  "valid_json": true,
  "max_words": 300,
  "min_words": 30,
  "required_keywords": [
    "AAPL",
    "best_bid",
    "best_ask",
    "spread_usd",
    "spread_bps"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately extracts best bid (180.20) and ask (180.22), computes spread ($0.02) and spread bps (~1.11 bps: 0.02/180.21 * 10000), total shares (bids: 8200, asks: 7900), exact VWAPs (bid: 180.148, ask: 180.265), and validates NORMAL book status.
- **Completeness:** Covers all limit levels across both sides of the book.
- **Coherence:** Structured market depth metrics in valid JSON.
- **Relevance:** Strictly outputs JSON without narrative commentary.

**Constraints and Prohibited Assumptions:**  
Spread bps = (spread / mid_price) * 10,000 where mid_price = (best_bid + best_ask) / 2.

---

### AETHER-TASK-056: Web Security Critique: Permissive CORS and Insecure JWT Header Validation

- **Task ID (UUID):** `34e68af0-d1a6-5da7-a728-9d01099240d6`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Identification of standard, well-documented web application security vulnerabilities.

**Prompt:**  
Critique the provided web middleware implementation handling Cross-Origin Resource Sharing (CORS) and JSON Web Token (JWT) verification. Identify two critical security vulnerabilities, explain the concrete attack vectors (CORS credential theft and JWT 'alg: none' / key confusion), and provide hardened production code.

**Input Material / Context:**  
```python
# Middleware configuration
def handle_cors(request, response):
    # Echo origin to support cross-origin requests
    origin = request.headers.get('Origin', '*')
    response.headers['Access-Control-Allow-Origin'] = origin
    response.headers['Access-Control-Allow-Credentials'] = 'true'

def verify_jwt_token(token_string):
    # Decode header without verification to determine algorithm
    header = jwt.get_unverified_header(token_string)
    alg = header.get('alg', 'none')
    if alg.lower() == 'none':
        return jwt.decode(token_string, options={'verify_signature': False})
    return jwt.decode(token_string, PUBLIC_KEY, algorithms=[alg])
```

**Expected Output Format:**  
Markdown document with sections: '### Security Vulnerability Analysis', '### Exploitation Scenario Walkthrough', and '### Hardened Implementation'.

**Reference Ground Truth / Canonical Answer:**  
### Security Vulnerability Analysis
1. Permissive CORS Origin Reflection with Credentials: The middleware dynamically echoes back the incoming `Origin` header (`response.headers['Access-Control-Allow-Origin'] = origin`) while simultaneously setting `Access-Control-Allow-Credentials = 'true'`. This completely invalidates the Same-Origin Policy (SOP). Any malicious website visited by an authenticated user can read private API responses containing sensitive user data.
2. JWT 'alg: none' / Arbitrary Algorithm Acceptance: The token verifier explicitly permits `alg: 'none'` with `verify_signature: False`. An attacker can forge an arbitrary token payload (e.g., `{'role': 'admin'}`) with `alg: none` and bypass authentication completely without possessing any cryptographic key.

### Exploitation Scenario Walkthrough
- CORS Attack: Malicious site `evil.com` embeds `fetch('https://target.com/api/account', {credentials: 'include'})`. The server echoes `evil.com` and credentials=true; `evil.com`'s script reads user profile, emails, and balances.
- JWT Attack: Attacker crafts base64 header `{"alg": "none", "typ": "JWT"}` and claims `{"sub": "admin", "role": "superadmin"}`. The verifier skips signature checking and grants root privileges.

### Hardened Implementation
```python
ALLOWED_ORIGINS = {'https://app.example.com', 'https://admin.example.com'}

def handle_cors(request, response):
    origin = request.headers.get('Origin')
    if origin in ALLOWED_ORIGINS:
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'

def verify_jwt_token(token_string):
    # Strictly enforce expected asymmetric algorithm and public key
    return jwt.decode(
        token_string,
        PUBLIC_KEY,
        algorithms=['RS256'],
        options={'verify_signature': True, 'require': ['exp', 'sub']}
    )
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Security Vulnerability Analysis",
    "### Exploitation Scenario Walkthrough",
    "### Hardened Implementation"
  ],
  "max_words": 650,
  "min_words": 150,
  "forbidden_terms": [
    "secure enough",
    "harmless"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies CORS origin-reflection + credentials vulnerability and JWT alg:none signature bypass, details realistic exploit scenarios, and writes hardened code enforcing explicit origin allowlists and algorithms=['RS256'].
- **Completeness:** Covers both vulnerabilities, exploitation mechanics, and remediated code.
- **Coherence:** Structured application security audit format.
- **Relevance:** Direct focus on web security protocols.

**Constraints and Prohibited Assumptions:**  
Assume production environment with authenticated session cookies and JWT bearer tokens.

---

### AETHER-TASK-057: Database Query Plan Critique: Missing Composite Index Full Table Scan

- **Task ID (UUID):** `415fe1a5-dbc0-530b-b64e-b0700d749af2`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 1 (Low)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Low complexity (Level 1): Execution plan performance triage and composite index recommendation.

**Prompt:**  
Critique the provided PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` execution plan for a slow query. Identify the physical scan bottleneck, analyze why an existing single-column index on `created_at` was ignored or ineffective, and propose the optimal composite B-Tree index to convert the plan to an index-only or index scan.

**Input Material / Context:**  
Query:
SELECT id, user_id, amount, status FROM transactions
WHERE organization_id = '8a7f2e1a-33b4-49c7-8199-112233445566'
  AND status = 'PENDING'
ORDER BY created_at DESC
LIMIT 20;

Execution Plan Output:
Limit (cost=45210.12..45210.17 rows=20 width=64) (actual time=842.112..842.118 rows=20 loops=1)
  Buffers: shared hit=12140 read=32800
  -> Sort (cost=45210.12..45218.45 rows=3330 width=64) (actual time=842.110..842.114 rows=20 loops=1)
        Sort Key: created_at DESC
        Sort Method: top-N heapsort Memory: 28kB
        -> Seq Scan on transactions (cost=0.00..45080.00 rows=3330 width=64) (actual time=12.450..839.210 rows=3410 loops=1)
              Filter: ((status = 'PENDING'::text) AND (organization_id = '8a7f2e1a-33b4-49c7-8199-112233445566'::uuid))
              Rows Removed by Filter: 996590
              Buffers: shared hit=12140 read=32800

**Expected Output Format:**  
Markdown document with sections: '### Query Plan Diagnosis', '### Index Inefficacy Rationale', and '### Remediation DDL and Projected Plan'.

**Reference Ground Truth / Canonical Answer:**  
### Query Plan Diagnosis
The execution plan reveals a catastrophic performance bottleneck: a full Sequential Scan (`Seq Scan on transactions`) scanning 1,000,000 rows (reading 44,940 buffer pages from disk/cache) and filtering out 996,590 rows to find only 3,410 matching records, taking 839 ms. This is followed by an expensive Top-N in-memory sort on `created_at DESC`.

### Index Inefficacy Rationale
An index on `created_at` alone is useless because the query filters strictly on `organization_id` and `status`. If the planner scanned the `created_at` index backwards, it would have to fetch table rows for every historical transaction across all organizations to check if they match the filter, which is slower than a sequential scan.

### Remediation DDL and Projected Plan
Create a composite B-Tree index following the Equality-Equality-Range/Sort pattern:
```sql
CREATE INDEX idx_transactions_org_status_created 
ON transactions (organization_id, status, created_at DESC);
```
Impact of Remediation:
1. Fast B-Tree Traversal: Directly seeks to `(org_id, 'PENDING')` in O(log N) page reads.
2. Avoids Sorting: Because index keys are ordered by `created_at DESC`, the planner walks the first 20 matching index tuples and halts (`Limit`).
3. Projected Runtime: Drops from ~842 ms to < 1.0 ms with ~4 buffer page reads.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Query Plan Diagnosis",
    "### Index Inefficacy Rationale",
    "### Remediation DDL and Projected Plan"
  ],
  "max_words": 650,
  "min_words": 150,
  "forbidden_terms": [
    "add more RAM",
    "hardware upgrade"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies Seq Scan filtering 996k rows as root cause, explains why single-column index failed, specifies correct composite index `(organization_id, status, created_at DESC)`, and explains index-ordered limit elimination of sort.
- **Completeness:** Covers plan diagnosis, index reasoning, exact DDL, and projected performance improvement.
- **Coherence:** Structured database tuning analysis.
- **Relevance:** Direct focus on relational indexing internals.

**Constraints and Prohibited Assumptions:**  
Assume standard PostgreSQL B-Tree indexing behavior.

---

### AETHER-TASK-058: Containerized JVM Memory Architecture Critique: OOMKilled Container Failure

- **Task ID (UUID):** `8d7a4fa6-1d8c-50a7-b546-ce7ed7a76faa`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 2 (Moderate)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
Moderate complexity (Level 2): Systems performance triage evaluating operating system kernel cgroups, JVM memory architecture, and container execution lifecycles.

**Prompt:**  
Perform a forensic diagnostic critique of a Java microservice repeatedly terminated by the Linux Out-Of-Memory Killer (`Exit Code 137 / OOMKilled`) in a Kubernetes cluster. Critique the interaction between JVM Heap (`-Xmx`), Non-Heap memory (Metaspace, Thread stacks, Direct ByteBuffers, JVM C++ internals), and the Linux Cgroup memory limits.

**Input Material / Context:**  
Cluster and Pod Configuration:
- Kubernetes Pod spec: `resources.limits.memory: '4Gi'`
- JVM startup flags: `-Xms3500m -Xmx3500m -XX:+UseG1GC`
- Runtime metrics before termination:
  * Heap utilization: 2.1 GB used (out of 3.5 GB allocated max heap)
  * Active worker threads: 450 threads (`-Xss1m` default thread stack size)
  * Metaspace: 180 MB
  * Netty off-heap DirectByteBuffers: 500 MB
  * Linux cgroup memory usage: 4,294,967,296 bytes (4.00 GiB)
  * Kubernetes event: `OOMKilled: The container was terminated by Linux kernel OOM killer`.

**Expected Output Format:**  
Markdown document with sections: '### Forensic Memory Accounting', '### Root Cause Analysis', and '### Remediated JVM Container Configuration'.

**Reference Ground Truth / Canonical Answer:**  
### Forensic Memory Accounting
Total JVM process RSS memory is the sum of Heap and all Non-Heap regions:
$$\text{Total Memory} = \text{Heap} + \text{Thread Stacks} + \text{Metaspace} + \text{Direct Off-Heap} + \text{JVM Internals (CodeCache, GC)}$$
1. Committed Heap: `-Xms3500m` pre-commits 3,500 MiB immediately upon boot.
2. Thread Stacks: 450 threads * 1 MiB (`-Xss`) = 450 MiB.
3. Metaspace: 180 MiB.
4. Netty Direct ByteBuffers: 500 MiB.
5. Total Required Memory = 3,500 + 450 + 180 + 500 = 4,630 MiB (~4.52 GiB).

### Root Cause Analysis
The Kubernetes container memory ceiling is strictly enforced by the Linux kernel Cgroup controller at 4.0 GiB (4,096 MiB). Developers mistakenly assumed that setting `-Xmx3500m` on a 4 GiB container left 596 MiB of headroom. However, off-heap buffers (500 MiB) and 450 thread stacks (450 MiB) alone push total RSS to 4.52 GiB. As soon as the JVM touches committed memory exceeding 4,096 MiB, the Linux kernel invokes the OOM killer (`kill_process`) and sends SIGKILL (exit code 137). Notice that Heap was only 2.1 GB used—the process was killed for exceeding Cgroup limits off-heap, not for a Java `OutOfMemoryError`!

### Remediated JVM Container Configuration
1. Allocate 25-30% buffer for off-heap allocations: Set `-Xmx2500m` (leaving ~1.5 GiB for non-heap).
2. Enable Cgroup awareness: Use `-XX:+UseContainerSupport -XX:MaxRAMPercentage=65.0`.
3. Bound Thread Stack and Direct Memory:
   `-Xss512k -XX:MaxDirectMemorySize=512m`
4. Total Memory Budget: 2,500 MiB (Heap) + 225 MiB (450*512k Stacks) + 200 MiB (Metaspace) + 512 MiB (Direct) = ~3,437 MiB, operating comfortably within the 4,096 MiB Cgroup limit.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Forensic Memory Accounting",
    "### Root Cause Analysis",
    "### Remediated JVM Container Configuration"
  ],
  "max_words": 700,
  "min_words": 150,
  "forbidden_terms": [
    "increase container to 32GB",
    "pure coincidence"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately calculates total memory demand (3500 + 450 + 180 + 500 = 4630 MiB), explains Cgroup SIGKILL 137 vs Java heap OutOfMemoryError distinction, and provides valid JVM container configuration with MaxRAMPercentage or bounded heap.
- **Completeness:** Covers exact memory arithmetic, forensic root cause, and concrete configuration remedy.
- **Coherence:** Structured systems diagnostics.
- **Relevance:** Direct focus on JVM internals and Linux Cgroups.

**Constraints and Prohibited Assumptions:**  
Assume standard 64-bit Linux kernel Cgroups v1/v2 and OpenJDK 17.

---

### AETHER-TASK-059: Linux Kernel eBPF Network Filter Safety and Verifier Rejection Critique

- **Task ID (UUID):** `f174019d-d571-5df0-ae9e-ace34bea0f37`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Operating systems kernel internals requiring deep understanding of the Linux eBPF symbolic execution verifier, packet register boundaries, and memory safety invariants.

**Prompt:**  
Critique the provided Linux Extended Berkeley Packet Filter (eBPF) C kernel program intended for high-speed XDP network packet inspection. Analyze why the kernel eBPF verifier rejects this program with safety violations (`R2 invalid mem access 'inv'`, unbounded loop detection, and pointer arithmetic out of packet bounds), and rewrite the program into a fully verified, safe eBPF XDP filter.

**Input Material / Context:**  
```c
#include <linux/bpf.h>
#include <bpf/bpf_helpers.h>
#include <linux/if_ethernet.h>
#include <linux/ip.h>

SEC("xdp")
int filter_packets(struct xdp_md *ctx) {
    void *data = (void *)(long)ctx->data;
    void *data_end = (void *)(long)ctx->data_end;
    struct ethhdr *eth = data;
    
    // Read IP header directly without boundary check
    struct iphdr *ip = data + sizeof(struct ethhdr);
    
    if (ip->protocol == IPPROTO_TCP) {
        // Search for payload marker using unbounded loop
        char *payload = (char *)(ip + 1);
        for (int i = 0; i < ctx->data_meta; i++) {
            if (payload[i] == 'X') return XDP_DROP;
        }
    }
    return XDP_PASS;
}
```

**Expected Output Format:**  
Markdown document with sections: '### Kernel Verifier Failure Diagnosis', '### Memory Safety Invariant Violations', and '### Remediated Production eBPF C Code'.

**Reference Ground Truth / Canonical Answer:**  
### Kernel Verifier Failure Diagnosis
The eBPF static kernel verifier performs symbolic abstract interpretation and rejects this code with three fatal errors:
1. Unchecked Direct Memory Access: The program casts `data + sizeof(struct ethhdr)` to `struct iphdr` and reads `ip->protocol` without verifying that `(void *)(ip + 1) <= data_end`. In variable-length or truncated Ethernet frames (e.g. runt packets < 34 bytes), this read dereferences memory beyond the physical packet buffer, risking kernel panic.
2. Unbounded Dynamic Loop: The loop bound `ctx->data_meta` is a runtime register value (`inv`), not a compile-time constant. The verifier cannot prove loop termination or bound the instruction count, triggering immediate loop rejection.
3. Out-of-Bounds Payload Dereference: Inside the loop, `payload[i]` is accessed without verifying `payload + i + 1 <= data_end` on each step, violating the strict pointer bounds checking mandated by the kernel.

### Memory Safety Invariant Violations
In eBPF, every memory dereference from packet registers (`PTR_TO_PACKET`) must be preceded by an explicit guard condition comparing the upper pointer address against `PTR_TO_PACKET_END`. Failure to do so invalidates the safety invariant: the verifier terminates symbolic execution and refuses to load the bytecode into the kernel.

### Remediated Production eBPF C Code
```c
#include <linux/bpf.h>
#include <bpf/bpf_helpers.h>
#include <linux/if_ethernet.h>
#include <linux/ip.h>

#define MAX_SCAN_BYTES 64

SEC("xdp")
int filter_packets(struct xdp_md *ctx) {
    void *data = (void *)(long)ctx->data;
    void *data_end = (void *)(long)ctx->data_end;
    
    // 1. Strict Ethernet header boundary check
    struct ethhdr *eth = data;
    if ((void *)(eth + 1) > data_end)
        return XDP_PASS;
    
    // 2. Strict IPv4 header boundary check
    struct iphdr *ip = (void *)(eth + 1);
    if ((void *)(ip + 1) > data_end)
        return XDP_PASS;
    
    if (ip->protocol == IPPROTO_TCP) {
        char *payload = (char *)(ip + 1);
        // 3. Constant bounded loop with per-byte boundary enforcement
        #pragma unroll
        for (int i = 0; i < MAX_SCAN_BYTES; i++) {
            if ((void *)(payload + i + 1) > data_end)
                break;
            if (payload[i] == 'X')
                return XDP_DROP;
        }
    }
    return XDP_PASS;
}
char _license[] SEC("license") = "GPL";
```

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Kernel Verifier Failure Diagnosis",
    "### Memory Safety Invariant Violations",
    "### Remediated Production eBPF C Code"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "disable verifier",
    "ignore warnings"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately identifies lack of eth/ip data_end bounds checking, unbounded loop on runtime ctx->data_meta, and unchecked payload index, providing valid C code with `(void *)(hdr + 1) > data_end` guards and bounded loop.
- **Completeness:** Covers all three verifier rejection causes, explains abstract interpretation memory model, and writes complete valid eBPF C program.
- **Coherence:** Rigorous operating system kernel engineering prose.
- **Relevance:** Strict focus on eBPF/XDP kernel safety mechanisms.

**Constraints and Prohibited Assumptions:**  
Assume modern Linux kernel (5.10+) eBPF verifier rules.

---

### AETHER-TASK-060: Microarchitectural Side-Channel Critique: Branch Target Injection (Spectre v2) in Multi-Tenant Hypervisors

- **Task ID (UUID):** `aae835e3-cd39-5609-bccc-e10c6a018320`
- **Domain / Category:** Analysis & Critique
- **Complexity Tier:** Level 3 (High)
- **Protocol Split:** `HELD_OUT`
- **Human Verification Required:** `No (Closed/Deterministic)`

**Complexity Rationale:**  
High complexity (Level 3): Deep hardware security critique evaluating microarchitectural transient execution attacks, branch prediction pipelines, and hardware/microcode hypervisor defenses.

**Prompt:**  
Perform a deep security architecture critique of a multi-tenant hypervisor running on modern speculative out-of-order execution processors. Analyze how Branch Target Injection (Spectre Variant 2 / CVE-2017-5715) allows a malicious guest VM to poison the Branch Target Buffer (BTB) or Indirect Branch Predictor Array (IBPB/IBRS), speculate across hypervisor privilege boundaries, and exfiltrate tenant memory through cache side-channels (Flush+Reload). Formulate hardware and microcode mitigation strategies.

**Input Material / Context:**  
Hypervisor Architecture Landscape:
- Infrastructure: Multi-tenant cloud hypervisor sharing physical CPU cores across untrusted customer VMs.
- Mechanism: VM-Exit switches context from Guest Non-Root to Host Root mode.
- Telemetry & Threat: A malicious guest VM executes high-frequency indirect branch calls (`call *%rax`) at addresses colliding with hypervisor kernel indirect branch addresses. During subsequent VM-Exit transitions, the CPU speculative branch predictor mispredicts indirect calls to speculative gadget locations in the hypervisor space, transiently loading host secrets and encoding them into the L1D cache before architecturally rolling back.

**Expected Output Format:**  
Markdown document with sections: '### Microarchitectural Vulnerability Breakdown', '### Speculative Gadget and Cache Exfiltration Mechanics', and '### Hardware and Microcode Mitigation Architecture'.

**Reference Ground Truth / Canonical Answer:**  
### Microarchitectural Vulnerability Breakdown
Branch Target Injection (Spectre Variant 2) exploits indirect branch predictors (Branch Target Buffer - BTB):
1. Predictor Sharing Across Privilege Domains: To maximize IPC throughput, modern CPU cores do not tag BTB entries with address space identifiers (ASID / PCID) or privilege levels (Ring 3 vs Ring 0 vs VMX root). An indirect jump target learned in guest non-root mode remains cached in the predictor across VM-Exit transitions.
2. Branch Target Poisoning: The malicious guest executes indirect branches matching the lower virtual address bits of critical indirect call sites in the hypervisor. When the hypervisor subsequently executes an indirect branch upon VM-Exit, the CPU speculatively branches to a target address controlled by the guest before the actual target register is fetched from memory.

### Speculative Gadget and Cache Exfiltration Mechanics
1. Transient Gadget Execution: The CPU speculatively executes instructions at the poisoned address: `movzbq (%rsi, %rdi), %rax; shlq $12, %rax; movq (%rbx, %rax), %rax`. Even though the CPU eventually detects the misprediction and squashes architectural register states, the transient memory accesses have already pulled cache lines of array `rbx` into the CPU L1/L2 cache hierarchy based on the secret byte value in `rax`.
2. Cache Side-Channel (Flush+Reload): After the architectural rollback, the attacker measures the memory read latency across 256 cache lines of `rbx` using `rdtsc`. The single cache line that loads in < 50 cycles (cache hit) reveals the secret byte value with 100% fidelity.

### Hardware and Microcode Mitigation Architecture
1. Indirect Branch Restricted Speculation (IBRS / Enhanced IBRS): Restricts speculation of indirect branches so that branches executed at a lower privilege level or prior VMX guest modes cannot control speculation in higher privilege modes (Host Root).
2. Indirect Branch Predictor Barrier (IBPB): Command issued via MSR (`IA32_PRED_CMD`) during every VM-Exit and context switch between different tenant vCPUs, flushing indirect branch predictor state.
3. Retpoline (Return Trampoline): Software compiler mitigation replacing indirect calls (`call *%rax`) with a function call pushing a return address, followed by a pause loop and return instruction (`ret`), trapping speculative execution in an infinite pause loop until the target is resolved.

**Deterministic Programmatic Constraints:**
```json
{
  "required_sections": [
    "### Microarchitectural Vulnerability Breakdown",
    "### Speculative Gadget and Cache Exfiltration Mechanics",
    "### Hardware and Microcode Mitigation Architecture"
  ],
  "max_words": 750,
  "min_words": 200,
  "forbidden_terms": [
    "software bug only",
    "patch with antivirus"
  ]
}
```

**Rubric Evaluation Criteria (M-01):**
- **Correctness:** Accurately details BTB aliasing across privilege domains, explains speculative execution of disclosure gadgets, details Flush+Reload cache timing channel exfiltration, and specifies IBRS, IBPB MSR flushes, and Retpoline mitigations.
- **Completeness:** Covers hardware microarchitecture, transient execution, cache side-channel physics, and multi-layered mitigation.
- **Coherence:** Flawless hardware security research prose conforming to USENIX Security and IEEE S&P standards.
- **Relevance:** Strict focus on microarchitectural side-channels.

**Constraints and Prohibited Assumptions:**  
Assume x86_64 speculative out-of-order execution microarchitecture.

---
