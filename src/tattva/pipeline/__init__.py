"""Component 6 & A/B Framework — LangGraph pipeline, bounded reviser, and benchmark runner."""

from tattva.pipeline.benchmark import (
    ABComparisonReport,
    compare_evaluations,
    render_ab_summary_markdown,
    run_ab_comparison,
)
from tattva.pipeline.graph import (
    DEFAULT_LANGGRAPH_DB,
    TattvaPipeline,
    build_tattva_graph,
    create_sqlite_checkpointer,
    flag_uncertain_items,
)
from tattva.pipeline.reviser import NoteReviser, RevisedItemPayload
from tattva.pipeline.state import TattvaState

__all__ = [
    "ABComparisonReport",
    "DEFAULT_LANGGRAPH_DB",
    "NoteReviser",
    "RevisedItemPayload",
    "TattvaPipeline",
    "TattvaState",
    "build_tattva_graph",
    "compare_evaluations",
    "create_sqlite_checkpointer",
    "flag_uncertain_items",
    "render_ab_summary_markdown",
    "run_ab_comparison",
]
