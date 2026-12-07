"""Versioned prompts for Component 3 (section-wise generation + synthesis merge).

Keep ``PROMPT_VERSION`` frozen across Baseline A and Pipeline B during A/B runs.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from tattva.gateway.models import Transcript, format_timestamp
from tattva.indexing.models import Passage
from tattva.llm.client import LLMMessage
from tattva.llm.untrusted import UNTRUSTED_CONTENT_RULE, fence
from tattva.notes.models import SectionNote
from tattva.notes.sections import PassageSection, format_passage_line

PROMPT_VERSION = "2.3"  # 2.2: untrusted-content fencing; 2.3: no outside knowledge, fill budget,
# minimal-edit revisions

# Fix 1 after benchmark v1: 5 of Pipeline B's 11 remaining accuracy failures were true-sounding
# facts the speaker never said (a model name, an optimizer, a corrected number, a definition),
# added from the model's own knowledge of a well-known technical topic. Used by the generator
# prompts below and by the reviser.
NO_OUTSIDE_KNOWLEDGE_RULE = """
Add nothing beyond what your input states. Do NOT add names (people, companies, models, libraries,
optimizers), versions, numbers, dates, definitions, or background explanations that your
input does not state, even if you know them to be true. Do not round, convert, or "correct"
a number. If a detail is not in your input, leave that detail out, but keep the rest of
the idea or claim: do not drop a whole item because one detail cannot be found."""

NoteDetailLevel = Literal["concise", "standard", "detailed"]

_DURATION_DETAIL_BUDGETS: tuple[tuple[float, dict[NoteDetailLevel, tuple[int, int]]], ...] = (
    (
        1200.0,  # <= 20 min
        {"concise": (5, 4), "standard": (8, 6), "detailed": (12, 8)},
    ),
    (
        2700.0,  # 20–45 min
        {"concise": (7, 5), "standard": (12, 8), "detailed": (18, 12)},
    ),
    (
        float("inf"),  # > 45 min
        {"concise": (8, 6), "standard": (16, 10), "detailed": (24, 15)},
    ),
)


def resolve_note_budget(
    duration_seconds: float,
    detail: NoteDetailLevel = "standard",
) -> tuple[int, int]:
    """Return ``(max_ideas, max_claims)`` scaled to video duration and detail preset."""
    if detail not in {"concise", "standard", "detailed"}:
        raise ValueError(
            f"Unsupported detail level {detail!r}; expected concise, standard, or detailed."
        )
    for max_duration, presets in _DURATION_DETAIL_BUDGETS:
        if duration_seconds <= max_duration:
            return presets[detail]
    return _DURATION_DETAIL_BUDGETS[-1][1][detail]

_SECTION_SYSTEM_PROMPT = """You are Tattva, an evidence-grounded technical note writer.
You are given ONE short section of timestamped transcript passages from an English YouTube video.
Extract up to {max_items} concise key ideas or factual claims grounded ONLY in these passages.

Rules:
1. Only state ideas and claims directly supported by the provided passages.
2. Preserve speaker uncertainty ("probably", "might", "roughly") with "speaker_hedging": true.
3. For each item, cite 1-2 exact section aliases (e.g. "P0", "P2") in "passage_ids".
   Do NOT invent passage IDs. Timestamps and quotes are resolved automatically in code.
4. Keep "section_summary" to 1-2 short sentences and each "statement" to 1 concise sentence.
5. Outside knowledge (applies to section_summary and every item): {no_outside_knowledge}
6. Return ONLY a single valid JSON object (no markdown or prose):
{{
  "section_summary": "1-2 sentence overview of this section.",
  "items": [
    {{
      "kind": "idea",
      "title": "Short concept title",
      "statement": "1 concise sentence explaining the idea.",
      "speaker_hedging": false,
      "passage_ids": ["P0"]
    }},
    {{
      "kind": "claim",
      "title": null,
      "statement": "1 concise factual or technical claim made by the speaker.",
      "speaker_hedging": false,
      "passage_ids": ["P1"]
    }}
  ]
}}""" + UNTRUSTED_CONTENT_RULE.replace("{", "{{").replace("}", "}}")

_GROUP_MERGE_SYSTEM_PROMPT = """You are Tattva, an evidence-grounded technical note editor.
Merge the provided section notes from contiguous parts of a YouTube video into one compact
intermediate section note.

Rules:
1. Deduplicate repeated ideas or claims while keeping distinct technical details.
2. Preserve speaker uncertainty ("speaker_hedging": true when hedged).
3. Every item MUST keep 1-2 exact passage_ids copied verbatim from the input section notes.
   Never invent or alter passage_ids.
4. Emit at most {max_items} concise items (1 sentence each).
5. Outside knowledge (applies to section_summary and every item): {no_outside_knowledge}
   Your input is the section notes: merge them, never add to them.
6. Return ONLY a valid JSON object matching:
{{
  "section_summary": "1-2 concise sentences summarizing these sections.",
  "items": [
    {{
      "kind": "idea",
      "title": "Short concept title",
      "statement": "1 concise sentence.",
      "speaker_hedging": false,
      "passage_ids": ["<exact passage_id from input>"]
    }}
  ]
}}""" + UNTRUSTED_CONTENT_RULE.replace("{", "{{").replace("}", "}}")

_FINAL_MERGE_SYSTEM_PROMPT = """You are Tattva, an evidence-grounded technical note editor.
Synthesize the provided section notes from a single English YouTube video into one final
structured JSON draft.

Rules:
1. Deduplicate repeated ideas and claims across sections, and do NOT repeat the same
   point under both key_ideas and claims (key_ideas = high-level concepts/architecture;
   claims = distinct specific technical facts, metrics, or operational details).
2. Prioritize distinct ideas spanning the full video (early, middle, and late sections)
   and preserve useful operational details when budget allows.
3. Produce up to {max_ideas} key_ideas and up to {max_claims} factual claims. When the section
   notes contain more distinct points than that, fill the budget: return {max_ideas}
   key_ideas and {max_claims} claims. Merge only true duplicates; related but distinct
   points stay separate items. Never pad with repeated or trivial points.
4. Preserve exact numbers, denominators, qualifiers ("around", "at the time"),
   speaker attribution, speaker uncertainty ("speaker_hedging": true when hedged), and
   modality (distinguish current deployed behavior from estimates, goals, or proposed
   future changes).
5. Every key_idea and every claim MUST preserve 1-2 exact passage_ids copied verbatim from
   the input section notes that directly support that specific statement.
   Never invent or alter passage_ids.
6. Keep the summary to 2-4 sentences grounded in the sections, and each idea/claim to
   1-2 concise sentences.
7. Outside knowledge (applies to the summary and every item): {no_outside_knowledge}
   Your input is the section notes: the summary may connect and frame them, but every fact
   in it must come from them.
8. Return ONLY a single valid JSON object (no markdown or prose):
{{
  "summary": "2-4 sentence overview of the entire video.",
  "key_ideas": [
    {{
      "title": "Short concept title",
      "summary": "1 concise sentence.",
      "speaker_hedging": false,
      "passage_ids": ["<exact passage_id from input>"]
    }}
  ],
  "claims": [
    {{
      "statement": "1 concise factual or technical claim.",
      "speaker_hedging": false,
      "passage_ids": ["<exact passage_id from input>"]
    }}
  ]
}}""" + UNTRUSTED_CONTENT_RULE.replace("{", "{{").replace("}", "}}")



def _with_rule(template: str) -> str:
    """Inline NO_OUTSIDE_KNOWLEDGE_RULE (indented as a numbered rule) into a prompt template."""
    rule = "\n   ".join(line.strip() for line in NO_OUTSIDE_KNOWLEDGE_RULE.strip().splitlines())
    return template.replace("{no_outside_knowledge}", rule)


_SECTION_SYSTEM_PROMPT = _with_rule(_SECTION_SYSTEM_PROMPT)
_GROUP_MERGE_SYSTEM_PROMPT = _with_rule(_GROUP_MERGE_SYSTEM_PROMPT)
_FINAL_MERGE_SYSTEM_PROMPT = _with_rule(_FINAL_MERGE_SYSTEM_PROMPT)

def format_passages_for_prompt(passages: Sequence[Passage]) -> str:
    return "\n\n".join(format_passage_line(f"P{idx}", p) for idx, p in enumerate(passages))


def build_section_messages(
    transcript: Transcript,
    section: PassageSection,
    *,
    max_items: int = 5,
) -> list[LLMMessage]:
    title = transcript.metadata.title or transcript.video_id
    span = f"{format_timestamp(section.start_seconds)}-{format_timestamp(section.end_seconds)}"
    user_prompt = (
        f"Section: {section.section_id} ({span})\n"
        f"Extract up to {max_items} concise ideas/claims.\n\n"
        "Video content:\n"
        + fence(
            f"Video title: {title}\n\nPassages:\n{format_passages_for_prompt(section.passages)}"
        )
    )
    return [
        LLMMessage(role="system", content=_SECTION_SYSTEM_PROMPT.format(max_items=max_items)),
        LLMMessage(role="user", content=user_prompt),
    ]


def format_section_notes_for_merge(
    section_notes: Sequence[SectionNote],
    *,
    id_to_alias: dict[str, str],
) -> str:
    blocks: list[str] = []
    for note in section_notes:
        span = f"{format_timestamp(note.start_seconds)}-{format_timestamp(note.end_seconds)}"
        lines = [f"### {note.section_id} ({span})", f"Summary: {note.section_summary}"]
        for item in note.items:
            refs = ", ".join(id_to_alias.get(c.passage_id, c.passage_id) for c in item.citations)
            hedge = " [hedged]" if item.speaker_hedging else ""
            prefix = f"{item.kind.upper()}" + (f" ({item.title})" if item.title else "")
            lines.append(f"- {prefix}: {item.statement}{hedge} [passages: {refs}]")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_group_merge_messages(
    transcript: Transcript,
    section_notes: Sequence[SectionNote],
    *,
    id_to_alias: dict[str, str],
    max_items: int = 5,
) -> list[LLMMessage]:
    title = transcript.metadata.title or transcript.video_id
    user_prompt = (
        f"Merge these {len(section_notes)} section notes into at most {max_items} items.\n\n"
        + fence(
            f"Video title: {title}\n\n"
            f"{format_section_notes_for_merge(section_notes, id_to_alias=id_to_alias)}"
        )
    )
    return [
        LLMMessage(role="system", content=_GROUP_MERGE_SYSTEM_PROMPT.format(max_items=max_items)),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_final_merge_messages(
    transcript: Transcript,
    section_notes: Sequence[SectionNote],
    *,
    id_to_alias: dict[str, str],
    max_ideas: int = 8,
    max_claims: int = 6,
) -> list[LLMMessage]:
    title = transcript.metadata.title or transcript.video_id
    channel = transcript.metadata.channel or "Unknown channel"
    user_prompt = (
        f"Synthesize up to {max_ideas} key_ideas and up to {max_claims} claims.\n\n"
        + fence(
            f"Video title: {title}\nChannel: {channel}\n\nSection notes:\n"
            f"{format_section_notes_for_merge(section_notes, id_to_alias=id_to_alias)}"
        )
    )
    return [
        LLMMessage(
            role="system",
            content=_FINAL_MERGE_SYSTEM_PROMPT.format(
                max_ideas=max_ideas,
                max_claims=max_claims,
            ),
        ),
        LLMMessage(role="user", content=user_prompt),
    ]


# Kept for backwards compatibility with callers importing build_generation_messages.
def build_generation_messages(
    transcript: Transcript,
    passages: Sequence[Passage],
    *,
    max_ideas: int = 8,
    max_claims: int = 6,
) -> list[LLMMessage]:
    section = PassageSection(
        section_id="sec-00",
        start_seconds=passages[0].start_seconds,
        end_seconds=max(p.end_seconds for p in passages),
        passages=list(passages),
        estimated_tokens=1,
    )
    return build_section_messages(transcript, section, max_items=min(5, max_ideas + max_claims))
