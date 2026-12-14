"""Build and serialize the canonical AETHER 60-Task Benchmark Catalog.

Outputs:
1. metadata/benchmark_catalog_v1.0.json
2. docs/26_PHASE_5_BENCHMARK_TASK_CATALOG.md
"""

import json
import os
import sys

# Ensure repository root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from datetime import datetime, timezone
from scripts.catalog_data import get_all_benchmark_tasks

def build_catalog():
    tasks = get_all_benchmark_tasks()
    assert len(tasks) == 60, f"Expected 60 tasks, got {len(tasks)}"
    
    # Verify index sequence 1..60
    for idx, task in enumerate(tasks, start=1):
        assert task.task_index == idx, f"Task index mismatch at {idx}: got {task.task_index}"
        assert task.task_key == f"AETHER-TASK-{idx:03d}"
        if idx <= 40:
            assert task.protocol_split == "CALIBRATION"
        else:
            assert task.protocol_split == "HELD_OUT"

    # Compile Catalog Metadata
    cal_count = sum(1 for t in tasks if t.protocol_split == "CALIBRATION")
    held_count = sum(1 for t in tasks if t.protocol_split == "HELD_OUT")
    
    catalog_dict = {
        "metadata": {
            "catalog_version": "1.0",
            "framework": "AETHER",
            "full_title": "Adaptive Evaluation and Teaming through Historical Evidence and Reasoning",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_tasks": len(tasks),
            "calibration_tasks": cal_count,
            "held_out_tasks": held_count,
            "domains": [
                "Technical Reasoning",
                "Synthesis & Summarization",
                "Structured Extraction",
                "Analysis & Critique",
            ],
            "complexity_tiers": {
                "1": "Low",
                "2": "Moderate",
                "3": "High",
            },
            "allocation_rule": "5 tasks per domain-complexity cell across 12 cells (40 Calibration, 20 Held-Out)",
            "experimental_conditions": ["Group A (Control: Static Triad)", "Group B (Uninformed Adaptive: Heuristic Selection)", "Group C (AETHER: History-Informed Adaptive Selection)"],
            "technical_repetitions": 3,
            "total_scheduled_runs": 540,
        },
        "tasks": [task.model_dump() for task in tasks],
    }

    # Write JSON Artifact
    os.makedirs("metadata", exist_ok=True)
    json_path = os.path.join("metadata", "benchmark_catalog_v1.0.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(catalog_dict, f, indent=2, ensure_ascii=False)
    print(f"Successfully generated JSON catalog: {json_path} ({os.path.getsize(json_path)} bytes)")

    # Build Markdown Artifact
    md_lines = []
    md_lines.append("# AETHER — Phase 5 Benchmark Task Catalog (v1.0)")
    md_lines.append("")
    md_lines.append("> **Status:** Canonical Research Benchmark Specification  ")
    md_lines.append(f"> **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}  ")
    md_lines.append("> **Tasks:** 60 Authentic Tasks (40 Calibration, 20 Held-Out) across 12 Cells  ")
    md_lines.append("> **Experimental Execution:** 3 Conditions × 3 Repetitions = 540 Scheduled Runs  ")
    md_lines.append("")
    md_lines.append("---")
    md_lines.append("")
    md_lines.append("## 1. Executive Summary & Design Invariants")
    md_lines.append("")
    md_lines.append("This document establishes the canonical task catalog for empirical evaluation in the AETHER framework.")
    md_lines.append("Every task is self-contained, reproducible, independently answerable, and evaluated across all three experimental conditions (Group A, Group B, Group C) under identical temperature (0.2) and prompt settings.")
    md_lines.append("")
    md_lines.append("### Key Invariants:")
    md_lines.append("1. **Fixed Task Count ($N=60$):** Exactly 15 tasks per domain across 4 domains; exactly 20 tasks per complexity tier across 3 tiers.")
    md_lines.append("2. **Balanced Cell Topology:** Exactly 5 tasks per domain-complexity cell ($4 \\times 3 = 12$ cells).")
    md_lines.append("3. **Protocol Split Partition:** Indices 1–40 are strictly assigned to `CALIBRATION` ($N_{cal}=40$); indices 41–60 are strictly assigned to `HELD_OUT` ($N_{held}=20$).")
    md_lines.append("4. **Historical Memory Isolation:** Performance feedback and memory updates from `HELD_OUT` tasks are strictly quarantined to prevent data leakage during calibration.")
    md_lines.append("")
    md_lines.append("---")
    md_lines.append("")
    md_lines.append("## 2. Cell Topology & Protocol Split Matrix")
    md_lines.append("")
    md_lines.append("| Domain | Complexity Tier | Calibration Tasks | Held-Out Tasks | Cell Total | Task Key Indices |")
    md_lines.append("|---|---|---|---|---|---|")
    md_lines.append("| **Technical Reasoning** | Low (Level 1) | 4 | 1 | 5 | Tasks 001–004 (Cal), 041 (Held) |")
    md_lines.append("| **Technical Reasoning** | Moderate (Level 2) | 3 | 2 | 5 | Tasks 005–007 (Cal), 042–043 (Held) |")
    md_lines.append("| **Technical Reasoning** | High (Level 3) | 3 | 2 | 5 | Tasks 008–010 (Cal), 044–045 (Held) |")
    md_lines.append("| **Synthesis & Summarization** | Low (Level 1) | 3 | 2 | 5 | Tasks 011–013 (Cal), 046–047 (Held) |")
    md_lines.append("| **Synthesis & Summarization** | Moderate (Level 2) | 4 | 1 | 5 | Tasks 014–017 (Cal), 048 (Held) |")
    md_lines.append("| **Synthesis & Summarization** | High (Level 3) | 3 | 2 | 5 | Tasks 018–020 (Cal), 049–050 (Held) |")
    md_lines.append("| **Structured Extraction** | Low (Level 1) | 3 | 2 | 5 | Tasks 021–023 (Cal), 051–052 (Held) |")
    md_lines.append("| **Structured Extraction** | Moderate (Level 2) | 3 | 2 | 5 | Tasks 024–026 (Cal), 053–054 (Held) |")
    md_lines.append("| **Structured Extraction** | High (Level 3) | 4 | 1 | 5 | Tasks 027–030 (Cal), 055 (Held) |")
    md_lines.append("| **Analysis & Critique** | Low (Level 1) | 3 | 2 | 5 | Tasks 031–033 (Cal), 056–057 (Held) |")
    md_lines.append("| **Analysis & Critique** | Moderate (Level 2) | 4 | 1 | 5 | Tasks 034–037 (Cal), 058 (Held) |")
    md_lines.append("| **Analysis & Critique** | High (Level 3) | 3 | 2 | 5 | Tasks 038–040 (Cal), 059–060 (Held) |")
    md_lines.append("| **TOTALS** | — | **40** | **20** | **60** | **Tasks 001–060** |")
    md_lines.append("")
    md_lines.append("### Marginal Complexity Distribution:")
    md_lines.append("- **Low Complexity (Level 1):** 13 Calibration + 7 Held-Out = 20 Tasks")
    md_lines.append("- **Moderate Complexity (Level 2):** 14 Calibration + 6 Held-Out = 20 Tasks")
    md_lines.append("- **High Complexity (Level 3):** 13 Calibration + 7 Held-Out = 20 Tasks")
    md_lines.append("- **Total:** 40 Calibration + 20 Held-Out = 60 Tasks")
    md_lines.append("")
    md_lines.append("---")
    md_lines.append("")
    md_lines.append("## 3. Comprehensive Task Catalog Specifications")
    md_lines.append("")

    for task in tasks:
        md_lines.append(f"### {task.task_key}: {task.title}")
        md_lines.append("")
        md_lines.append(f"- **Task ID (UUID):** `{task.task_id}`")
        md_lines.append(f"- **Domain / Category:** {task.domain}")
        md_lines.append(f"- **Complexity Tier:** Level {task.complexity_level} ({'Low' if task.complexity_level==1 else 'Moderate' if task.complexity_level==2 else 'High'})")
        md_lines.append(f"- **Protocol Split:** `{task.protocol_split}`")
        md_lines.append(f"- **Human Verification Required:** `{'Yes (Qualitative/Subjective)' if task.human_verification_flag else 'No (Closed/Deterministic)'}`")
        md_lines.append("")
        md_lines.append(f"**Complexity Rationale:**  \n{task.complexity_rationale}")
        md_lines.append("")
        md_lines.append(f"**Prompt:**  \n{task.prompt}")
        md_lines.append("")
        if task.input_material:
            md_lines.append(f"**Input Material / Context:**  \n{task.input_material}")
            md_lines.append("")
        md_lines.append(f"**Expected Output Format:**  \n{task.expected_output_format}")
        md_lines.append("")
        md_lines.append(f"**Reference Ground Truth / Canonical Answer:**  \n{task.reference_answer}")
        md_lines.append("")
        md_lines.append("**Deterministic Programmatic Constraints:**")
        md_lines.append("```json")
        md_lines.append(json.dumps(task.deterministic_constraints, indent=2))
        md_lines.append("```")
        md_lines.append("")
        md_lines.append("**Rubric Evaluation Criteria (M-01):**")
        md_lines.append(f"- **Correctness:** {task.rubric_criteria['correctness']}")
        md_lines.append(f"- **Completeness:** {task.rubric_criteria['completeness']}")
        md_lines.append(f"- **Coherence:** {task.rubric_criteria['coherence']}")
        md_lines.append(f"- **Relevance:** {task.rubric_criteria['relevance']}")
        md_lines.append("")
        md_lines.append(f"**Constraints and Prohibited Assumptions:**  \n{task.constraints_and_assumptions}")
        md_lines.append("")
        md_lines.append("---")
        md_lines.append("")

    docs_path = os.path.join("docs", "26_PHASE_5_BENCHMARK_TASK_CATALOG.md")
    with open(docs_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    print(f"Successfully generated Markdown catalog review: {docs_path} ({os.path.getsize(docs_path)} bytes)")

if __name__ == "__main__":
    build_catalog()
