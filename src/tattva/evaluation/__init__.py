"""Components 4 & 5 — Evidence retriever and grounding/citation evaluator."""

from tattva.evaluation.coverage import (
    GoldenClaim,
    GoldenIdeaCoverageItem,
    GoldenKeyIdea,
    KeyIdeaCoverageEvaluator,
    KeyIdeaCoverageReport,
    VideoAnnotation,
    build_annotation_template,
    generate_annotation_templates,
)
from tattva.evaluation.evaluator import JUDGE_PROMPT_VERSION, NotesEvaluator, check_citation
from tattva.evaluation.models import (
    CitationCheckResult,
    EvaluationReport,
    EvaluationThresholds,
    EvidenceBundle,
    EvidenceItem,
    GateStatus,
    ItemEvaluation,
    JudgeItemPayload,
    gate_status,
)
from tattva.evaluation.ragas_eval import compute_ragas_faithfulness
from tattva.evaluation.retriever import EvidenceRetriever, EvidenceStore

__all__ = [
    "CitationCheckResult",
    "EvaluationReport",
    "EvaluationThresholds",
    "EvidenceBundle",
    "EvidenceItem",
    "GateStatus",
    "EvidenceRetriever",
    "EvidenceStore",
    "GoldenClaim",
    "GoldenIdeaCoverageItem",
    "GoldenKeyIdea",
    "ItemEvaluation",
    "JUDGE_PROMPT_VERSION",
    "JudgeItemPayload",
    "KeyIdeaCoverageEvaluator",
    "KeyIdeaCoverageReport",
    "NotesEvaluator",
    "VideoAnnotation",
    "build_annotation_template",
    "check_citation",
    "compute_ragas_faithfulness",
    "gate_status",
    "generate_annotation_templates",
]
