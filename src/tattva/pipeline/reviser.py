"""Bounded, evidence-only targeted revision for failing note items (Component 6)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from tattva.evaluation.models import EvaluationReport, EvidenceBundle, EvidenceItem, ItemEvaluation
from tattva.gateway.models import format_timestamp
from tattva.gateway.url import timestamp_url
from tattva.llm.client import LLMClient, LLMMessage
from tattva.llm.untrusted import UNTRUSTED_CONTENT_RULE, fence
from tattva.notes.generator import _extract_exact_quote
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote
from tattva.notes.prompts import NO_OUTSIDE_KNOWLEDGE_RULE
from tattva.observability import traceable

_REVISE_SYSTEM_PROMPT = """You are Tattva's bounded note editor.
You are given ONE note item (summary, key idea, or claim) that failed grounding,
assertion, or citation checks, the judge's feedback, and the retrieved transcript passages.

Rules (STRICT):
1. Make the SMALLEST edit that fixes the judge's findings. Keep every part of the current
   statement the judge did not flag, word for word and in the same order; change, narrow,
   or delete only the flagged parts. Do not reword or restyle the rest, and do not add new
   facts, topics, or examples. For the summary, only correct or remove flagged sentences;
   never add a topic it did not already mention. Use ONLY facts explicitly stated in the
   provided transcript passages.
2. If the cited passage was wrong/irrelevant but another provided passage supports the
   statement, keep the accurate wording and cite the supporting passage alias(es).
3. If only part of a compound statement is supported, narrow the wording to ONLY the
   supported facts and drop any unsupported or contradicted clauses. When a detail cannot
   be found in the passages, DELETE it; do not rephrase it or replace it with background
   knowledge.
4. Preserve exact numbers, denominators, qualifiers ("around", "at the time"),
   speaker attribution, speaker uncertainty ("speaker_hedging": true when hedged), and
   modality (current deployed behavior vs. estimates, goals, or proposed future changes).
5. For "idea" and "claim", cite every passage alias (1-4, e.g. ["E0", "E2"]) that together
   DIRECTLY support every part of your revised statement, so no part is left uncited.
   For "summary", return [].
6. Grow the statement only by what the fix needs, such as a restored qualifier (1-2
   sentences for ideas/claims; 2-4 for summary).
7. Outside knowledge: {no_outside_knowledge}
   Your input is the provided transcript passages.
8. Return ONLY a single valid JSON object (no markdown or prose):
{
  "title": "Short concept title (only for ideas; null for summary/claims)",
  "statement": "Revised grounded statement.",
  "speaker_hedging": true | false,
  "passage_ids": ["E0"]
}""".replace(
    "{no_outside_knowledge}",
    "\n   ".join(line.strip() for line in NO_OUTSIDE_KNOWLEDGE_RULE.strip().splitlines()),
) + UNTRUSTED_CONTENT_RULE


class RevisedItemPayload(BaseModel):
    title: str | None = None
    statement: str = Field(min_length=1)
    speaker_hedging: bool = False
    passage_ids: list[str] = Field(default_factory=list)


def _resolve_citations(
    raw_ids: list[str],
    *,
    evidence: EvidenceItem,
    statement: str,
) -> list[Citation]:
    alias_map = {f"E{idx}": p for idx, p in enumerate(evidence.evidence_passages)}
    id_map = {p.id: p for p in evidence.evidence_passages}
    citations: list[Citation] = []
    seen: set[str] = set()
    invalid: list[str] = []
    for raw in raw_ids:
        key = raw.strip()
        passage = alias_map.get(key.upper()) or id_map.get(key)
        if passage is None:
            invalid.append(raw)
            continue
        if passage.id not in seen:
            seen.add(passage.id)
            citations.append(
                Citation(
                    passage_id=passage.id,
                    start_seconds=round(passage.start_seconds, 3),
                    end_seconds=round(max(passage.start_seconds, passage.end_seconds), 3),
                    timestamp_url=timestamp_url(passage.video_id, passage.start_seconds),
                    quote=_extract_exact_quote(passage.text, statement),
                )
            )
    if invalid:
        raise ValueError(f"Revision cited passage ID(s) not in evidence: {invalid!r}")
    if not citations:
        raise ValueError("Revision did not cite any valid evidence passage IDs.")
    return citations


class NoteReviser:
    """Revise ONLY failing items in a ``StructuredNote`` using retrieved transcript evidence."""

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    @traceable(name="pipeline.revise", run_type="chain")
    def revise(
        self,
        note: StructuredNote,
        evidence_bundle: EvidenceBundle,
        evaluation: EvaluationReport,
    ) -> StructuredNote:
        eval_by_id = {it.item_id: it for it in evaluation.items}
        ev_by_id = evidence_bundle.by_item_id()

        new_summary = note.summary
        summary_eval = eval_by_id.get("summary")
        summary_ev = ev_by_id.get("summary")
        if (
            summary_eval
            and summary_eval.needs_revision
            and summary_ev
            and summary_ev.evidence_passages
        ):
            revised_summary = self._revise_single_item(
                item_kind="summary",
                current_title=None,
                current_statement=note.summary,
                eval_item=summary_eval,
                evidence=summary_ev,
            )
            new_summary = revised_summary.statement.strip()

        new_ideas: list[KeyIdea] = []
        for idea in note.key_ideas:
            ev_item = eval_by_id.get(idea.id)
            evidence = ev_by_id.get(idea.id)
            if ev_item and ev_item.needs_revision and evidence and evidence.evidence_passages:
                revised = self._revise_single_item(
                    item_kind="idea",
                    current_title=idea.title,
                    current_statement=idea.summary,
                    eval_item=ev_item,
                    evidence=evidence,
                )
                new_ideas.append(
                    KeyIdea(
                        id=idea.id,
                        title=(revised.title or idea.title).strip(),
                        summary=revised.statement.strip(),
                        speaker_hedging=revised.speaker_hedging,
                        citations=_resolve_citations(
                            revised.passage_ids,
                            evidence=evidence,
                            statement=revised.statement,
                        ),
                    )
                )
            else:
                new_ideas.append(idea)

        new_claims: list[AttributedClaim] = []
        for claim in note.claims:
            ev_item = eval_by_id.get(claim.id)
            evidence = ev_by_id.get(claim.id)
            if ev_item and ev_item.needs_revision and evidence and evidence.evidence_passages:
                revised = self._revise_single_item(
                    item_kind="claim",
                    current_title=None,
                    current_statement=claim.statement,
                    eval_item=ev_item,
                    evidence=evidence,
                )
                new_claims.append(
                    AttributedClaim(
                        id=claim.id,
                        statement=revised.statement.strip(),
                        speaker_hedging=revised.speaker_hedging,
                        citations=_resolve_citations(
                            revised.passage_ids,
                            evidence=evidence,
                            statement=revised.statement,
                        ),
                    )
                )
            else:
                new_claims.append(claim)

        return note.model_copy(
            update={
                "summary": new_summary,
                "key_ideas": new_ideas,
                "claims": new_claims,
                "pipeline_mode": "pipeline_b",
                "revision_count": note.revision_count + 1,
            }
        )

    def _revise_single_item(
        self,
        *,
        item_kind: str,
        current_title: str | None,
        current_statement: str,
        eval_item: ItemEvaluation,
        evidence: EvidenceItem,
    ) -> RevisedItemPayload:
        blocks: list[str] = []
        for idx, passage in enumerate(evidence.evidence_passages):
            start_str = format_timestamp(passage.start_seconds)
            end_str = format_timestamp(passage.end_seconds)
            blocks.append(f"[E{idx} | {start_str}-{end_str}]\n{passage.text}")

        best_aliases: list[str] = []
        id_to_alias = {p.id: f"E{idx}" for idx, p in enumerate(evidence.evidence_passages)}
        for pid in eval_item.best_supporting_passage_ids:
            if pid in id_to_alias:
                best_aliases.append(id_to_alias[pid])

        title_line = f"Current title: {current_title}\n" if current_title else ""
        fix_line = f"Suggested fix: {eval_item.suggested_fix}\n" if eval_item.suggested_fix else ""
        best_line = f"Best supporting aliases: {best_aliases}\n" if best_aliases else ""
        assertion_lines: list[str] = []
        for a in eval_item.assertions:
            flags: list[str] = []
            if not a.citation_supports_assertion:
                flags.append("citation_mismatch")
            if not a.qualifier_or_number_accurate:
                flags.append("number_or_qualifier_error")
            if not a.speaker_attribution_accurate:
                flags.append("speaker_attribution_error")
            if not a.modality_accurate:
                flags.append("modality_error")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            assertion_lines.append(
                f"  - [{a.assertion_id} | {a.status}{flag_str}] {a.assertion_text} -> {a.rationale}"
            )
        assertions_block = (
            "Assertion-level findings:\n" + "\n".join(assertion_lines) + "\n"
            if assertion_lines
            else ""
        )

        messages = [
            LLMMessage(role="system", content=_REVISE_SYSTEM_PROMPT),
            LLMMessage(
                role="user",
                content=(
                    f"Item type: {item_kind}\n"
                    f"{title_line}"
                    f"Current statement: {current_statement}\n"
                    f"Judge feedback: {eval_item.rationale}\n"
                    f"{assertions_block}"
                    f"{fix_line}"
                    f"{best_line}\n"
                    "Transcript passages:\n" + fence("\n\n".join(blocks))
                ),
            ),
        ]

        valid_aliases = ", ".join(f"E{i}" for i in range(len(evidence.evidence_passages)))
        last_err: Exception | None = None
        for attempt in range(2):
            payload = self.llm_client.complete_structured(
                messages,
                RevisedItemPayload,
                temperature=0.0,
                max_tokens=900,
            )
            try:
                if item_kind != "summary":
                    _resolve_citations(
                        payload.passage_ids,
                        evidence=evidence,
                        statement=payload.statement,
                    )
                return payload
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
                            f"Use ONLY aliases from: {valid_aliases}. "
                            "Return ONLY valid JSON."
                        ),
                    ),
                ]
        assert last_err is not None
        raise last_err
