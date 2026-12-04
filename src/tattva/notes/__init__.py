"""Component 3 — Notes generator, sectioning, checkpoints, and structured note contracts."""

from tattva.notes.checkpoints import (
    DEFAULT_CHECKPOINT_DIR,
    SectionCheckpointStore,
    compute_run_fingerprint,
)
from tattva.notes.generator import GenerationStats, NotesGenerator, SectionGenerationError
from tattva.notes.models import (
    NOTE_SCHEMA_VERSION,
    AttributedClaim,
    Citation,
    KeyIdea,
    MergedNotePayload,
    NoteDraftPayload,
    ResolvedSectionItem,
    SectionNote,
    SectionNotePayload,
    StructuredNote,
)
from tattva.notes.prompts import (
    PROMPT_VERSION,
    NoteDetailLevel,
    build_final_merge_messages,
    build_generation_messages,
    build_group_merge_messages,
    build_section_messages,
    resolve_note_budget,
)
from tattva.notes.sections import (
    PassageSection,
    SectionConfig,
    estimate_tokens,
    group_passages_into_sections,
    split_section,
)

__all__ = [
    "AttributedClaim",
    "Citation",
    "DEFAULT_CHECKPOINT_DIR",
    "GenerationStats",
    "KeyIdea",
    "MergedNotePayload",
    "NOTE_SCHEMA_VERSION",
    "NoteDetailLevel",
    "NoteDraftPayload",
    "NotesGenerator",
    "PROMPT_VERSION",
    "PassageSection",
    "ResolvedSectionItem",
    "SectionCheckpointStore",
    "SectionConfig",
    "SectionGenerationError",
    "SectionNote",
    "SectionNotePayload",
    "StructuredNote",
    "build_final_merge_messages",
    "build_generation_messages",
    "build_group_merge_messages",
    "build_section_messages",
    "compute_run_fingerprint",
    "estimate_tokens",
    "group_passages_into_sections",
    "resolve_note_budget",
    "split_section",
]
