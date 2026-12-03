"""Component 5 — Notes evaluator (deterministic citation checks + independent LLM judge).

The evaluator operates strictly on retrieved transcript evidence, independently of
the drafting prompt used in Component 3.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from tattva.evaluation.models import (
    CitationCheckResult,
    EvaluationReport,
    EvaluationThresholds,
    EvidenceBundle,
    EvidenceItem,
    ItemEvaluation,
    JudgeItemPayload,
)
from tattva.gateway.models import format_timestamp
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.llm.client import LLMClient, LLMMessage
from tattva.notes.models import AttributedClaim, Citation, KeyIdea, StructuredNote
from tattva.observability import traceable

JUDGE_PROMPT_VERSION = "1.0"

_WS_RE = re.compile(r"\s+")

_JUDGE_SYSTEM_PROMPT = """You are Tattva's independent transcript-grounding judge.
Your job is to verify whether a note statement is factually faithful to what the
speaker actually said in the provided transcript passages.

Rules:
1. Use ONLY the provided transcript passages as truth. Do NOT use outside knowledge.
2. Be fair to minor automatic-speech-recognition (ASR) spelling differences
   (for example "C RAG" vs "CRAG" or phonetic proper-noun spellings), as long as the
   spoken meaning matches.
3. Classify "grounding_verdict" across ALL provided passages ([CITED] and [RETRIEVED]):
   - "supported": every factual detail in the statement is directly supported by the passages.
   - "partially_supported": the main topic was said, but a number, scope, or nuance is
     distorted, overstated, or missing from the passages.
   - "unsupported": the statement contradicts the passages or introduces facts not spoken.
4. Set "citation_supports_statement" to true ONLY if the passages marked [CITED]
   themselves support the statement. (If no [CITED] passages are valid, set it to false.)
5. Check "hedging_preserved": if the speaker used uncertain/hedged language ("probably",
   "might", "around", "roughly", "I think") and the statement presents it as an absolute
   certainty without hedging, set "hedging_preserved" to false.
6. In "best_supporting_passage_ids", list 1-2 passage aliases (e.g. ["E0", "E2"]) from the
   provided evidence that best support the statement (or [] if unsupported).
7. If anything fails (grounding_verdict != "supported", citation_supports_statement == false,
   or hedging_preserved == false), give a concise "suggested_fix" for a targeted revision;
   otherwise set "suggested_fix" to null.
8. Return ONLY a single valid JSON object (no markdown or prose):
{
  "grounding_verdict": "supported" | "partially_supported" | "unsupported",
  "citation_supports_statement": true | false,
  "hedging_preserved": true | false,
  "rationale": "1-2 concise sentences citing specific evidence.",
  "best_supporting_passage_ids": ["E0"],
  "suggested_fix": null
}"""


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text).strip().lower()


def check_citation(
    citation: Citation,
    *,
    video_id: str,
    passage_by_id: dict[str, Passage],
    video_duration_seconds: float | None = None,
    timestamp_tolerance_seconds: float = 1.0,
) -> CitationCheckResult:
    """Deterministic validation of one ``Citation`` against source passages."""
    issues: list[str] = []
    passage = passage_by_id.get(citation.passage_id)
    passage_exists = passage is not None
    if not passage_exists:
        issues.append(f"Cited passage_id {citation.passage_id!r} does not exist for {video_id}.")

    in_video_range = citation.start_seconds >= 0 and citation.end_seconds >= citation.start_seconds
    if video_duration_seconds is not None and (
        citation.start_seconds > video_duration_seconds + timestamp_tolerance_seconds
    ):
        in_video_range = False
    if not in_video_range:
        issues.append(
            f"Timestamp {citation.start_seconds}s is outside video duration "
            f"({video_duration_seconds}s)."
        )

    if passage is not None:
        matches_passage = (
            passage.start_seconds - timestamp_tolerance_seconds
            <= citation.start_seconds
            <= passage.end_seconds + timestamp_tolerance_seconds
        )
        if not matches_passage:
            issues.append(
                f"Timestamp {citation.start_seconds}s falls outside cited passage span "
                f"[{passage.start_seconds}s, {passage.end_seconds}s]."
            )
    else:
        matches_passage = False

    expected_url = timestamp_url(video_id, citation.start_seconds)
    url_valid = citation.timestamp_url == expected_url
    if not url_valid:
        issues.append(
            f"Citation URL {citation.timestamp_url!r} does not match expected {expected_url!r}."
        )

    if citation.quote is None or not citation.quote.strip():
        quote_verbatim = True
    elif passage is None:
        quote_verbatim = False
        issues.append("Cannot verify quote because cited passage does not exist.")
    else:
        quote_verbatim = _norm(citation.quote) in _norm(passage.text)
        if not quote_verbatim:
            issues.append("Citation quote was not found verbatim in the cited passage.")

    deterministic_valid = (
        passage_exists
        and in_video_range
        and matches_passage
        and url_valid
        and quote_verbatim
    )
    return CitationCheckResult(
        passage_id=citation.passage_id,
        passage_exists=passage_exists,
        timestamp_in_video_range=in_video_range,
        timestamp_matches_passage=matches_passage,
        url_valid=url_valid,
        quote_verbatim=quote_verbatim,
        deterministic_valid=deterministic_valid,
        issues=issues,
    )


def build_judge_messages(
    *,
    item_kind: str,
    statement: str,
    speaker_hedging: bool,
    evidence: EvidenceItem,
) -> tuple[list[LLMMessage], dict[str, Passage]]:
    """Build the independent judge prompt and alias map (``E0``, ``E1``, ...)."""
    cited_set = set(evidence.cited_passage_ids)
    alias_map: dict[str, Passage] = {}
    blocks: list[str] = []
    for idx, passage in enumerate(evidence.evidence_passages):
        alias = f"E{idx}"
        alias_map[alias] = passage
        role_tag = "CITED" if passage.id in cited_set else "RETRIEVED"
        span = f"{format_timestamp(passage.start_seconds)}-{format_timestamp(passage.end_seconds)}"
        blocks.append(f"[{alias} | {role_tag} | {span}]\n{passage.text}")

    evidence_text = "\n\n".join(blocks) if blocks else "(No transcript passages available.)"
    missing_note = (
        f"\nMissing/invalid cited passage IDs: {evidence.missing_cited_ids}"
        if evidence.missing_cited_ids
        else ""
    )
    user_prompt = (
        f"Item type: {item_kind}\n"
        f"Speaker hedging flagged in note: {speaker_hedging}\n"
        f"Statement to verify:\n{statement}\n"
        f"{missing_note}\n\n"
        f"Transcript evidence:\n{evidence_text}"
    )
    return (
        [
            LLMMessage(role="system", content=_JUDGE_SYSTEM_PROMPT),
            LLMMessage(role="user", content=user_prompt),
        ],
        alias_map,
    )


RagasScorerFn = Callable[[StructuredNote, EvidenceBundle], dict[str, float] | float | None]


class NotesEvaluator:
    """Component 5 — Evaluates grounding and citations against retrieved evidence."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        thresholds: EvaluationThresholds | None = None,
        timestamp_tolerance_seconds: float = 1.0,
        ragas_scorer: RagasScorerFn | None = None,
    ):
        self.llm_client = llm_client
        self.thresholds = thresholds or EvaluationThresholds()
        self.timestamp_tolerance_seconds = timestamp_tolerance_seconds
        self.ragas_scorer = ragas_scorer

    @traceable(name="evaluation.evaluate", run_type="chain")
    def evaluate(
        self,
        note: StructuredNote,
        evidence_bundle: EvidenceBundle,
        *,
        video_passages: Sequence[Passage] | None = None,
        video_duration_seconds: float | None = None,
        previous_evaluation: EvaluationReport | None = None,
        only_item_ids: set[str] | None = None,
    ) -> EvaluationReport:
        """Evaluate every key idea and claim in ``note`` using ``evidence_bundle``.

        When ``previous_evaluation`` and ``only_item_ids`` are both provided (e.g., after
        targeted revision), only items in ``only_item_ids`` are re-judged; untouched
        items carry forward their previous ``ItemEvaluation`` to avoid judge-jitter
        regressions and redundant LLM calls.
        """
        if evidence_bundle.video_id != note.video_id:
            raise ValueError(
                f"EvidenceBundle video_id ({evidence_bundle.video_id!r}) does not match "
                f"StructuredNote video_id ({note.video_id!r})."
            )

        evidence_by_id = evidence_bundle.by_item_id()
        passage_by_id: dict[str, Passage] = {}
        if video_passages is not None:
            for p in video_passages:
                passage_by_id[p.id] = p
        for ev in evidence_bundle.items:
            for p in ev.evidence_passages:
                passage_by_id.setdefault(p.id, p)

        if video_duration_seconds is None and passage_by_id:
            video_duration_seconds = max(p.end_seconds for p in passage_by_id.values())

        ragas_scores: dict[str, float] = {}
        ragas_overall: float | None = None
        if self.ragas_scorer is not None:
            raw_ragas = self.ragas_scorer(note, evidence_bundle)
            if isinstance(raw_ragas, dict):
                ragas_scores = raw_ragas
                if raw_ragas:
                    ragas_overall = round(sum(raw_ragas.values()) / len(raw_ragas), 4)
            elif isinstance(raw_ragas, (int, float)):
                ragas_overall = round(float(raw_ragas), 4)

        prev_by_id = (
            {it.item_id: it for it in previous_evaluation.items}
            if previous_evaluation is not None
            else {}
        )

        item_evals: list[ItemEvaluation] = []
        ordered_items: list[tuple[str, KeyIdea | AttributedClaim, str]] = [
            ("idea", idea, f"{idea.title}: {idea.summary}") for idea in note.key_ideas
        ] + [("claim", claim, claim.statement) for claim in note.claims]

        for kind, item, statement in ordered_items:
            if (
                only_item_ids is not None
                and item.id not in only_item_ids
                and item.id in prev_by_id
            ):
                item_evals.append(prev_by_id[item.id])
                continue

            evidence = evidence_by_id.get(item.id)
            if evidence is None:
                raise ValueError(f"EvidenceBundle is missing entry for item {item.id!r}.")

            citation_checks = [
                check_citation(
                    c,
                    video_id=note.video_id,
                    passage_by_id=passage_by_id,
                    video_duration_seconds=video_duration_seconds,
                    timestamp_tolerance_seconds=self.timestamp_tolerance_seconds,
                )
                for c in item.citations
            ]
            det_valid = bool(citation_checks) and all(
                chk.deterministic_valid for chk in citation_checks
            )

            judge = self._judge_item(
                item_kind=kind,
                statement=statement,
                speaker_hedging=item.speaker_hedging,
                evidence=evidence,
            )

            # Enforce hard rule: if no valid cited passage exists, citation cannot support.
            has_valid_cited_passage = bool(evidence.cited_passages) and det_valid
            citation_supports = judge.citation_supports_statement and has_valid_cited_passage

            resolved_best_ids = self._resolve_best_ids(
                judge.best_supporting_passage_ids,
                evidence=evidence,
            )
            needs_revision = (
                not det_valid
                or not citation_supports
                or judge.grounding_verdict != "supported"
                or not judge.hedging_preserved
            )
            item_evals.append(
                ItemEvaluation(
                    item_id=item.id,
                    item_kind=kind,  # type: ignore[arg-type]
                    statement=statement,
                    speaker_hedging=item.speaker_hedging,
                    citation_checks=citation_checks,
                    deterministic_citations_valid=det_valid,
                    citation_supports_statement=citation_supports,
                    grounding_verdict=judge.grounding_verdict,
                    hedging_preserved=judge.hedging_preserved,
                    rationale=judge.rationale.strip(),
                    best_supporting_passage_ids=resolved_best_ids,
                    suggested_fix=judge.suggested_fix.strip() if judge.suggested_fix else None,
                    needs_revision=needs_revision,
                    ragas_faithfulness=ragas_scores.get(item.id),
                )
            )

        return self._build_report(
            note=note,
            item_evals=item_evals,
            ragas_overall=ragas_overall,
        )

    def _judge_item(
        self,
        *,
        item_kind: str,
        statement: str,
        speaker_hedging: bool,
        evidence: EvidenceItem,
    ) -> JudgeItemPayload:
        if not evidence.evidence_passages or (
            evidence.low_confidence and not evidence.cited_passages
        ):
            reason = (
                "Insufficient evidence: retrieved passages exceeded distance threshold "
                "and no valid cited passages exist."
                if evidence.low_confidence
                else "No transcript evidence passages were retrieved for this statement."
            )
            return JudgeItemPayload(
                grounding_verdict="unsupported",
                citation_supports_statement=False,
                hedging_preserved=True,
                rationale=reason,
                best_supporting_passage_ids=[],
                suggested_fix="Remove or verify this statement against the source transcript.",
            )

        messages, _ = build_judge_messages(
            item_kind=item_kind,
            statement=statement,
            speaker_hedging=speaker_hedging,
            evidence=evidence,
        )
        return self.llm_client.complete_structured(
            messages,
            JudgeItemPayload,
            temperature=0.0,
            max_tokens=450,
        )

    @staticmethod
    def _resolve_best_ids(raw_ids: Sequence[str], *, evidence: EvidenceItem) -> list[str]:
        alias_map = {f"E{idx}": p.id for idx, p in enumerate(evidence.evidence_passages)}
        valid_ids = {p.id for p in evidence.evidence_passages}
        resolved: list[str] = []
        for raw in raw_ids:
            key = raw.strip()
            pid = alias_map.get(key.upper()) or (key if key in valid_ids else None)
            if pid is not None and pid not in resolved:
                resolved.append(pid)
        return resolved

    def _build_report(
        self,
        *,
        note: StructuredNote,
        item_evals: list[ItemEvaluation],
        ragas_overall: float | None,
    ) -> EvaluationReport:
        total_items = len(item_evals)
        supported_count = sum(1 for it in item_evals if it.grounding_verdict == "supported")
        partial_count = sum(
            1 for it in item_evals if it.grounding_verdict == "partially_supported"
        )
        unsupported_count = sum(1 for it in item_evals if it.grounding_verdict == "unsupported")

        claim_evals = [it for it in item_evals if it.item_kind == "claim"]
        total_claims = len(claim_evals)
        unsupported_claims_count = sum(
            1 for it in claim_evals if it.grounding_verdict == "unsupported"
        )

        # Attribution accuracy: citation must pass deterministic checks AND be supported by judge.
        total_citations = sum(len(it.citation_checks) for it in item_evals)
        valid_citations_count = sum(
            sum(1 for chk in it.citation_checks if chk.deterministic_valid)
            if it.citation_supports_statement
            else 0
            for it in item_evals
        )

        groundedness = round(supported_count / total_items, 4) if total_items else 1.0
        attribution_accuracy = (
            round(valid_citations_count / total_citations, 4) if total_citations else 1.0
        )
        unsupported_claim_rate = (
            round(unsupported_claims_count / total_claims, 4) if total_claims else 0.0
        )

        failing_item_ids = [it.item_id for it in item_evals if it.needs_revision]
        passed_gate = (
            groundedness >= self.thresholds.min_groundedness
            and attribution_accuracy >= self.thresholds.min_attribution_accuracy
            and unsupported_claim_rate <= self.thresholds.max_unsupported_claim_rate
            and not failing_item_ids
        )

        return EvaluationReport(
            video_id=note.video_id,
            transcript_sha256=note.transcript_sha256,
            pipeline_mode=note.pipeline_mode,
            judge_model=self.llm_client.model,
            judge_prompt_version=JUDGE_PROMPT_VERSION,
            items=item_evals,
            total_items=total_items,
            supported_count=supported_count,
            partially_supported_count=partial_count,
            unsupported_count=unsupported_count,
            total_claims=total_claims,
            unsupported_claims_count=unsupported_claims_count,
            total_citations=total_citations,
            valid_citations_count=valid_citations_count,
            groundedness=groundedness,
            attribution_accuracy=attribution_accuracy,
            unsupported_claim_rate=unsupported_claim_rate,
            ragas_faithfulness=ragas_overall,
            passed_gate=passed_gate,
            failing_item_ids=failing_item_ids,
        )
