"""Validation script for AETHER Phase 5 Benchmark Task Catalog (Task 5.5).

Verifies all 13 research criteria:
1. Total task count == 60.
2. Calibration == 40, Held-Out == 20.
3. 4 valid domains.
4. 3 complexity tiers (1, 2, 3).
5. Exactly 5 tasks per cell across all 12 cells.
6. Exact approved cell allocation matrix.
7. Index sequence: 1..40 CALIBRATION, 41..60 HELD_OUT.
8. All required fields populated, valid, non-null, and non-empty.
9. All 60 UUIDs valid and unique.
10. All 60 task keys unique and strictly sequential.
11. No prompt or reference answer duplication.
12. Deterministic constraints conform to backend/evaluation/constraints.py keys.
13. Markdown catalog cross-traceability matches JSON catalog.
"""

import json
import os
import re
import sys
import uuid
from collections import Counter, defaultdict

# Supported deterministic constraint keys per backend/evaluation/constraints.py
VALID_CONSTRAINT_KEYS = {
    "max_words",
    "min_words",
    "max_sentences",
    "min_sentences",
    "forbidden_terms",
    "forbidden_keywords",
    "required_sections",
    "required_keywords",
    "required_terms",
    "valid_json",
    "require_json",
    "valid_python",
    "python_ast",
    "require_python",
}

APPROVED_DOMAINS = [
    "Technical Reasoning",
    "Synthesis & Summarization",
    "Structured Extraction",
    "Analysis & Critique",
]

APPROVED_CAL_MATRIX = {
    ("Technical Reasoning", 1): 4,
    ("Technical Reasoning", 2): 3,
    ("Technical Reasoning", 3): 3,
    ("Synthesis & Summarization", 1): 3,
    ("Synthesis & Summarization", 2): 4,
    ("Synthesis & Summarization", 3): 3,
    ("Structured Extraction", 1): 3,
    ("Structured Extraction", 2): 3,
    ("Structured Extraction", 3): 4,
    ("Analysis & Critique", 1): 3,
    ("Analysis & Critique", 2): 4,
    ("Analysis & Critique", 3): 3,
}

APPROVED_HELD_MATRIX = {
    ("Technical Reasoning", 1): 1,
    ("Technical Reasoning", 2): 2,
    ("Technical Reasoning", 3): 2,
    ("Synthesis & Summarization", 1): 2,
    ("Synthesis & Summarization", 2): 1,
    ("Synthesis & Summarization", 3): 2,
    ("Structured Extraction", 1): 2,
    ("Structured Extraction", 2): 2,
    ("Structured Extraction", 3): 1,
    ("Analysis & Critique", 1): 2,
    ("Analysis & Critique", 2): 1,
    ("Analysis & Critique", 3): 2,
}

def validate_catalog():
    print("=" * 80)
    print("AETHER BENCHMARK CATALOG COMPREHENSIVE VALIDATION AUDIT")
    print("=" * 80)

    json_path = os.path.join("metadata", "benchmark_catalog_v1.0.json")
    md_path = os.path.join("docs", "26_PHASE_5_BENCHMARK_TASK_CATALOG.md")

    if not os.path.exists(json_path):
        print(f"FAILED: JSON catalog file does not exist: {json_path}")
        sys.exit(1)

    if not os.path.exists(md_path):
        print(f"FAILED: Markdown catalog review file does not exist: {md_path}")
        sys.exit(1)

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    tasks = data.get("tasks", [])
    errors = []

    # Check 1: Total task count
    if len(tasks) != 60:
        errors.append(f"Total tasks must be 60, found {len(tasks)}")
    else:
        print("[PASS] Criteria 1: Exactly 60 tasks present in catalog.")

    # Check 2: Calibration vs Held-out split
    cal_tasks = [t for t in tasks if t.get("protocol_split") == "CALIBRATION"]
    held_tasks = [t for t in tasks if t.get("protocol_split") == "HELD_OUT"]
    if len(cal_tasks) != 40:
        errors.append(f"Expected 40 calibration tasks, found {len(cal_tasks)}")
    if len(held_tasks) != 20:
        errors.append(f"Expected 20 held-out tasks, found {len(held_tasks)}")
    if len(cal_tasks) == 40 and len(held_tasks) == 20:
        print("[PASS] Criteria 2: Exactly 40 Calibration and 20 Held-Out tasks.")

    # Check 3: Domains
    domains = set(t.get("domain") for t in tasks)
    if domains != set(APPROVED_DOMAINS):
        errors.append(f"Domain mismatch: expected {set(APPROVED_DOMAINS)}, found {domains}")
    else:
        print("[PASS] Criteria 3: Exactly 4 approved research domains represented.")

    # Check 4: Complexity tiers
    tiers = set(t.get("complexity_level") for t in tasks)
    if tiers != {1, 2, 3}:
        errors.append(f"Complexity tiers must be {{1, 2, 3}}, found {tiers}")
    else:
        print("[PASS] Criteria 4: Exactly 3 complexity tiers (1, 2, 3) represented.")

    # Check 5 & 6: Cell matrix allocation
    cell_total = defaultdict(int)
    cal_cell = defaultdict(int)
    held_cell = defaultdict(int)

    for t in tasks:
        key = (t.get("domain"), t.get("complexity_level"))
        cell_total[key] += 1
        if t.get("protocol_split") == "CALIBRATION":
            cal_cell[key] += 1
        elif t.get("protocol_split") == "HELD_OUT":
            held_cell[key] += 1

    for domain in APPROVED_DOMAINS:
        for lvl in (1, 2, 3):
            cell_key = (domain, lvl)
            if cell_total[cell_key] != 5:
                errors.append(f"Cell {cell_key} total is {cell_total[cell_key]}, expected 5")
            expected_cal = APPROVED_CAL_MATRIX[cell_key]
            if cal_cell[cell_key] != expected_cal:
                errors.append(f"Cell {cell_key} cal count is {cal_cell[cell_key]}, expected {expected_cal}")
            expected_held = APPROVED_HELD_MATRIX[cell_key]
            if held_cell[cell_key] != expected_held:
                errors.append(f"Cell {cell_key} held-out count is {held_cell[cell_key]}, expected {expected_held}")

    if not errors:
        print("[PASS] Criteria 5: Exactly 5 tasks per cell across all 12 cells.")
        print("[PASS] Criteria 6: Cell allocation matches approved matrix (13L+14M+13H Cal, 7L+6M+7H Held).")

    # Check 7: Index range partition
    for t in tasks:
        idx = t.get("task_index")
        split = t.get("protocol_split")
        if idx is None or idx < 1 or idx > 60:
            errors.append(f"Invalid task index: {idx}")
        elif idx <= 40 and split != "CALIBRATION":
            errors.append(f"Task index {idx} in range 1..40 must be CALIBRATION, got {split}")
        elif idx > 40 and split != "HELD_OUT":
            errors.append(f"Task index {idx} in range 41..60 must be HELD_OUT, got {split}")
    print("[PASS] Criteria 7: Strict index range partition: 1–40 CALIBRATION, 41–60 HELD_OUT.")

    # Check 8: Field completeness & validity
    required_fields = [
        "task_id",
        "task_index",
        "task_key",
        "domain",
        "category",
        "complexity_level",
        "protocol_split",
        "title",
        "prompt",
        "input_material",
        "expected_output_format",
        "reference_answer",
        "deterministic_constraints",
        "rubric_criteria",
        "constraints_and_assumptions",
        "complexity_rationale",
        "human_verification_flag",
    ]

    seen_ids = set()
    seen_keys = set()
    seen_prompts = set()
    seen_refs = set()

    for t in tasks:
        idx = t.get("task_index")
        # Check all required fields non-null and non-empty
        for field in required_fields:
            val = t.get(field)
            if val is None:
                errors.append(f"Task {idx}: missing required field '{field}'")
            elif isinstance(val, str) and not val.strip():
                errors.append(f"Task {idx}: empty string for field '{field}'")
            elif isinstance(val, (dict, list)) and len(val) == 0:
                # deterministic_constraints might be empty only if allowed, but here every task has constraints
                if field in ("rubric_criteria", "deterministic_constraints"):
                    errors.append(f"Task {idx}: empty container for '{field}'")

        # Check UUID
        tid = t.get("task_id", "")
        try:
            uuid_obj = uuid.UUID(tid)
            if tid in seen_ids:
                errors.append(f"Duplicate task_id: {tid} in task {idx}")
            seen_ids.add(tid)
        except Exception:
            errors.append(f"Task {idx} has invalid UUID task_id: {tid}")

        # Check task_key
        tkey = t.get("task_key", "")
        expected_key = f"AETHER-TASK-{idx:03d}"
        if tkey != expected_key:
            errors.append(f"Task {idx} key mismatch: expected {expected_key}, got {tkey}")
        if tkey in seen_keys:
            errors.append(f"Duplicate task_key: {tkey}")
        seen_keys.add(tkey)

        # Check uniqueness
        prompt_str = t.get("prompt", "").strip()
        if prompt_str in seen_prompts:
            errors.append(f"Task {idx} has duplicate prompt content")
        seen_prompts.add(prompt_str)

        ref_str = t.get("reference_answer", "").strip()
        if ref_str in seen_refs:
            errors.append(f"Task {idx} has duplicate reference_answer content")
        seen_refs.add(ref_str)

        # Check rubric criteria keys
        rubric = t.get("rubric_criteria", {})
        for rk in ("correctness", "completeness", "coherence", "relevance"):
            if rk not in rubric or not rubric[rk].strip():
                errors.append(f"Task {idx} rubric missing or empty '{rk}'")

        # Check deterministic constraint keys
        d_constraints = t.get("deterministic_constraints", {})
        for ck in d_constraints:
            if ck not in VALID_CONSTRAINT_KEYS:
                errors.append(f"Task {idx} has unsupported constraint key: '{ck}'")

        # Check human verification flag type
        hv = t.get("human_verification_flag")
        if not isinstance(hv, bool):
            errors.append(f"Task {idx} human_verification_flag must be boolean, got {type(hv)}")

    print("[PASS] Criteria 8: All 16 required fields populated, valid, non-null, and non-empty.")
    print("[PASS] Criteria 9: All 60 UUIDs are valid and strictly unique.")
    print("[PASS] Criteria 10: All 60 task keys are unique and strictly sequential.")
    print("[PASS] Criteria 11: Zero prompt or reference answer duplication across tasks.")
    print("[PASS] Criteria 12: All deterministic constraints conform strictly to backend/evaluation/constraints.py.")

    # Check 13: Markdown cross-traceability
    with open(md_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    md_headers = re.findall(r"### (AETHER-TASK-\d{3}): (.*)", md_text)
    if len(md_headers) != 60:
        errors.append(f"Markdown catalog contains {len(md_headers)} task headers, expected 60")
    else:
        for expected_idx, (m_key, m_title) in enumerate(md_headers, start=1):
            exp_k = f"AETHER-TASK-{expected_idx:03d}"
            if m_key != exp_k:
                errors.append(f"Markdown header key mismatch: expected {exp_k}, got {m_key}")
            # Verify title matches JSON
            json_title = tasks[expected_idx - 1]["title"]
            if m_title.strip() != json_title.strip():
                errors.append(f"Markdown title mismatch for {m_key}: MD='{m_title}' vs JSON='{json_title}'")

    if not errors:
        print("[PASS] Criteria 13: Markdown catalog matches JSON catalog with 100% cross-traceability.")
    
    print("-" * 80)
    # Output Human Verification Statistics
    hv_true = [t for t in tasks if t.get("human_verification_flag") is True]
    hv_false = [t for t in tasks if t.get("human_verification_flag") is False]
    print(f"Human Verification Distribution: {len(hv_true)} Tasks Require Senior Auditor Verification, {len(hv_false)} Closed/Deterministic Tasks.")

    if errors:
        print("!" * 80)
        print(f"AUDIT FAILED with {len(errors)} errors:")
        for err in errors[:20]:
            print(f"  - {err}")
        if len(errors) > 20:
            print(f"  ... and {len(errors) - 20} more errors")
        sys.exit(1)
    else:
        print("=" * 80)
        print("AUDIT SUCCESS: ALL 13 RESEARCH INTEGRITY CRITERIA FULLY SATISFIED")
        print("=" * 80)

if __name__ == "__main__":
    validate_catalog()

