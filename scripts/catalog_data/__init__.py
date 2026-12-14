"""Catalog data module aggregating all 60 benchmark tasks across 4 domains."""

from typing import List
from scripts.catalog_data.common import BenchmarkTask
from scripts.catalog_data.domain_technical_reasoning import get_technical_reasoning_tasks
from scripts.catalog_data.domain_synthesis_summarization import get_synthesis_summarization_tasks
from scripts.catalog_data.domain_structured_extraction import get_structured_extraction_tasks
from scripts.catalog_data.domain_analysis_critique import get_analysis_critique_tasks

def get_all_benchmark_tasks() -> List[BenchmarkTask]:
    all_tasks: List[BenchmarkTask] = []
    all_tasks.extend(get_technical_reasoning_tasks())
    all_tasks.extend(get_synthesis_summarization_tasks())
    all_tasks.extend(get_structured_extraction_tasks())
    all_tasks.extend(get_analysis_critique_tasks())
    
    # Sort strictly by task_index (1 to 60)
    all_tasks.sort(key=lambda t: t.task_index)
    return all_tasks

