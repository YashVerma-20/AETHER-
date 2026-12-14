"""Technical Reasoning benchmark tasks (N=15: 10 Calibration, 5 Held-Out)."""

from typing import List
from scripts.catalog_data.common import BenchmarkTask, create_task

def get_technical_reasoning_tasks() -> List[BenchmarkTask]:
    tasks: List[BenchmarkTask] = []

    # =========================================================================
    # CELL 1: Technical Reasoning - Low Complexity (Level 1)
    # Calibration: Tasks 1, 2, 3, 4 | Held-Out: Task 41
    # =========================================================================

    tasks.append(create_task(
        task_index=1,
        domain="Technical Reasoning",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Bitwise Two's Complement and Sign-Extension Evaluation",
        prompt="Analyze the provided 8-bit hexadecimal byte sequence representing signed integers in two's complement representation. For each byte, determine its signed decimal equivalent, determine the 16-bit sign-extended hexadecimal representation, and compute the bitwise XOR between the lowest and highest signed values in the set. Provide your reasoning in clear markdown sections as specified.",
        input_material="Byte sequence: [0x7F, 0x80, 0xFF, 0x00, 0xE7]",
        expected_output_format="Markdown document with sections: '### Decimal Conversion', '### Sign Extension (16-bit)', and '### Bitwise Evaluation'.",
        reference_answer=(
            "### Decimal Conversion\n"
            "- 0x7F: Binary 01111111 -> Positive decimal value: +127\n"
            "- 0x80: Binary 10000000 -> Sign bit 1, value: -128 (minimum 8-bit signed)\n"
            "- 0xFF: Binary 11111111 -> Sign bit 1, value: -1\n"
            "- 0x00: Binary 00000000 -> Zero: 0\n"
            "- 0xE7: Binary 11100111 -> Sign bit 1, two's complement: -(~0xE7 + 1) = -(0x18 + 1) = -25\n\n"
            "### Sign Extension (16-bit)\n"
            "Sign-extending replicates the most significant bit (MSB) into the upper 8 bits:\n"
            "- 0x7F (MSB 0) -> 0x007F\n"
            "- 0x80 (MSB 1) -> 0xFF80\n"
            "- 0xFF (MSB 1) -> 0xFFFF\n"
            "- 0x00 (MSB 0) -> 0x0000\n"
            "- 0xE7 (MSB 1) -> 0xFFE7\n\n"
            "### Bitwise Evaluation\n"
            "- Minimum signed value: -128 (0x80 = 1000 0000b)\n"
            "- Maximum signed value: +127 (0x7F = 0111 1111b)\n"
            "- Bitwise XOR (0x80 ^ 0x7F): 1000 0000b ^ 0111 1111b = 1111 1111b = 0xFF (255 unsigned, -1 signed)."
        ),
        deterministic_constraints={
            "required_sections": ["### Decimal Conversion", "### Sign Extension (16-bit)", "### Bitwise Evaluation"],
            "max_words": 600,
            "min_words": 100,
            "forbidden_terms": ["hand-waving", "approximate", "uncertain"],
        },
        rubric_criteria={
            "correctness": "Accurately compute all decimal conversions (+127, -128, -1, 0, -25), 16-bit sign extensions (0x007F, 0xFF80, 0xFFFF, 0x0000, 0xFFE7), and the exact XOR 0xFF.",
            "completeness": "Must cover every byte in the input array across all three analytical dimensions without omitting any value.",
            "coherence": "Logical separation by section, clear two's complement arithmetic steps showing binary breakdown.",
            "relevance": "Direct answers to the conversion, extension, and XOR operations without irrelevant commentary."
        },
        constraints_and_assumptions="Assume standard 8-bit byte representation and two's complement encoding for signed integers. Do not assume big-endian vs little-endian alters byte value.",
        complexity_rationale="Low complexity (Level 1): Direct algorithmic evaluation of 8-bit binary conversions and deterministic arithmetic with closed-form ground truth.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=2,
        domain="Technical Reasoning",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Python Iterator Lifecycle and Memory Bound Verification",
        prompt="Analyze the provided Python snippet that processes large streaming datasets. Identify the root cause of potential unbounded memory growth during execution, explain the lifecycle discrepancy between generator expressions and list comprehensions in this context, and provide a corrected refactored function that enforces strictly bounded O(1) auxiliary memory consumption.",
        input_material=(
            "```python\n"
            "def stream_transform(data_stream):\n"
            "    # data_stream is an iterator yielding chunks of records\n"
            "    results = [record.upper() for chunk in data_stream for record in chunk if 'ERROR' in record]\n"
            "    return (r for r in results)\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Memory Vulnerability Analysis', '### Generator vs Comprehension Lifecycle', and '### Refactored Implementation'.",
        reference_answer=(
            "### Memory Vulnerability Analysis\n"
            "The function initializes an eager list comprehension `results = [...]`, which immediately consumes the entire `data_stream` generator and loads all filtered records into memory before returning. Even though the return statement wraps `results` in a generator expression `(r for r in results)`, the list has already materialized in heap memory, defeating stream processing and risking an OOM (Out Of Memory) crash if `data_stream` is large.\n\n"
            "### Generator vs Comprehension Lifecycle\n"
            "A list comprehension evaluates eagerly, allocating an internal list buffer whose size scales linearly with the number of matched items (O(N) memory). In contrast, a pure generator expression evaluates lazily using coroutine frame suspension (`yield`), maintaining only the current element pointer and consuming O(1) auxiliary space.\n\n"
            "### Refactored Implementation\n"
            "```python\n"
            "def stream_transform(data_stream):\n"
            "    \"\"\"Yield transformed records lazily with O(1) auxiliary memory.\"\"\"\n"
            "    for chunk in data_stream:\n"
            "        for record in chunk:\n"
            "            if 'ERROR' in record:\n"
            "                yield record.upper()\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Memory Vulnerability Analysis", "### Generator vs Comprehension Lifecycle", "### Refactored Implementation"],
            "max_words": 650,
            "min_words": 120,
            "forbidden_terms": ["TODO", "pass"],
        },
        rubric_criteria={
            "correctness": "Accurately identifies eager list evaluation as the memory leak and provides a valid lazy generator implementation using yield or generator expression.",
            "completeness": "Covers heap allocation mechanism, lifecycle difference, and refactored code block with exact streaming behavior.",
            "coherence": "Structured progression from vulnerability diagnosis to theoretical explanation and code correction.",
            "relevance": "Strictly addresses iterator memory bounds without generic Python advice."
        },
        constraints_and_assumptions="Assume data_stream yields iterable chunks and may contain millions of entries. Solution must achieve O(1) auxiliary space.",
        complexity_rationale="Low complexity (Level 1): Standard programming paradigm reasoning concerning eager vs lazy evaluation in Python.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=3,
        domain="Technical Reasoning",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Relational B-Tree Leaf Depth and Range Query Cost Estimation",
        prompt="Calculate the theoretical maximum leaf depth and estimated I/O page reads for a clustered B+ tree index given specific table parameters. Follow the standard database storage model where internal nodes store keys and child pointers while leaf nodes store keys and table row pointers. Derive the exact tree height and compute the pages fetched for a specified range scan.",
        input_material=(
            "Parameters:\n"
            "- Page size: 8,192 bytes (8 KB)\n"
            "- Key size: 8 bytes (BIGINT)\n"
            "- Child page pointer size: 8 bytes\n"
            "- Leaf entry size (key + row data pointer): 16 bytes\n"
            "- Page header overhead: 64 bytes per page (both internal and leaf)\n"
            "- Total indexed rows: 10,000,000\n"
            "- Fill factor: 100% (ideal dense packing)\n"
            "- Query: Range scan matching 5,000 contiguous rows."
        ),
        expected_output_format="Markdown document with sections: '### Fanout and Capacity Derivations', '### Tree Height Calculation', and '### Range Query I/O Cost'.",
        reference_answer=(
            "### Fanout and Capacity Derivations\n"
            "1. Usable page bytes = 8,192 - 64 = 8,128 bytes.\n"
            "2. Internal node entry size = 8 bytes (key) + 8 bytes (pointer) = 16 bytes.\n"
            "   Internal Fanout (B) = floor(8,128 / 16) = 508 child pointers per internal page.\n"
            "3. Leaf node entry size = 16 bytes (key + row pointer).\n"
            "   Leaf Capacity (C_leaf) = floor(8,128 / 16) = 508 records per leaf page.\n\n"
            "### Tree Height Calculation\n"
            "1. Number of leaf pages needed = ceil(10,000,000 / 508) = 19,686 leaf pages.\n"
            "2. Level 1 (parents of leaves) = ceil(19,686 / 508) = 39 pages.\n"
            "3. Level 2 (root node) = ceil(39 / 508) = 1 root page.\n"
            "Tree Height (levels from root to leaf) = 3 levels (Root -> Level 1 -> Leaf).\n\n"
            "### Range Query I/O Cost\n"
            "1. Tree traversal to locate the first key = 3 page reads (Root + Internal + First Leaf).\n"
            "2. Contiguous leaf pages scanned for 5,000 records = ceil(5,000 / 508) = 10 leaf pages.\n"
            "   The first leaf page is already read during traversal, so additional leaf reads = 9 pages.\n"
            "3. Total I/O pages fetched = 3 (traversal) + 9 (subsequent leaf pages) = 12 pages (or 13 if first leaf is counted separately from index path)."
        ),
        deterministic_constraints={
            "required_sections": ["### Fanout and Capacity Derivations", "### Tree Height Calculation", "### Range Query I/O Cost"],
            "max_words": 650,
            "min_words": 120,
            "forbidden_terms": ["guess", "unpredictable"],
        },
        rubric_criteria={
            "correctness": "Accurate derivation of usable bytes (8,128), fanout (508), leaf pages (~19,686), height (3 levels), and range read total (12 or 13 pages).",
            "completeness": "Explicitly accounts for page headers, fanout math, level ceilings, and range scan pointer walking.",
            "coherence": "Structured step-by-step arithmetic derivation with clear intermediate formulas.",
            "relevance": "Strictly adheres to specified index parameter values."
        },
        constraints_and_assumptions="Assume uniform distribution of keys and contiguous storage of leaf pages via doubly-linked pointers. Discard cache effects.",
        complexity_rationale="Low complexity (Level 1): Well-defined mathematical model of B+ tree index structures with closed arithmetic equations.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=4,
        domain="Technical Reasoning",
        complexity_level=1,
        protocol_split="CALIBRATION",
        title="Round-Robin Task Scheduling Service-Time and Latency Drift",
        prompt="Evaluate a round-robin CPU scheduling queue with three processes possessing distinct arrival times and burst requirements. Calculate the completion time, turnaround time, and waiting time for each process under a fixed time quantum. Detail the execution timeline step-by-step.",
        input_material=(
            "Processes:\n"
            "- P1: Arrival time = 0 ms, Burst time = 7 ms\n"
            "- P2: Arrival time = 2 ms, Burst time = 4 ms\n"
            "- P3: Arrival time = 4 ms, Burst time = 2 ms\n"
            "Quantum (Q) = 3 ms. Context switch overhead = 0 ms."
        ),
        expected_output_format="Markdown document with sections: '### Execution Schedule Timeline', '### Process Metrics Table', and '### Summary Statistics'.",
        reference_answer=(
            "### Execution Schedule Timeline\n"
            "- t=0 to 3: P1 executes for 3 ms (remaining burst = 4). Ready queue at t=2 adds P2.\n"
            "- t=3 to 6: P2 executes for 3 ms (remaining burst = 1). Ready queue at t=4 adds P3, then t=3 re-queues P1. Queue: [P3, P1, P2].\n"
            "- t=6 to 8: P3 executes for 2 ms (remaining burst = 0, P3 finishes at t=8). Queue: [P1, P2].\n"
            "- t=8 to 11: P1 executes for 3 ms (remaining burst = 1). Queue: [P2, P1].\n"
            "- t=11 to 12: P2 executes for 1 ms (remaining burst = 0, P2 finishes at t=12). Queue: [P1].\n"
            "- t=12 to 13: P1 executes for 1 ms (remaining burst = 0, P1 finishes at t=13).\n\n"
            "### Process Metrics Table\n"
            "| Process | Arrival | Burst | Completion | Turnaround (Completion - Arrival) | Waiting (Turnaround - Burst) |\n"
            "|---|---|---|---|---|---|\n"
            "| P1 | 0 | 7 | 13 | 13 - 0 = 13 ms | 13 - 7 = 6 ms |\n"
            "| P2 | 2 | 4 | 12 | 12 - 2 = 10 ms | 10 - 4 = 6 ms |\n"
            "| P3 | 4 | 2 | 8 | 8 - 4 = 4 ms | 4 - 2 = 2 ms |\n\n"
            "### Summary Statistics\n"
            "- Average Turnaround Time: (13 + 10 + 4) / 3 = 27 / 3 = 9.0 ms.\n"
            "- Average Waiting Time: (6 + 6 + 2) / 3 = 14 / 3 = 4.67 ms."
        ),
        deterministic_constraints={
            "required_sections": ["### Execution Schedule Timeline", "### Process Metrics Table", "### Summary Statistics"],
            "max_words": 650,
            "min_words": 120,
            "forbidden_terms": ["random", "heuristic"],
        },
        rubric_criteria={
            "correctness": "Accurately traces queue arrival order and computes exact completion times (P1=13, P2=12, P3=8), turnaround times (13, 10, 4), and wait times (6, 6, 2).",
            "completeness": "Explicitly details every quantum interval and queue state changes at arrival boundaries.",
            "coherence": "Clear timeline intervals followed by structured tabular summary.",
            "relevance": "Direct deterministic scheduling execution without extraneous queueing theory derivations."
        },
        constraints_and_assumptions="Assume standard round-robin tie-breaking: newly arrived processes enter the ready queue before an expired-quantum process is re-added.",
        complexity_rationale="Low complexity (Level 1): Deterministic simulation of classic OS scheduling algorithm with strict inputs.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=41,
        domain="Technical Reasoning",
        complexity_level=1,
        protocol_split="HELD_OUT",
        title="Binary Search Loop Invariant and Off-by-One Boundary Verification",
        prompt="Analyze the provided binary search implementation. Prove the loop invariant, identify whether an off-by-one error or infinite loop exists under specific edge cases (empty list, target absent, target at index 0, duplicate elements), and provide a formal correctness proof establishing termination.",
        input_material=(
            "```python\n"
            "def binary_search(arr: list[int], target: int) -> int:\n"
            "    low = 0\n"
            "    high = len(arr)\n"
            "    while low < high:\n"
            "        mid = (low + high) // 2\n"
            "        if arr[mid] < target:\n"
            "            low = mid + 1\n"
            "        else:\n"
            "            high = mid\n"
            "    if low < len(arr) and arr[low] == target:\n"
            "        return low\n"
            "    return -1\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Loop Invariant Definition', '### Boundary Edge-Case Analysis', and '### Termination Proof'.",
        reference_answer=(
            "### Loop Invariant Definition\n"
            "The search interval is represented as a half-open interval `[low, high)`. The invariant is: If `target` exists in `arr`, its first occurrence must lie within `arr[low:high]`. For all `i < low`, `arr[i] < target`. For all `j >= high`, `arr[j] >= target`.\n\n"
            "### Boundary Edge-Case Analysis\n"
            "1. Empty list (`len(arr) == 0`): `low = 0, high = 0`. The condition `low < high` is immediately false. Post-condition check `low < len(arr)` evaluates `0 < 0` (false), returning -1 cleanly.\n"
            "2. Target absent: The loop narrows `[low, high)` until `low == high`. The post-condition check verifies if `arr[low] == target`. Since target is absent, it returns -1.\n"
            "3. Target at index 0: If `target == arr[0]`, `arr[mid] >= target` branches to `high = mid`. The interval shrinks to `[0, 1)`, `mid = 0`, then `high = 0`, terminating with `low = 0`. `arr[0] == target` matches, returning index 0.\n"
            "4. Duplicate elements: When `arr[mid] == target`, `high = mid` discards right elements and searches left, correctly finding the *first* (leftmost) occurrence of `target`.\n\n"
            "### Termination Proof\n"
            "At each step, `mid = (low + high) // 2`. Because `low < high`, `low <= mid < high`. If `arr[mid] < target`, `low` increases to `mid + 1 > low`. If `arr[mid] >= target`, `high` decreases to `mid < high`. Thus, the integer range `(high - low)` decreases strictly monotonically by at least 1 in every iteration, guaranteeing termination in at most `ceil(log2(N)) + 1` steps."
        ),
        deterministic_constraints={
            "required_sections": ["### Loop Invariant Definition", "### Boundary Edge-Case Analysis", "### Termination Proof"],
            "max_words": 650,
            "min_words": 120,
            "forbidden_terms": ["flawed", "incorrect implementation"],
        },
        rubric_criteria={
            "correctness": "Correctly identifies that the implementation implements lower_bound on half-open interval [low, high), is free of off-by-one errors, handles all edge cases cleanly, and terminates monotonically.",
            "completeness": "Explicitly analyzes empty array, absent target, index 0, duplicates, and presents formal termination invariant.",
            "coherence": "Rigorous mathematical logic with formal interval notation.",
            "relevance": "Direct focus on algorithmic invariants without irrelevant language trivia."
        },
        constraints_and_assumptions="Assume arr is sorted in non-decreasing order.",
        complexity_rationale="Low complexity (Level 1): Analysis of standard canonical binary search half-open interval algorithm.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 2: Technical Reasoning - Moderate Complexity (Level 2)
    # Calibration: Tasks 5, 6, 7 | Held-Out: Tasks 42, 43
    # =========================================================================

    tasks.append(create_task(
        task_index=5,
        domain="Technical Reasoning",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Two-Phase Locking Conflict Serializability and Deadlock Detection",
        prompt="Evaluate a concurrent database schedule involving three transactions under Strict Two-Phase Locking (SS2PL). Construct the precedence (serialization) graph, test for conflict serializability, trace lock acquisition and release points, and detect any deadlock cycle in the wait-for graph.",
        input_material=(
            "Transactions:\n"
            "- T1: R(A), W(A), R(B), W(B), Commit\n"
            "- T2: R(B), W(B), R(C), W(C), Commit\n"
            "- T3: R(C), W(C), R(A), W(A), Commit\n\n"
            "Interleaved Schedule S:\n"
            "1. T1: R(A)\n"
            "2. T2: R(B)\n"
            "3. T3: R(C)\n"
            "4. T1: W(A)\n"
            "5. T2: W(B)\n"
            "6. T3: W(C)\n"
            "7. T1: R(B) -- Request Shared/Exclusive Lock on B\n"
            "8. T2: R(C) -- Request Shared/Exclusive Lock on C\n"
            "9. T3: R(A) -- Request Shared/Exclusive Lock on A"
        ),
        expected_output_format="Markdown document with sections: '### Lock Acquisition and Blocking Sequence', '### Wait-For Graph Construction', and '### Deadlock and Serializability Resolution'.",
        reference_answer=(
            "### Lock Acquisition and Blocking Sequence\n"
            "Under Strict 2PL, exclusive locks (X-locks) acquired for writes are held until transaction commit:\n"
            "- Step 4: T1 holds X-lock on A.\n"
            "- Step 5: T2 holds X-lock on B.\n"
            "- Step 6: T3 holds X-lock on C.\n"
            "- Step 7: T1 requests lock on B. Because T2 holds X-lock on B, T1 is BLOCKED waiting for T2.\n"
            "- Step 8: T2 requests lock on C. Because T3 holds X-lock on C, T2 is BLOCKED waiting for T3.\n"
            "- Step 9: T3 requests lock on A. Because T1 holds X-lock on A, T3 is BLOCKED waiting for T1.\n\n"
            "### Wait-For Graph Construction\n"
            "The wait-for graph contains directed edges `Ti -> Tj` where Ti waits for a lock held by Tj:\n"
            "- T1 -> T2 (T1 waits for resource B held by T2)\n"
            "- T2 -> T3 (T2 waits for resource C held by T3)\n"
            "- T3 -> T1 (T3 waits for resource A held by T1)\n"
            "This creates a direct directed cycle: T1 -> T2 -> T3 -> T1.\n\n"
            "### Deadlock and Serializability Resolution\n"
            "1. Deadlock: The cycle in the wait-for graph represents an unresolved circular wait condition (deadlock). None of the transactions can make progress or reach commit.\n"
            "2. Serializability: Because the schedule deadlocks before completion, it cannot produce a valid serialized execution without aborting one transaction.\n"
            "3. Resolution: An active transaction must be aborted (victim selection). For example, aborting T3 breaks the edge T2 -> T3 and releases X-lock on C, allowing T2 to acquire C, commit, and release B, allowing T1 to complete. The equivalent serial order becomes T2 -> T1."
        ),
        deterministic_constraints={
            "required_sections": ["### Lock Acquisition and Blocking Sequence", "### Wait-For Graph Construction", "### Deadlock and Serializability Resolution"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["unsolvable", "magic"],
        },
        rubric_criteria={
            "correctness": "Accurately traces X-lock states, identifies all blocking points, constructs the exact cycle T1 -> T2 -> T3 -> T1, and explains deadlock resolution.",
            "completeness": "Explicitly details lock semantics per step, wait-for graph edges, and victim abort requirement.",
            "coherence": "Structured chronological progression matching relational database theory.",
            "relevance": "Precise transactional semantics without unrelated database concepts."
        },
        constraints_and_assumptions="Assume Strict 2PL with exclusive write locks and shared read locks held until commit.",
        complexity_rationale="Moderate complexity (Level 2): Multi-transaction concurrency reasoning requiring wait-for graph analysis and deadlock cycle detection.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=6,
        domain="Technical Reasoning",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Lamport Timestamps and Total Causal Event Ordering",
        prompt="Calculate Lamport logical timestamps for a distributed system consisting of three processes (P1, P2, P3) exchanging messages. Assign logical timestamps to all internal, send, and receive events using Lamport's algorithm. Then, apply tie-breaking using process ID to derive a strict total causal ordering of all events.",
        input_material=(
            "Events and Messages:\n"
            "- P1 executes internal event a, then sends message m1 to P2 (event b).\n"
            "- P2 executes internal event c, receives m1 (event d), then sends m2 to P3 (event e).\n"
            "- P3 executes internal event f, receives m2 (event g), then sends m3 to P1 (event h).\n"
            "- P1 receives m3 (event i).\n"
            "Initial clock values for all processes = 0. Rule: Clock increments by 1 before internal/send event. On receive: clock = max(local_clock, msg_clock) + 1. Tie breaker: lower process ID takes precedence (P1 < P2 < P3)."
        ),
        expected_output_format="Markdown document with sections: '### Event Timestamp Derivations', '### Process Clock Traces', and '### Total Causal Ordering'.",
        reference_answer=(
            "### Event Timestamp Derivations\n"
            "- P1: event a (internal): clock = 0 + 1 = 1. Timestamp L(a) = 1.\n"
            "- P1: event b (send m1): clock = 1 + 1 = 2. Timestamp L(b) = 2. Message m1 carries timestamp 2.\n"
            "- P2: event c (internal): clock = 0 + 1 = 1. Timestamp L(c) = 1.\n"
            "- P2: event d (receive m1): clock = max(1, 2) + 1 = 3. Timestamp L(d) = 3.\n"
            "- P2: event e (send m2): clock = 3 + 1 = 4. Timestamp L(e) = 4. Message m2 carries timestamp 4.\n"
            "- P3: event f (internal): clock = 0 + 1 = 1. Timestamp L(f) = 1.\n"
            "- P3: event g (receive m2): clock = max(1, 4) + 1 = 5. Timestamp L(g) = 5.\n"
            "- P3: event h (send m3): clock = 5 + 1 = 6. Timestamp L(h) = 6. Message m3 carries timestamp 6.\n"
            "- P1: event i (receive m3): clock = max(2, 6) + 1 = 7. Timestamp L(i) = 7.\n\n"
            "### Process Clock Traces\n"
            "- P1 sequence: a (L=1), b (L=2), i (L=7)\n"
            "- P2 sequence: c (L=1), d (L=3), e (L=4)\n"
            "- P3 sequence: f (L=1), g (L=5), h (L=6)\n\n"
            "### Total Causal Ordering\n"
            "Order by (Lamport Timestamp, Process ID):\n"
            "1. (1, P1) -> Event a\n"
            "2. (1, P2) -> Event c\n"
            "3. (1, P3) -> Event f\n"
            "4. (2, P1) -> Event b\n"
            "5. (3, P2) -> Event d\n"
            "6. (4, P2) -> Event e\n"
            "7. (5, P3) -> Event g\n"
            "8. (6, P3) -> Event h\n"
            "9. (7, P1) -> Event i\n"
            "Strict total order: a < c < f < b < d < e < g < h < i."
        ),
        deterministic_constraints={
            "required_sections": ["### Event Timestamp Derivations", "### Process Clock Traces", "### Total Causal Ordering"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["vector clock", "physical clock"],
        },
        rubric_criteria={
            "correctness": "Accurately applies Lamport's rules yielding exact timestamps (a=1, b=2, c=1, d=3, e=4, f=1, g=5, h=6, i=7) and exact total order using process ID tie-breaker.",
            "completeness": "Covers all 9 events across all 3 processes with explicit clock transitions.",
            "coherence": "Structured step-by-step mathematical reasoning.",
            "relevance": "Strict focus on Lamport logical clocks."
        },
        constraints_and_assumptions="Assume reliable point-to-point message transmission with positive transit delay.",
        complexity_rationale="Moderate complexity (Level 2): Distributed systems temporal reasoning requiring causal state tracking across concurrent processes.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=7,
        domain="Technical Reasoning",
        complexity_level=2,
        protocol_split="CALIBRATION",
        title="Cache Coherence MESI Protocol State Invalidation and Store Buffers",
        prompt="Analyze the state transitions in a dual-core symmetric multiprocessor system implementing the MESI (Modified, Exclusive, Shared, Invalid) cache coherence protocol with store buffers and memory barriers. Trace the cache states of a shared memory location X across a sequence of concurrent memory operations. Identify when an invalidation queue causes memory reordering and where a store fence is required.",
        input_material=(
            "Initial State: Variable X = 0. Core 0 and Core 1 have X in Invalid (I) state.\n"
            "Sequence of Operations:\n"
            "1. Core 0: Read X\n"
            "2. Core 0: Write X = 42\n"
            "3. Core 1: Read X\n"
            "4. Core 1: Write X = 99\n"
            "Assume Core 0 uses an asynchronous store buffer."
        ),
        expected_output_format="Markdown document with sections: '### MESI State Transitions', '### Store Buffer and Invalidation Race', and '### Memory Barrier Placement'.",
        reference_answer=(
            "### MESI State Transitions\n"
            "1. Core 0 Read X: Core 0 issues a BusRd. Main memory supplies X=0. Core 0 transitions from Invalid (I) -> Exclusive (E) since no other core caches X.\n"
            "2. Core 0 Write X = 42: Core 0 transitions from Exclusive (E) -> Modified (M). Because it held E, no bus invalidation was required immediately; the cache line is marked M and dirty.\n"
            "3. Core 1 Read X: Core 1 issues BusRd. Core 0 snoops BusRd, intervenes by flushing X=42 to memory (or bus transfer), and transitions M -> Shared (S). Core 1 receives X=42 and transitions I -> Shared (S).\n"
            "4. Core 1 Write X = 99: Core 1 issues BusUpgr (Invalidate). Core 0 snoops BusUpgr and transitions S -> Invalid (I). Core 1 transitions S -> Modified (M) with local value 99.\n\n"
            "### Store Buffer and Invalidation Race\n"
            "If Core 0 executes a store using an asynchronous store buffer without waiting for invalidation acknowledgments, subsequent local loads may bypass pending stores. Furthermore, if Core 1 places the invalidation message into an Invalidation Queue instead of processing it synchronously, Core 1 may read stale values of X even after Core 0 initiated the write.\n\n"
            "### Memory Barrier Placement\n"
            "- Store Barrier (smp_wmb / sfence) on Core 0: Flushes the local store buffer to the cache before any subsequent stores become visible.\n"
            "- Read Barrier (smp_rmb / lfence) on Core 1: Forces the processor to drain its invalidation queue before executing any subsequent loads, ensuring visibility of the invalidation."
        ),
        deterministic_constraints={
            "required_sections": ["### MESI State Transitions", "### Store Buffer and Invalidation Race", "### Memory Barrier Placement"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["moesi", "dragon protocol"],
        },
        rubric_criteria={
            "correctness": "Accurately traces MESI states (I->E, E->M, M->S + I->S, S->M + S->I) and correctly explains store buffers, invalidation queues, and barrier semantics.",
            "completeness": "Covers both bus transactions (BusRd, BusUpgr) and hardware queue mechanisms.",
            "coherence": "Rigorous hardware architecture terminology and causal explanations.",
            "relevance": "Strict focus on MESI cache coherence and weak memory model hardware primitives."
        },
        constraints_and_assumptions="Assume write-back cache with MESI snooping on a shared bus.",
        complexity_rationale="Moderate complexity (Level 2): Hardware multi-core architecture reasoning combining protocol state machines with memory order barriers.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=42,
        domain="Technical Reasoning",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Asynchronous Event Loop Starvation and Threadpool Task Offloading",
        prompt="Analyze an asynchronous Python asyncio web service experiencing severe latency degradation and request timeouts under moderate load. Diagnose the concurrency bug causing event loop starvation, quantify the blocking duration, and propose an architecture-compliant threadpool offloading fix using `loop.run_in_executor`.",
        input_material=(
            "```python\n"
            "import asyncio\n"
            "import hashlib\n"
            "from fastapi import FastAPI\n\n"
            "app = FastAPI()\n\n"
            "@app.post('/compute-hash')\n"
            "async def compute_hash(payload: str):\n"
            "    # CPU-intensive key derivation\n"
            "    key = payload.encode('utf-8')\n"
            "    for _ in range(5_000_000):\n"
            "        key = hashlib.sha256(key).digest()\n"
            "    return {'hash': key.hex()}\n"
            "```"
        ),
        expected_output_format="Markdown document with sections: '### Starvation Diagnosis', '### Event Loop Telemetry Impact', and '### Offloading Solution'.",
        reference_answer=(
            "### Starvation Diagnosis\n"
            "The endpoint is declared `async def compute_hash`, but it executes a synchronous, CPU-intensive tight loop performing 5,000,000 SHA-256 iterations directly inside the coroutine. In `asyncio`, cooperative multitasking requires coroutines to yield control via `await`. Because this CPU loop never yields, it monopolizes the single OS thread running the event loop, blocking all other pending network I/O, heartbeats, and concurrent request scheduling.\n\n"
            "### Event Loop Telemetry Impact\n"
            "1. Latency Spike: While one request is executing (~300-800 ms of continuous CPU work depending on CPU clock), the event loop cannot process socket accept, read, or write events.\n"
            "2. Cascading Timeouts: Incoming HTTP connections queue in the OS kernel TCP listen backlog (`somaxconn`). Once the backlog fills or client timeouts (e.g. 5s) elapse, reverse proxies (e.g. Nginx) drop connections with 504 Gateway Timeout.\n\n"
            "### Offloading Solution\n"
            "CPU-bound tasks must be offloaded to a `ThreadPoolExecutor` or `ProcessPoolExecutor`:\n"
            "```python\n"
            "import asyncio\n"
            "import hashlib\n"
            "from concurrent.futures import ProcessPoolExecutor\n"
            "from fastapi import FastAPI\n\n"
            "app = FastAPI()\n"
            "executor = ProcessPoolExecutor(max_workers=4)\n\n"
            "def _cpu_bound_hash(payload: str) -> str:\n"
            "    key = payload.encode('utf-8')\n"
            "    for _ in range(5_000_000):\n"
            "        key = hashlib.sha256(key).digest()\n"
            "    return key.hex()\n\n"
            "@app.post('/compute-hash')\n"
            "async def compute_hash(payload: str):\n"
            "    loop = asyncio.get_running_loop()\n"
            "    result = await loop.run_in_executor(executor, _cpu_bound_hash, payload)\n"
            "    return {'hash': result}\n"
            "```"
        ),
        deterministic_constraints={
            "required_sections": ["### Starvation Diagnosis", "### Event Loop Telemetry Impact", "### Offloading Solution"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["multiprocessing.dummy"],
        },
        rubric_criteria={
            "correctness": "Correctly diagnoses CPU-bound blocking in single-threaded event loop and provides valid offloading using run_in_executor with ProcessPoolExecutor or ThreadPoolExecutor.",
            "completeness": "Covers event loop stall mechanism, network queuing fallout, and correct asynchronous wrapper code.",
            "coherence": "Clear separation between architectural diagnosis, failure telemetry, and working code remedy.",
            "relevance": "Strict focus on asyncio concurrency models."
        },
        constraints_and_assumptions="Assume standard CPython with Global Interpreter Lock (GIL). Note ProcessPoolExecutor avoids GIL contention for heavy CPU hashing.",
        complexity_rationale="Moderate complexity (Level 2): Concurrency analysis of asynchronous I/O frameworks under synchronous CPU-bound contention.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=43,
        domain="Technical Reasoning",
        complexity_level=2,
        protocol_split="HELD_OUT",
        title="Raft Leader Election Split-Vote Resolution and Term Monotonicity",
        prompt="Analyze a 5-node Raft consensus cluster (Nodes S1, S2, S3, S4, S5) experiencing simultaneous election timeouts in Term 1. Trace the split-vote occurrence, demonstrate why no candidate wins a majority, and explain how randomized election timeouts restore leadership in Term 2 while preserving term monotonicity and log safety.",
        input_material=(
            "Cluster state at Term 1:\n"
            "- Leader S1 crashes.\n"
            "- Current Term on all surviving nodes = 1.\n"
            "- Node S2 and S3 time out simultaneously at t=150ms and increment Term to 2.\n"
            "- S2 requests votes from S1, S3, S4, S5.\n"
            "- S3 requests votes from S1, S2, S4, S5.\n"
            "- S4 grants vote to S2 first. S5 grants vote to S3 first."
        ),
        expected_output_format="Markdown document with sections: '### Term 1 Split Vote Scenario', '### Quorum Arithmetic and Deadlock', and '### Term 2 Resolution via Randomized Timeouts'.",
        reference_answer=(
            "### Term 1 Split Vote Scenario\n"
            "Nodes S2 and S3 transition to Candidate state, increment their term to 2, and vote for themselves:\n"
            "- S2 has 1 vote (self: S2).\n"
            "- S3 has 1 vote (self: S3).\n"
            "- S4 receives RequestVote from S2 first and casts its vote for S2 in Term 2. S4 cannot vote again in Term 2 (at most one vote per term).\n"
            "- S5 receives RequestVote from S3 first and casts its vote for S3 in Term 2. S5 cannot vote again in Term 2.\n"
            "- Node S1 is offline and unreachable.\n\n"
            "### Quorum Arithmetic and Deadlock\n"
            "In a 5-node cluster, a majority quorum requires `floor(N/2) + 1 = floor(5/2) + 1 = 3` votes.\n"
            "- S2 vote total = 2 votes (S2, S4).\n"
            "- S3 vote total = 2 votes (S3, S5).\n"
            "Neither candidate reaches 3 votes. Because neither candidate achieves a majority, neither can transition to Leader. Without further action, an election deadlock occurs.\n\n"
            "### Term 2 Resolution via Randomized Timeouts\n"
            "Raft resolves split votes through randomized election timeouts (typically 150-300 ms):\n"
            "1. Each candidate resets its election timer with a randomized duration.\n"
            "2. Suppose S2 draws 170 ms and S3 draws 280 ms.\n"
            "3. S2 times out first, increments term to 3, votes for itself, and broadcasts RequestVote(Term=3).\n"
            "4. S4 and S5 have higher current term (3 > 2), so they grant their Term 3 votes to S2 (assuming S2's log is up-to-date).\n"
            "5. S2 gathers 3 votes (S2, S4, S5), achieves majority quorum, transitions to Leader, and immediately broadcasts AppendEntries heartbeats.\n"
            "6. When S3 receives the heartbeat with Term 3 >= current Term, S3 recognizes S2 as leader and reverts to Follower."
        ),
        deterministic_constraints={
            "required_sections": ["### Term 1 Split Vote Scenario", "### Quorum Arithmetic and Deadlock", "### Term 2 Resolution via Randomized Timeouts"],
            "max_words": 700,
            "min_words": 150,
            "forbidden_terms": ["paxos", "viewstamped"],
        },
        rubric_criteria={
            "correctness": "Accurate majority calculation (3 of 5), vote tallying (2 for S2, 2 for S3), term transition explanation, and randomized timer resolution mechanics.",
            "completeness": "Covers vote constraints per term, candidate state machine, and heartbeat transition back to follower.",
            "coherence": "Structured narrative aligned with the formal Raft consensus specification.",
            "relevance": "Strictly adheres to Raft election mechanics without extraneous consensus comparisons."
        },
        constraints_and_assumptions="Assume all surviving nodes have identical log histories up to the crash of S1.",
        complexity_rationale="Moderate complexity (Level 2): Distributed consensus protocol analysis involving quorum arithmetic, candidate states, and randomized symmetry breaking.",
        human_verification_flag=False,
    ))

    # =========================================================================
    # CELL 3: Technical Reasoning - High Complexity (Level 3)
    # Calibration: Tasks 8, 9, 10 | Held-Out: Tasks 44, 45
    # =========================================================================

    tasks.append(create_task(
        task_index=8,
        domain="Technical Reasoning",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Practical Byzantine Fault Tolerance (PBFT) Quorum Derivation under Asymmetric Partition",
        prompt="Derive the formal resilience boundary $N \\ge 3f + 1$ for Practical Byzantine Fault Tolerance (PBFT) consensus. Prove mathematically why $N = 3f$ is insufficient in a partially synchronous network where $f$ nodes are Byzantine and messages from $f$ benign nodes are delayed by network partitions. Analyze the Prepare and Commit quorum thresholds and calculate the exact message complexity per agreed request.",
        input_material=(
            "Consensus Parameters:\n"
            "- Total nodes: N\n"
            "- Maximum faulty / Byzantine nodes: f\n"
            "- Network model: Partial synchrony (messages may be delayed arbitrarily but eventually arrive)\n"
            "- PBFT phases: Pre-prepare, Prepare, Commit."
        ),
        expected_output_format="Markdown document with sections: '### Derivation of N >= 3f + 1 Resilience', '### Failure Proof for N = 3f', '### Quorum Thresholds and Intersections', and '### Message Complexity Analysis'.",
        reference_answer=(
            "### Derivation of N >= 3f + 1 Resilience\n"
            "In an asynchronous or partially synchronous network with up to $f$ Byzantine (arbitrary/malicious) nodes:\n"
            "1. An algorithm cannot wait for all $N$ responses because $f$ nodes might be faulty and fail to respond. Therefore, any quorum $Q$ must be able to proceed after receiving at most $N - f$ responses.\n"
            "2. Among those $N - f$ responses, up to $f$ could originate from Byzantine nodes sending false data. Thus, the non-faulty responses in the quorum equal at least $(N - f) - f = N - 2f$.\n"
            "3. For the system to make a correct decision, non-faulty nodes that agreed must outnumber the faulty nodes: $N - 2f > f \\implies N > 3f$.\n"
            "4. Since $N$ is an integer, $N_{\\min} = 3f + 1$.\n\n"
            "### Failure Proof for N = 3f\n"
            "Suppose $N = 3f$. Partition the nodes into three sets of size $f$: $A$ (benign), $B$ (benign), and $F$ (Byzantine).\n"
            "- Case 1: Nodes in $F$ are silent; network delays messages between $A$ and $B$. Set $A$ receives responses only from $A$ and $F$ ($2f$ nodes) and commits value $v$.\n"
            "- Case 2: Byzantine nodes in $F$ lie and tell set $B$ that value $v'$ was chosen, while delaying messages from $A$. Set $B$ receives $2f$ responses (from $B$ and $F$) and commits value $v' \\ne v$.\n"
            "Because $A \\cap B = \\emptyset$, the two disjoint benign quorums commit conflicting values, violating safety.\n\n"
            "### Quorum Thresholds and Intersections\n"
            "In PBFT, a valid certificate (Prepare or Commit) requires $2f + 1$ identical messages from distinct nodes.\n"
            "- Any two quorums $Q_1, Q_2$ of size $2f + 1$ out of $3f + 1$ satisfy:\n"
            "  $|Q_1 \\cap Q_2| = |Q_1| + |Q_2| - |Q_1 \\cup Q_2| \\ge (2f + 1) + (2f + 1) - (3f + 1) = f + 1$.\n"
            "- Since at most $f$ nodes are Byzantine, $|Q_1 \\cap Q_2|$ contains at least $(f + 1) - f = 1$ non-faulty node.\n"
            "This non-faulty node guarantees intersection and enforces uniqueness across views.\n\n"
            "### Message Complexity Analysis\n"
            "For a single client request across $N$ replicas:\n"
            "1. Pre-Prepare: Primary broadcasts to $N-1$ backups = $O(N)$ messages.\n"
            "2. Prepare: Every replica broadcasts to all replicas = $N \\times (N-1) = O(N^2)$ messages.\n"
            "3. Commit: Every replica broadcasts to all replicas = $N \\times (N-1) = O(N^2)$ messages.\n"
            "Total message complexity per request = $O(N^2)$."
        ),
        deterministic_constraints={
            "required_sections": ["### Derivation of N >= 3f + 1 Resilience", "### Failure Proof for N = 3f", "### Quorum Thresholds and Intersections", "### Message Complexity Analysis"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["trivial", "heuristically"],
        },
        rubric_criteria={
            "correctness": "Accurately derives N >= 3f + 1 via Pigeonhole principle, provides formal counterexample for N = 3f, proves |Q1 intersect Q2| >= f + 1, and derives O(N^2) complexity.",
            "completeness": "Covers all four required analytical sections with formal set-theoretic intersections and phase breakdown.",
            "coherence": "Rigorous mathematical and distributed systems proof structure.",
            "relevance": "Direct mathematical derivation without irrelevant PBFT history."
        },
        constraints_and_assumptions="Assume cryptographic digital signatures prevent identity spoofing, but message delivery is partially synchronous.",
        complexity_rationale="High complexity (Level 3): Formal distributed systems proof requiring Byzantine fault tolerance quorum intersections and counterexample synthesis.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=9,
        domain="Technical Reasoning",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Lock-Free Bounded Queue Design Using Compare-and-Swap with ABA Mitigation",
        prompt="Design a high-throughput, lock-free single-producer single-consumer or multi-producer multi-consumer bounded ring buffer in C/C++ style pseudocode using atomic Compare-And-Swap (CAS). Formulate an explicit solution to the ABA problem using tagged pointers or versioned indices, prove freedom from deadlocks and livelocks, and specify the exact memory ordering semantics (acquire, release, acq_rel) required on modern weakly-ordered CPUs.",
        input_material=(
            "Requirements:\n"
            "- Data structure: Bounded circular array of capacity CAP (power of 2)\n"
            "- Concurrency: Multiple concurrent enqueuers and dequeuers\n"
            "- Primitives: std::atomic operations\n"
            "- Memory model: C++11 memory model (memory_order_relaxed, memory_order_acquire, memory_order_release)."
        ),
        expected_output_format="Markdown document with sections: '### Node/Slot Architecture and Tagged Versioning', '### Enqueue and Dequeue CAS Implementation', '### ABA Mitigation Proof', and '### Memory Ordering and Barrier Specifications'.",
        reference_answer=(
            "### Node/Slot Architecture and Tagged Versioning\n"
            "To achieve lock-free MPMC queueing without ABA hazards or dynamic pointer recycling, each array slot contains a turn/sequence counter alongside data:\n"
            "```cpp\n"
            "struct Cell {\n"
            "    std::atomic<size_t> sequence;\n"
            "    T data;\n"
            "};\n"
            "Cell buffer[CAP]; // CAP must be power of 2\n"
            "std::atomic<size_t> enqueue_pos{0};\n"
            "std::atomic<size_t> dequeue_pos{0};\n"
            "```\n"
            "Initialization: For each slot `i`, `buffer[i].sequence.store(i, std::memory_order_relaxed)`.\n\n"
            "### Enqueue and Dequeue CAS Implementation\n"
            "```cpp\n"
            "bool enqueue(const T& data) {\n"
            "    Cell* cell;\n"
            "    size_t pos = enqueue_pos.load(std::memory_order_relaxed);\n"
            "    for (;;) {\n"
            "        cell = &buffer[pos & (CAP - 1)];\n"
            "        size_t seq = cell->sequence.load(std::memory_order_acquire);\n"
            "        intptr_t diff = (intptr_t)seq - (intptr_t)pos;\n"
            "        if (diff == 0) {\n"
            "            if (enqueue_pos.compare_exchange_weak(pos, pos + 1, std::memory_order_relaxed)) {\n"
            "                break;\n"
            "            }\n"
            "        } else if (diff < 0) {\n"
            "            return false; // Queue is full\n"
            "        } else {\n"
            "            pos = enqueue_pos.load(std::memory_order_relaxed);\n"
            "        }\n"
            "    }\n"
            "    cell->data = data;\n"
            "    cell->sequence.store(pos + 1, std::memory_order_release);\n"
            "    return true;\n"
            "}\n"
            "```\n\n"
            "### ABA Mitigation Proof\n"
            "The ABA problem occurs when a memory location transitions from A to B and back to A, causing a CAS to succeed spuriously while underlying structure changed. In this design, sequence numbers increment monotonically by 1 per write cycle: a slot at index `i` transitions through `i` -> `i + 1` (after enqueue) -> `i + CAP` (after dequeue). Because sequence counters wrap only after $2^{64}$ operations, sequence value recycling within any conceivable thread stall window is mathematically negligible ($> 500$ years at 10 GHz), provably preventing ABA false positives.\n\n"
            "### Memory Ordering and Barrier Specifications\n"
            "1. `cell->sequence.load(std::memory_order_acquire)`: Establishes acquire semantics, ensuring that previous stores to `cell->data` from preceding operations are visible before the thread reads or modifies the slot.\n"
            "2. `cell->sequence.store(..., std::memory_order_release)`: Establishes release semantics, ensuring the write to `cell->data` is globally committed and visible before the incremented sequence counter signals slot readiness to peer threads.\n"
            "3. `enqueue_pos` CAS uses `memory_order_relaxed` because linearization is established by the cell sequence acquire/release synchronization."
        ),
        deterministic_constraints={
            "required_sections": ["### Node/Slot Architecture and Tagged Versioning", "### Enqueue and Dequeue CAS Implementation", "### ABA Mitigation Proof", "### Memory Ordering and Barrier Specifications"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["mutex", "pthread_mutex_lock"],
        },
        rubric_criteria={
            "correctness": "Provides mathematically sound lock-free queue algorithm (Dmitry Vyukov MPMC or equivalent), accurate monotonic sequence tag ABA mitigation, and correct C++11 memory_order acquire/release pairings.",
            "completeness": "Covers slot structure, pseudocode implementation, formal ABA proof, and memory ordering.",
            "coherence": "Flawless concurrent systems pseudocode and rigorous formal proofs.",
            "relevance": "Strictly addresses lock-free synchronization without resorting to locks or spinlocks."
        },
        constraints_and_assumptions="Assume 64-bit architecture with hardware CAS support.",
        complexity_rationale="High complexity (Level 3): Advanced concurrent programming requiring lock-free atomics, memory model ordering proofs, and ABA hazard mitigation.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=10,
        domain="Technical Reasoning",
        complexity_level=3,
        protocol_split="CALIBRATION",
        title="Query Optimizer Cost Model and Join Ordering under Skewed Selectivity",
        prompt="Derive the optimal join order and physical operator selection (Hash Join vs Index Nested Loop Join vs Sort-Merge Join) for a complex multi-table query. Given catalog statistics, table cardinalities, unclustered B+ tree indexes, and data skew (Zipfian distribution), compute the exact cost metric (I/O pages + CPU tuple evaluations) for alternative Left-Deep execution trees and explain why standard Selinger independence assumptions produce suboptimal plans.",
        input_material=(
            "Tables:\n"
            "- Users (U): 1,000,000 rows, 50,000 pages (20 rows/page). Index on U.id (clustered, height=3).\n"
            "- Orders (O): 10,000,000 rows, 200,000 pages (50 rows/page). Foreign key O.user_id, indexed unclustered (height=3).\n"
            "- OrderItems (OI): 40,000,000 rows, 800,000 pages (50 rows/page). Foreign key OI.order_id, indexed unclustered (height=4).\n\n"
            "Query Predicate: Selectivity of U.country = 'CH' is 0.01 (10,000 users). But users from CH place on average 50 orders (Zipfian skew), rather than the global average of 10 orders/user.\n"
            "Buffer pool size = 10,000 pages."
        ),
        expected_output_format="Markdown document with sections: '### Cardinality Estimation under Correlation Skew', '### Candidate Join Plan Cost Formulations', and '### Optimizer Misestimation Diagnosis'.",
        reference_answer=(
            "### Cardinality Estimation under Correlation Skew\n"
            "1. Standard Independence Assumption (Selinger Model):\n"
            "   - Filtered Users |U'| = 1,000,000 * 0.01 = 10,000 rows.\n"
            "   - Naive estimate: |U' join O| = 10,000 * (10,000,000 / 1,000,000) = 100,000 orders.\n"
            "2. Actual Skewed Reality (Zipfian Skew):\n"
            "   - Swiss users average 50 orders/user. Actual |U' join O| = 10,000 * 50 = 500,000 orders (5x underestimation by naive model!).\n"
            "   - Corresponding OrderItems = 500,000 * 4 = 2,000,000 items.\n\n"
            "### Candidate Join Plan Cost Formulations\n"
            "Plan A: Index Nested Loops Join (INLJ) `(U' ⋈ O) ⋈ OI`:\n"
            "- U' scan: 50,000 pages * 0.01 = 500 I/Os.\n"
            "- Join with O via unclustered index: 10,000 index lookups. For each match, 50 orders are looked up. Because index is unclustered, each row fetch risks a random I/O: 10,000 * (3 index pages + 50 random data pages) = 530,000 I/Os!\n"
            "- Total Plan A cost > 2,000,000 I/Os.\n\n"
            "Plan B: Hash Join `(U' ⋈ O) ⋈ OI`:\n"
            "- Build hash table on U' (10,000 rows * 100 bytes = 1 MB, fits easily in 10,000 page buffer pool = 80 MB).\n"
            "- Full table scan on Orders: 200,000 sequential I/Os.\n"
            "- Probe hash table: outputs 500,000 matched orders. Size = 500,000 * 100 bytes = 50 MB (fits in memory).\n"
            "- Full table scan on OrderItems: 800,000 sequential I/Os.\n"
            "- Total Plan B cost = 500 + 200,000 + 800,000 = 1,000,500 sequential I/Os.\n"
            "Since sequential I/O is 10-20x faster than random I/O, Plan B outperforms Plan A by over an order of magnitude.\n\n"
            "### Optimizer Misestimation Diagnosis\n"
            "The Selinger optimizer assumes attribute value independence (AVI). It predicted only 100,000 order rows, which made INLJ appear falsely competitive. Because real-world attributes exhibit strong correlation skew, naive cost models select unclustered INLJ, leading to catastrophic disk thrashing. Mitigations include multi-column histograms, extended statistics, or sampling-based dynamic re-optimization."
        ),
        deterministic_constraints={
            "required_sections": ["### Cardinality Estimation under Correlation Skew", "### Candidate Join Plan Cost Formulations", "### Optimizer Misestimation Diagnosis"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["impossible to know", "pure chance"],
        },
        rubric_criteria={
            "correctness": "Accurately quantifies the 5x cardinality underestimation (100k vs 500k), computes I/O costs for INLJ vs Hash Join, and explains attribute value independence violation.",
            "completeness": "Covers both cardinality derivation, physical operator trade-offs (random vs sequential I/O), buffer pool constraints, and optimizer remediation.",
            "coherence": "Structured analytical walkthrough following modern database system internals.",
            "relevance": "Strictly adheres to query optimization principles."
        },
        constraints_and_assumptions="Assume standard magnetic/SSD I/O cost weighting where sequential scan is significantly cheaper than random unclustered leaf page probes.",
        complexity_rationale="High complexity (Level 3): Advanced database internals requiring cardinality estimation under statistical data skew, memory buffer limits, and cost model evaluation.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=44,
        domain="Technical Reasoning",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Chandy-Lamport Distributed Snapshot Channel State Invariant under In-Flight Asymmetry",
        prompt="Execute a formal execution trace of the Chandy-Lamport distributed snapshot algorithm across three nodes (A, B, C) with in-flight message transit. Given asymmetric network latencies and concurrent marker transmissions, trace the recorded local states and incoming channel states. Prove that the recorded global state represents a consistent cut that is causally reachable from the initial state.",
        input_material=(
            "Nodes: A, B, C connected via FIFO channels.\n"
            "Initial Balances: A = $100, B = $50, C = $30. Total system money = $180.\n"
            "Events:\n"
            "1. Node A sends $20 to B (message m1).\n"
            "2. Node A initiates Snapshot: records local state (Balance=$80) and sends Marker on all outgoing channels (to B, to C).\n"
            "3. Node B receives m1 ($20) from A.\n"
            "4. Node B sends $10 to C (message m2).\n"
            "5. Node B receives Marker from A.\n"
            "6. Node C receives Marker from A.\n"
            "7. Node C receives m2 ($10) from B.\n"
            "8. Node C receives Marker from B.\n"
            "FIFO assumption holds on all directed channels."
        ),
        expected_output_format="Markdown document with sections: '### Node and Channel State Trace', '### Recorded Global Snapshot Vector', and '### Consistent Cut Proof and Invariant Verification'.",
        reference_answer=(
            "### Node and Channel State Trace\n"
            "1. Node A Trace:\n"
            "   - Event 1: Node A sends m1 ($20) to B. Local balance becomes $100 - $20 = $80.\n"
            "   - Event 2: Node A initiates snapshot: records its local state as $80. Sends Marker to B (channel A -> B) and Marker to C (channel A -> C).\n\n"
            "2. Node B Trace (FIFO Channel A -> B: m1 arrives before Marker):\n"
            "   - Event 3: Node B receives m1 ($20) from A. Local balance becomes $50 + $20 = $70.\n"
            "   - Event 4: Node B sends m2 ($10) to C. Local balance becomes $70 - $10 = $60.\n"
            "   - Event 5: Node B receives Marker from A (first time B sees marker). B immediately records its local state as $60. Because m1 arrived before the marker, channel A -> B is marked empty []. B starts recording incoming messages on channel C -> B. B forwards Marker on all outgoing channels (to A, to C).\n\n"
            "3. Node C Trace (FIFO Channels A -> C and B -> C):\n"
            "   - Event 6: Node C receives Marker from A (first time C sees marker). C immediately records its local state as $30. Channel A -> C is marked empty []. C starts recording incoming messages on channel B -> C. C forwards Marker on all outgoing channels (to A, to B).\n"
            "   - Event 7: Node C receives m2 ($10) from B. Because channel B -> C is currently in recording state (C has seen Marker from A but not yet from B), message m2 ($10) is recorded into Channel State (B -> C). C's local state remains unchanged ($30).\n"
            "   - Event 8: Node C receives Marker from B. C stops recording channel B -> C. Channel B -> C state is finalized as [$10].\n\n"
            "### Recorded Global Snapshot Vector\n"
            "- Local Node States:\n"
            "  * Node A: $80\n"
            "  * Node B: $60\n"
            "  * Node C: $30\n"
            "- Channel States:\n"
            "  * Channel A -> B: [] (empty)\n"
            "  * Channel A -> C: [] (empty)\n"
            "  * Channel B -> A: [] (empty)\n"
            "  * Channel C -> A: [] (empty)\n"
            "  * Channel C -> B: [] (empty)\n"
            "  * Channel B -> C: [$10] (message m2 in-flight)\n"
            "Total Recorded Money = $80 + $60 + $30 + $10 = $180.\n\n"
            "### Consistent Cut Proof and Invariant Verification\n"
            "The invariant $\\sum \\text{Nodes} + \\sum \\text{Channels} = \\$180$ is preserved exactly. The snapshot defines a consistent cut: for every event $e$ included in the snapshot, all events that causally preceded $e$ are also included. Under the FIFO channel invariant, every message sent before the sender's marker is either received before the receiver's marker (recorded in local state) or arrives while the channel is being recorded (recorded in channel state). No message is recorded as received before it was sent, demonstrating strict correctness of the Chandy-Lamport recording protocol under asynchronous FIFO communication."
        ),
        deterministic_constraints={
            "required_sections": ["### Node and Channel State Trace", "### Recorded Global Snapshot Vector", "### Consistent Cut Proof and Invariant Verification"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["vector clocks", "lossy"],
        },
        rubric_criteria={
            "correctness": "Accurately traces FIFO marker mechanics, records exact node balances ($80, $60, $30) and channel state (m2=$10), verifies total invariant ($180), and proves consistent cut.",
            "completeness": "Covers FIFO channel mechanics, marker forwarding rules, channel recording activation/termination, and formal invariant conservation.",
            "coherence": "Rigorous distributed systems logic following Chandy-Lamport (1985).",
            "relevance": "Strict focus on snapshot algorithm mechanics."
        },
        constraints_and_assumptions="Assume reliable FIFO point-to-point communication channels and non-faulty nodes.",
        complexity_rationale="High complexity (Level 3): Advanced distributed systems algorithm requiring concurrent marker propagation tracing and channel state recording.",
        human_verification_flag=False,
    ))

    tasks.append(create_task(
        task_index=45,
        domain="Technical Reasoning",
        complexity_level=3,
        protocol_split="HELD_OUT",
        title="Zero-Knowledge Range Proof Soundness and Rank-1 Constraint System Verification",
        prompt="Construct and verify a Rank-1 Constraint System (R1CS) representing an arithmetic range proof verifying that a private witness integer $x$ satisfies $0 \\le x < 8$ (i.e. $x \\in [0, 7]$) without revealing $x$. Decompose the constraint into binary bit-decomposition gates, express the constraints in standard matrix form $A w \\circ B w = C w$, and prove why the absence of boolean enforcement constraints ($b_i (1 - b_i) = 0$) completely destroys proof soundness.",
        input_material=(
            "Witness vector format: w = [1, x, b0, b1, b2]^T\n"
            "Target: Prove x is a 3-bit unsigned integer.\n"
            "Target bounds: x = b0 * 1 + b1 * 2 + b2 * 4, where b0, b1, b2 in {0, 1}."
        ),
        expected_output_format="Markdown document with sections: '### Arithmetic Bit Decomposition', '### R1CS Matrix Formulations', and '### Soundness Vulnerability Analysis'.",
        reference_answer=(
            "### Arithmetic Bit Decomposition\n"
            "To prove $0 \\le x < 8$ over a large prime finite field $\\mathbb{F}_p$, we decompose $x$ into its 3 binary digits:\n"
            "$x = b_0 \\cdot 2^0 + b_1 \\cdot 2^1 + b_2 \\cdot 2^2 = b_0 + 2 b_1 + 4 b_2$.\n"
            "For this decomposition to be valid and sound, each variable $b_i$ must be strictly boolean: $b_i \\in \\{0, 1\\}$. In arithmetic fields, this condition is enforced by the quadratic constraint:\n"
            "$b_i \\cdot (1 - b_i) = 0 \\iff b_i - b_i^2 = 0$.\n\n"
            "### R1CS Matrix Formulations\n"
            "The witness vector is $w = [1, x, b_0, b_1, b_2]^T$.\n"
            "We construct 4 R1CS constraints of the form $(A_k \\cdot w) \\times (B_k \\cdot w) = (C_k \\cdot w)$:\n"
            "1. Constraint 1 (Boolean check for $b_0$):\n"
            "   - $A_1 = [0, 0, 1, 0, 0] \\implies b_0$\n"
            "   - $B_1 = [1, 0, -1, 0, 0] \\implies 1 - b_0$\n"
            "   - $C_1 = [0, 0, 0, 0, 0] \\implies 0$\n"
            "2. Constraint 2 (Boolean check for $b_1$):\n"
            "   - $A_2 = [0, 0, 0, 1, 0] \\implies b_1$\n"
            "   - $B_2 = [1, 0, 0, -1, 0] \\implies 1 - b_1$\n"
            "   - $C_2 = [0, 0, 0, 0, 0] \\implies 0$\n"
            "3. Constraint 3 (Boolean check for $b_2$):\n"
            "   - $A_3 = [0, 0, 0, 0, 1] \\implies b_2$\n"
            "   - $B_3 = [1, 0, 0, 0, -1] \\implies 1 - b_2$\n"
            "   - $C_3 = [0, 0, 0, 0, 0] \\implies 0$\n"
            "4. Constraint 4 (Linear decomposition check):\n"
            "   - $A_4 = [0, 0, 1, 2, 4] \\implies b_0 + 2 b_1 + 4 b_2$\n"
            "   - $B_4 = [1, 0, 0, 0, 0] \\implies 1$\n"
            "   - $C_4 = [0, 1, 0, 0, 0] \\implies x$\n\n"
            "### Soundness Vulnerability Analysis\n"
            "If the prover omits the boolean enforcement constraints $b_i (1 - b_i) = 0$:\n"
            "The only active constraint is $b_0 + 2 b_1 + 4 b_2 = x$. A malicious prover wanting to prove that an out-of-range value (e.g., $x = 100$) is in $[0, 7]$ can set:\n"
            "$b_0 = 100, b_1 = 0, b_2 = 0$.\n"
            r"Then $100 + 0 + 0 = 100$, perfectly satisfying Constraint 4! The verifier would accept the proof, completely destroying soundness. Enforcing quadratic constraints $b_i (1 - b_i) = 0$ restricts variables to $\{0, 1\}$, bounding $x$ to $\sum_{i=0}^2 2^i = 7$."
        ),
        deterministic_constraints={
            "required_sections": ["### Arithmetic Bit Decomposition", "### R1CS Matrix Formulations", "### Soundness Vulnerability Analysis"],
            "max_words": 750,
            "min_words": 200,
            "forbidden_terms": ["bulletproofs", "trusted setup"],
        },
        rubric_criteria={
            "correctness": "Accurate R1CS matrix vectors (A, B, C) for boolean gates and linear reconstruction, and mathematically precise soundness vulnerability proof.",
            "completeness": "Covers all 4 constraint vectors, vector indexing, finite field context, and counterexample.",
            "coherence": "Rigorous cryptographic proof and algebraic formulation.",
            "relevance": "Strict focus on R1CS arithmetization without general ZK fluff."
        },
        constraints_and_assumptions="Assume arithmetic over a prime field F_p where p >> 8.",
        complexity_rationale="High complexity (Level 3): Cryptographic zero-knowledge proof theory requiring arithmetization into R1CS constraint systems and formal soundness verification.",
        human_verification_flag=False,
    ))

    return tasks
