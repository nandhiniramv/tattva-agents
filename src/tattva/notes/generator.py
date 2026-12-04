"""Component 3 — Section-wise, checkpointed notes generator (Baseline A draft)."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Sequence

from pydantic import BaseModel

from tattva.gateway.models import Transcript, format_timestamp
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.indexing.passages import PassageIndexer
from tattva.llm.client import (
    LLMClient,
    LLMError,
    LLMMessage,
    LLMTimeoutError,
    LLMTruncatedError,
)
from tattva.notes.checkpoints import (
    DEFAULT_CHECKPOINT_DIR,
    SectionCheckpointStore,
    compute_run_fingerprint,
)
from tattva.notes.models import (
    AttributedClaim,
    Citation,
    KeyIdea,
    MergedNotePayload,
    ResolvedSectionItem,
    SectionNote,
    SectionNotePayload,
    StructuredNote,
)
from tattva.notes.prompts import (
    PROMPT_VERSION,
    NoteDetailLevel,
    build_final_merge_messages,
    build_group_merge_messages,
    build_section_messages,
    format_section_notes_for_merge,
    resolve_note_budget,
)
from tattva.notes.sections import (
    PassageSection,
    SectionConfig,
    estimate_tokens,
    group_passages_into_sections,
    split_section,
)
from tattva.observability import traceable

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[a-z0-9]+")
_DEFAULT_CHECKPOINT: object = object()


class SectionGenerationError(LLMError):
    """Raised when a section fails after exhausting retries/splits."""

    def __init__(
        self,
        *,
        section_id: str,
        start_seconds: float,
        end_seconds: float,
        reason: str,
    ):
        span = f"{format_timestamp(start_seconds)}-{format_timestamp(end_seconds)}"
        super().__init__(
            f"Section {section_id} ({span}) failed: {reason}. "
            "Completed section checkpoints have been preserved for rerun."
        )
        self.section_id = section_id
        self.start_seconds = start_seconds
        self.end_seconds = end_seconds
        self.reason = reason


class GenerationStats(BaseModel):
    """Runtime stats from the most recent ``NotesGenerator.generate`` call."""

    passage_count: int
    section_count: int
    reused_sections: int
    split_count: int
    merge_rounds: int
    elapsed_seconds: float
    checkpoint_fingerprint: str


def _extract_exact_quote(passage_text: str, statement: str, *, max_chars: int = 140) -> str:
    """Return an exact verbatim substring from ``passage_text`` best matching ``statement``."""
    text = passage_text.strip()
    if len(text) <= max_chars:
        return text

    stmt_words = set(_WORD_RE.findall(statement.lower()))
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    best = sentences[0] if sentences else text
    best_score = -1
    for sent in sentences:
        score = len(stmt_words & set(_WORD_RE.findall(sent.lower())))
        if score > best_score:
            best_score = score
            best = sent

    if len(best) <= max_chars:
        return best
    # Trim cleanly on a word boundary while remaining a verbatim substring of passage_text.
    cut = best[:max_chars].rsplit(" ", 1)[0].strip()
    return cut or best[:max_chars]


def _citation_from_passage(passage: Passage, statement: str) -> Citation:
    return Citation(
        passage_id=passage.id,
        start_seconds=round(passage.start_seconds, 3),
        end_seconds=round(max(passage.start_seconds, passage.end_seconds), 3),
        timestamp_url=timestamp_url(passage.video_id, passage.start_seconds),
        quote=_extract_exact_quote(passage.text, statement),
    )


def _resolve_ids_strict(
    raw_ids: Sequence[str],
    *,
    alias_map: dict[str, Passage],
    id_map: dict[str, Passage],
    statement: str,
    scope_label: str,
) -> list[Citation]:
    citations: list[Citation] = []
    seen_ids: set[str] = set()
    invalid: list[str] = []
    for raw in raw_ids:
        key = raw.strip()
        passage = alias_map.get(key.upper()) or id_map.get(key)
        if passage is None:
            invalid.append(raw)
            continue
        if passage.id not in seen_ids:
            seen_ids.add(passage.id)
            citations.append(_citation_from_passage(passage, statement))
    if invalid:
        raise ValueError(
            f"Cited passage ID(s) {invalid!r} do not belong to {scope_label}"
        )
    if not citations:
        raise ValueError(f"No valid passage IDs cited in {scope_label}")
    return citations


def _dedupe_key(text: str) -> str:
    return " ".join(_WORD_RE.findall(text.lower()))


def _is_near_duplicate(
    candidate: str,
    existing_keys: Sequence[str],
    *,
    threshold: float = 0.75,
) -> bool:
    cand_tokens = set(_WORD_RE.findall(candidate.lower()))
    if not cand_tokens:
        return False
    for existing in existing_keys:
        ex_tokens = set(existing.split())
        if not ex_tokens:
            continue
        overlap = len(cand_tokens & ex_tokens) / min(len(cand_tokens), len(ex_tokens))
        if overlap >= threshold:
            return True
    return False


class NotesGenerator:
    """Generate a validated ``StructuredNote`` via section-wise Ollama calls + synthesis merge."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        indexer: PassageIndexer | None = None,
        section_config: SectionConfig | None = None,
        checkpoint_store: SectionCheckpointStore | None | object = _DEFAULT_CHECKPOINT,
        default_detail: NoteDetailLevel = "standard",
    ):
        self.llm_client = llm_client
        self.indexer = indexer or PassageIndexer()
        self.section_config = section_config or SectionConfig()
        self.default_detail: NoteDetailLevel = default_detail
        if checkpoint_store is _DEFAULT_CHECKPOINT:
            ckpt_dir = os.getenv("TATTVA_CHECKPOINT_DIR", DEFAULT_CHECKPOINT_DIR)
            self.checkpoint_store: SectionCheckpointStore | None = (
                SectionCheckpointStore(ckpt_dir) if ckpt_dir else None
            )
        else:
            self.checkpoint_store = checkpoint_store  # type: ignore[assignment]
        self.last_run_stats: GenerationStats | None = None

    @traceable(name="notes.generate", run_type="chain")
    def generate(
        self,
        transcript: Transcript,
        passages: Sequence[Passage] | None = None,
        *,
        detail: NoteDetailLevel | None = None,
        max_ideas: int | None = None,
        max_claims: int | None = None,
        temperature: float = 0.0,
        refresh_checkpoints: bool = False,
    ) -> StructuredNote:
        t0 = time.monotonic()
        budget_ideas, budget_claims = resolve_note_budget(
            transcript.duration_seconds,
            detail=detail or self.default_detail,
        )
        resolved_max_ideas = budget_ideas if max_ideas is None else max_ideas
        resolved_max_claims = budget_claims if max_claims is None else max_claims
        resolved_passages = (
            sorted(passages, key=lambda p: (p.start_seconds, p.segment_start_index, p.id))
            if passages is not None
            else self.indexer.build(transcript)
        )
        if not resolved_passages:
            raise ValueError(f"No indexable passages produced for video {transcript.video_id!r}")

        sections = group_passages_into_sections(resolved_passages, self.section_config)
        fingerprint = compute_run_fingerprint(
            video_id=transcript.video_id,
            transcript_sha256=transcript.content_sha256,
            model_name=self.llm_client.model,
            prompt_version=PROMPT_VERSION,
            config=self.section_config,
        )

        counters = {"reused": 0, "splits": 0, "merge_rounds": 0}
        section_notes: list[SectionNote] = []
        for section in sections:
            produced = self._generate_section_with_recovery(
                transcript,
                section,
                fingerprint=fingerprint,
                depth=0,
                temperature=temperature,
                refresh=refresh_checkpoints,
                counters=counters,
            )
            section_notes.extend(produced)

        note = self._merge_into_draft(
            transcript,
            resolved_passages,
            section_notes,
            max_ideas=resolved_max_ideas,
            max_claims=resolved_max_claims,
            temperature=temperature,
            counters=counters,
        )

        self.last_run_stats = GenerationStats(
            passage_count=len(resolved_passages),
            section_count=len(sections),
            reused_sections=counters["reused"],
            split_count=counters["splits"],
            merge_rounds=counters["merge_rounds"],
            elapsed_seconds=round(time.monotonic() - t0, 2),
            checkpoint_fingerprint=fingerprint,
        )
        return note

    # -------------------------------------------------------- section generation
    def _generate_section_with_recovery(
        self,
        transcript: Transcript,
        section: PassageSection,
        *,
        fingerprint: str,
        depth: int,
        temperature: float,
        refresh: bool,
        counters: dict[str, int],
    ) -> list[SectionNote]:
        expected_ids = [p.id for p in section.passages]
        if self.checkpoint_store and not refresh:
            cached = self.checkpoint_store.get(
                transcript.video_id,
                fingerprint,
                section.section_id,
                expected_passage_ids=expected_ids,
            )
            if cached is not None:
                counters["reused"] += 1
                return cached

        try:
            note = self._call_and_validate_section(
                transcript, section, temperature=temperature
            )
        except (LLMTimeoutError, LLMTruncatedError) as exc:
            if depth < self.section_config.max_split_depth and len(section.passages) >= 2:
                counters["splits"] += 1
                left, right = split_section(section)
                left_notes = self._generate_section_with_recovery(
                    transcript,
                    left,
                    fingerprint=fingerprint,
                    depth=depth + 1,
                    temperature=temperature,
                    refresh=refresh,
                    counters=counters,
                )
                right_notes = self._generate_section_with_recovery(
                    transcript,
                    right,
                    fingerprint=fingerprint,
                    depth=depth + 1,
                    temperature=temperature,
                    refresh=refresh,
                    counters=counters,
                )
                combined = [*left_notes, *right_notes]
                if self.checkpoint_store:
                    self.checkpoint_store.put(
                        transcript.video_id,
                        fingerprint,
                        section.section_id,
                        passage_ids=expected_ids,
                        notes=combined,
                    )
                return combined
            raise SectionGenerationError(
                section_id=section.section_id,
                start_seconds=section.start_seconds,
                end_seconds=section.end_seconds,
                reason=str(exc),
            ) from exc
        except (LLMError, ValueError) as exc:
            raise SectionGenerationError(
                section_id=section.section_id,
                start_seconds=section.start_seconds,
                end_seconds=section.end_seconds,
                reason=str(exc),
            ) from exc

        result = [note]
        if self.checkpoint_store:
            self.checkpoint_store.put(
                transcript.video_id,
                fingerprint,
                section.section_id,
                passage_ids=expected_ids,
                notes=result,
            )
        return result

    def _call_and_validate_section(
        self,
        transcript: Transcript,
        section: PassageSection,
        *,
        temperature: float,
    ) -> SectionNote:
        messages = build_section_messages(
            transcript,
            section,
            max_items=self.section_config.max_items_per_section,
        )
        alias_map = {f"P{idx}": p for idx, p in enumerate(section.passages)}
        id_map = {p.id: p for p in section.passages}
        valid_aliases = ", ".join(alias_map.keys())

        last_err: Exception | None = None
        for attempt in range(2):
            payload = self.llm_client.complete_structured(
                messages,
                SectionNotePayload,
                temperature=temperature,
                max_tokens=self.section_config.section_output_tokens,
            )
            try:
                resolved_items = [
                    ResolvedSectionItem(
                        kind=item.kind,
                        title=item.title.strip() if item.title else None,
                        statement=item.statement.strip(),
                        speaker_hedging=item.speaker_hedging,
                        citations=_resolve_ids_strict(
                            item.passage_ids,
                            alias_map=alias_map,
                            id_map=id_map,
                            statement=item.statement,
                            scope_label=f"section {section.section_id}",
                        ),
                    )
                    for item in payload.items
                ]
                return SectionNote(
                    section_id=section.section_id,
                    start_seconds=section.start_seconds,
                    end_seconds=section.end_seconds,
                    passage_ids=[p.id for p in section.passages],
                    section_summary=payload.section_summary.strip(),
                    items=resolved_items,
                )
            except ValueError as exc:
                last_err = exc
                if attempt >= 1:
                    break
                messages = [
                    *messages,
                    LLMMessage(role="assistant", content=payload.model_dump_json()),
                    LLMMessage(
                        role="user",
                        content=(
                            f"Invalid passage IDs: {exc}. "
                            f"Use ONLY these section aliases: {valid_aliases}. "
                            "Return ONLY valid JSON."
                        ),
                    ),
                ]
        assert last_err is not None
        raise last_err

    # -------------------------------------------------------- hierarchical merge
    def _merge_into_draft(
        self,
        transcript: Transcript,
        all_passages: Sequence[Passage],
        section_notes: Sequence[SectionNote],
        *,
        max_ideas: int,
        max_claims: int,
        temperature: float,
        counters: dict[str, int],
    ) -> StructuredNote:
        id_map = {p.id: p for p in all_passages}
        alias_map = {f"P{idx}": p for idx, p in enumerate(all_passages)}
        id_to_alias = {p.id: f"P{idx}" for idx, p in enumerate(all_passages)}

        current_notes = list(section_notes)
        budget = self.section_config.synthesis_input_tokens

        # Hierarchical group-merge if serialized section notes exceed synthesis_input_tokens.
        while (
            len(current_notes) > 1
            and estimate_tokens(
                format_section_notes_for_merge(current_notes, id_to_alias=id_to_alias)
            )
            > budget
        ):
            groups = self._partition_notes_by_budget(
                current_notes, id_to_alias=id_to_alias, budget=budget
            )
            if len(groups) == len(current_notes):
                # Each single note already exceeds budget; stop grouping and run final synthesis.
                break
            merged_groups: list[SectionNote] = []
            for g_idx, group in enumerate(groups):
                if len(group) == 1:
                    merged_groups.append(group[0])
                    continue
                counters["merge_rounds"] += 1
                merged_groups.append(
                    self._merge_group(
                        transcript,
                        group,
                        group_id=f"grp-{counters['merge_rounds']}-{g_idx:02d}",
                        alias_map=alias_map,
                        id_map=id_map,
                        id_to_alias=id_to_alias,
                        temperature=temperature,
                    )
                )
            current_notes = merged_groups

        counters["merge_rounds"] += 1
        valid_aliases = ", ".join(alias_map.keys())
        messages = build_final_merge_messages(
            transcript,
            current_notes,
            id_to_alias=id_to_alias,
            max_ideas=max_ideas,
            max_claims=max_claims,
        )

        synthesis_output_tokens = max(
            self.section_config.synthesis_output_tokens,
            min(4096, (max_ideas + max_claims) * 140),
        )

        def _call_final_merge(msgs: list[LLMMessage]) -> MergedNotePayload:
            try:
                return self.llm_client.complete_structured(
                    msgs,
                    MergedNotePayload,
                    temperature=temperature,
                    max_tokens=synthesis_output_tokens,
                )
            except LLMTruncatedError:
                # Retry once with tighter item caps so the draft fits the synthesis budget.
                counters["merge_rounds"] += 1
                tight_msgs = build_final_merge_messages(
                    transcript,
                    current_notes,
                    id_to_alias=id_to_alias,
                    max_ideas=max(4, max_ideas - 3),
                    max_claims=max(3, max_claims - 2),
                )
                return self.llm_client.complete_structured(
                    tight_msgs,
                    MergedNotePayload,
                    temperature=temperature,
                    max_tokens=synthesis_output_tokens,
                )

        last_err: Exception | None = None
        for attempt in range(2):
            merged = _call_final_merge(messages)
            try:
                key_ideas: list[KeyIdea] = []
                seen_ideas: set[str] = set()
                for idea in merged.key_ideas:
                    key = _dedupe_key(f"{idea.title} {idea.summary}")
                    if key in seen_ideas:
                        continue
                    seen_ideas.add(key)
                    citations = _resolve_ids_strict(
                        idea.passage_ids,
                        alias_map=alias_map,
                        id_map=id_map,
                        statement=idea.summary,
                        scope_label=f"video {transcript.video_id}",
                    )
                    key_ideas.append(
                        KeyIdea(
                            id=f"idea-{len(key_ideas) + 1}",
                            title=idea.title.strip(),
                            summary=idea.summary.strip(),
                            speaker_hedging=idea.speaker_hedging,
                            citations=citations,
                        )
                    )

                claims: list[AttributedClaim] = []
                seen_claims: set[str] = set()
                idea_keys = list(seen_ideas)
                fallback_claims: list[AttributedClaim] = []
                for claim in merged.claims:
                    key = _dedupe_key(claim.statement)
                    if key in seen_claims:
                        continue
                    seen_claims.add(key)
                    citations = _resolve_ids_strict(
                        claim.passage_ids,
                        alias_map=alias_map,
                        id_map=id_map,
                        statement=claim.statement,
                        scope_label=f"video {transcript.video_id}",
                    )
                    built_claim = AttributedClaim(
                        id=f"claim-{len(claims) + len(fallback_claims) + 1}",
                        statement=claim.statement.strip(),
                        speaker_hedging=claim.speaker_hedging,
                        citations=citations,
                    )
                    if _is_near_duplicate(claim.statement, idea_keys):
                        fallback_claims.append(built_claim)
                    else:
                        built_claim.id = f"claim-{len(claims) + 1}"
                        claims.append(built_claim)
                if not claims and fallback_claims:
                    fallback_claims[0].id = "claim-1"
                    claims.append(fallback_claims[0])

                return StructuredNote(
                    video_id=transcript.video_id,
                    title=transcript.metadata.title,
                    channel=transcript.metadata.channel,
                    source_url=transcript.canonical_url,
                    transcript_sha256=transcript.content_sha256,
                    summary=merged.summary.strip(),
                    key_ideas=key_ideas,
                    claims=claims,
                    model_name=self.llm_client.model,
                    prompt_version=PROMPT_VERSION,
                    pipeline_mode="baseline_a",
                    revision_count=0,
                )
            except ValueError as exc:
                last_err = exc
                if attempt >= 1:
                    break
                messages = [
                    *messages,
                    LLMMessage(role="assistant", content=merged.model_dump_json()),
                    LLMMessage(
                        role="user",
                        content=(
                            f"Invalid passage IDs: {exc}. "
                            f"Use ONLY these valid aliases: {valid_aliases}. "
                            "Return ONLY valid JSON."
                        ),
                    ),
                ]
        assert last_err is not None
        raise last_err

    def _merge_group(
        self,
        transcript: Transcript,
        group: Sequence[SectionNote],
        *,
        group_id: str,
        alias_map: dict[str, Passage],
        id_map: dict[str, Passage],
        id_to_alias: dict[str, str],
        temperature: float,
    ) -> SectionNote:
        messages = build_group_merge_messages(
            transcript,
            group,
            id_to_alias=id_to_alias,
            max_items=self.section_config.max_items_per_section,
        )
        allowed_ids = {pid for note in group for pid in note.passage_ids}
        group_id_map = {pid: id_map[pid] for pid in allowed_ids if pid in id_map}
        group_alias_map = {
            id_to_alias[pid]: id_map[pid]
            for pid in allowed_ids
            if pid in id_to_alias and pid in id_map
        }
        valid_aliases = ", ".join(group_alias_map.keys())

        last_err: Exception | None = None
        for attempt in range(2):
            payload = self.llm_client.complete_structured(
                messages,
                SectionNotePayload,
                temperature=temperature,
                max_tokens=self.section_config.synthesis_output_tokens,
            )
            try:
                resolved_items = [
                    ResolvedSectionItem(
                        kind=item.kind,
                        title=item.title.strip() if item.title else None,
                        statement=item.statement.strip(),
                        speaker_hedging=item.speaker_hedging,
                        citations=_resolve_ids_strict(
                            item.passage_ids,
                            alias_map=group_alias_map,
                            id_map=group_id_map,
                            statement=item.statement,
                            scope_label=f"merge group {group_id}",
                        ),
                    )
                    for item in payload.items
                ]
                return SectionNote(
                    section_id=group_id,
                    start_seconds=group[0].start_seconds,
                    end_seconds=max(n.end_seconds for n in group),
                    passage_ids=sorted(allowed_ids),
                    section_summary=payload.section_summary.strip(),
                    items=resolved_items,
                )
            except ValueError as exc:
                last_err = exc
                if attempt >= 1:
                    break
                messages = [
                    *messages,
                    LLMMessage(role="assistant", content=payload.model_dump_json()),
                    LLMMessage(
                        role="user",
                        content=(
                            f"Invalid passage IDs: {exc}. "
                            f"Use ONLY these group aliases: {valid_aliases}. "
                            "Return ONLY valid JSON."
                        ),
                    ),
                ]
        assert last_err is not None
        raise last_err

    @staticmethod
    def _partition_notes_by_budget(
        notes: Sequence[SectionNote],
        *,
        id_to_alias: dict[str, str],
        budget: int,
    ) -> list[list[SectionNote]]:
        groups: list[list[SectionNote]] = []
        current: list[SectionNote] = []
        current_tokens = 0
        for note in notes:
            note_tokens = estimate_tokens(
                format_section_notes_for_merge([note], id_to_alias=id_to_alias)
            )
            if current and (current_tokens + note_tokens) > budget:
                groups.append(current)
                current = [note]
                current_tokens = note_tokens
            else:
                current.append(note)
                current_tokens += note_tokens
        if current:
            groups.append(current)
        return groups
