"""Component 5 — Notes evaluator (deterministic citation checks + independent LLM judge).

The evaluator operates strictly on retrieved transcript evidence, independently of
the drafting prompt used in Component 3.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import (
    AssertionEvaluation,
    CitationCheckResult,
    EvaluationReport,
    EvaluationThresholds,
    EvidenceBundle,
    EvidenceItem,
    GroundingVerdict,
    ItemEvaluation,
    JudgeItemPayload,
)
from tattva.gateway.models import format_timestamp
from tattva.gateway.url import timestamp_url
from tattva.indexing.models import Passage
from tattva.llm.client import (
    LLMClient,
    LLMError,
    LLMFatalError,
    LLMMessage,
    LLMTruncatedError,
)
from tattva.llm.untrusted import UNTRUSTED_CONTENT_RULE, fence
from tattva.notes.models import Citation, StructuredNote
from tattva.observability import traceable

JUDGE_PROMPT_VERSION = "2.1"  # 2.1: untrusted-content fencing

_WS_RE = re.compile(r"\s+")

_JUDGE_SYSTEM_PROMPT = """You are Tattva's independent transcript-grounding judge.
Your job is to decompose a note statement into atomic factual assertions and verify
each assertion independently against the provided transcript passages.

Rules:
1. Use ONLY the provided transcript passages as truth. Do NOT use outside knowledge.
2. Be fair to minor automatic-speech-recognition (ASR) spelling differences
   (for example "C RAG" vs "CRAG" or phonetic proper-noun spellings), as long as the
   spoken meaning matches.
3. Split compound statements (including multi-sentence summaries or clauses joined by
   "and", "while", commas, or semicolons) into atomic assertions in "assertions".
4. For EACH assertion, verify ALL of the following against the passages:
   - Numbers and denominators (e.g. "15% of production PRs" vs "15% of all PRs").
   - Qualifiers and scope (e.g. "went through Minion" vs "fully authored by Minion",
     "weeks to days for policy conversion" vs "synthetic evals").
   - Speaker attribution (do not confuse host vs guest, or Uber vs another company).
   - Modality: distinguish currently deployed behavior from estimates, goals, or
     proposed/future changes (e.g. "could enable auto-landing" is NOT deployed).
   - Set "qualifier_or_number_accurate", "speaker_attribution_accurate", and
     "modality_accurate" to false whenever any of those are distorted.
5. Classify each assertion's "status" across ALL provided passages ([CITED] and [RETRIEVED]):
   - "supported": every detail (facts, numbers, denominator, speaker, modality) matches.
   - "partially_supported": the topic is present, but a number, denominator, qualifier,
     speaker, or modality is distorted/missing, or only part of the assertion is backed.
   - "unsupported": the assertion introduces facts not spoken in the passages.
   - "contradicted": the assertion directly conflicts with what was said in the passages.
6. Set "citation_supports_assertion" (and overall "citation_supports_statement"):
   - For "idea" and "claim": true ONLY if the passages marked [CITED] themselves
     directly support that specific assertion. A real timestamp on an unrelated topic
     MUST be false! If [RETRIEVED] supports the assertion but [CITED] does NOT,
     set "citation_supports_assertion": false while "status" may still be "supported".
   - For "summary" (no [CITED] passages): set "citation_supports_assertion": true when
     "status" == "supported", else false.
7. Check "hedging_preserved": if the speaker used uncertain/hedged language ("probably",
   "might", "around", "roughly", "I think", "at the time") and the statement presents it
   as an absolute certainty without hedging, set "hedging_preserved" to false.
8. In "best_supporting_passage_ids", list 1-2 passage aliases (e.g. ["E0", "E2"]) from the
   provided evidence that best support the statement (or [] if unsupported/contradicted).
9. If anything fails (any assertion not "supported", citation_supports_statement == false,
   or hedging_preserved == false), give a concise "suggested_fix" (e.g. narrow wording,
   fix citation to [E1], or remove unsupported part); otherwise set "suggested_fix" to null.
10. Return ONLY a single valid JSON object (no markdown or prose):
{
  "grounding_verdict": "supported" | "partially_supported" | "unsupported" | "contradicted",
  "citation_supports_statement": true | false,
  "hedging_preserved": true | false,
  "assertions": [
    {
      "assertion_id": "a1",
      "assertion_text": "One atomic factual assertion.",
      "status": "supported" | "partially_supported" | "unsupported" | "contradicted",
      "citation_supports_assertion": true | false,
      "qualifier_or_number_accurate": true | false,
      "speaker_attribution_accurate": true | false,
      "modality_accurate": true | false,
      "rationale": "1 concise sentence citing evidence.",
      "supporting_passage_ids": ["E0"]
    }
  ],
  "rationale": "1-2 concise sentences summarizing the item verdict.",
  "best_supporting_passage_ids": ["E0"],
  "suggested_fix": null
}""" + UNTRUSTED_CONTENT_RULE


def rollup_verdict(assertions: Sequence[AssertionEvaluation]) -> GroundingVerdict:
    """Item verdict from its atomic assertions, so a compound statement cannot false-pass.

    This is the judge's own verdict; the evaluator may further downgrade items already
    flagged in the note, which ``judge_agreement`` deliberately does not apply.
    """
    statuses = [a.status for a in assertions]
    has_nuance_error = any(
        not (
            a.qualifier_or_number_accurate
            and a.speaker_attribution_accurate
            and a.modality_accurate
        )
        for a in assertions
    )
    if "contradicted" in statuses:
        return "contradicted"
    if statuses and all(s == "unsupported" for s in statuses):
        return "unsupported"
    if "unsupported" in statuses or "partially_supported" in statuses or has_nuance_error:
        return "partially_supported"
    return "supported"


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
        f"Transcript evidence:\n{fence(evidence_text)}"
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
        max_workers: int = 3,
        max_transient_retries: int = 1,
        retry_backoff_seconds: float = 5.0,
    ):
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        if max_transient_retries < 0:
            raise ValueError("max_transient_retries must be >= 0")
        self.llm_client = llm_client
        self.thresholds = thresholds or EvaluationThresholds()
        self.timestamp_tolerance_seconds = timestamp_tolerance_seconds
        self.ragas_scorer = ragas_scorer
        self.max_workers = max_workers
        self.max_transient_retries = max_transient_retries
        # Exponential backoff between transient judge retries (e.g. 429 rate limits).
        self.retry_backoff_seconds = max(0.0, retry_backoff_seconds)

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
        max_workers: int | None = None,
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
        ordered_items: list[tuple[str, str, str, bool, bool, list[Citation]]] = []
        if "summary" in evidence_by_id and note.summary.strip():
            ordered_items.append(
                (
                    "summary",
                    "summary",
                    note.summary,
                    True,
                    "[⚠️ Needs Verification:" in note.summary,
                    [],
                )
            )
        for idea in note.key_ideas:
            ordered_items.append(
                (
                    "idea",
                    idea.id,
                    f"{idea.title}: {idea.summary}",
                    idea.speaker_hedging,
                    idea.flagged,
                    idea.citations,
                )
            )
        for claim in note.claims:
            ordered_items.append(
                (
                    "claim",
                    claim.id,
                    claim.statement,
                    claim.speaker_hedging,
                    claim.flagged,
                    claim.citations,
                )
            )

        workers = max_workers if max_workers is not None else self.max_workers
        if workers < 1:
            raise ValueError("max_workers must be at least 1")

        ordered_slots: list[ItemEvaluation | None] = [None] * len(ordered_items)
        pending_tasks: list[
            tuple[int, str, str, str, bool, bool, EvidenceItem, list[CitationCheckResult], bool]
        ] = []

        for idx, (
            kind,
            item_id,
            statement,
            speaker_hedging,
            is_flagged,
            citations,
        ) in enumerate(ordered_items):
            if (
                only_item_ids is not None
                and item_id not in only_item_ids
                and item_id in prev_by_id
            ):
                ordered_slots[idx] = prev_by_id[item_id]
                continue

            evidence = evidence_by_id.get(item_id)
            if evidence is None:
                raise ValueError(f"EvidenceBundle is missing entry for item {item_id!r}.")

            citation_checks = [
                check_citation(
                    c,
                    video_id=note.video_id,
                    passage_by_id=passage_by_id,
                    video_duration_seconds=video_duration_seconds,
                    timestamp_tolerance_seconds=self.timestamp_tolerance_seconds,
                )
                for c in citations
            ]
            det_valid = (
                True
                if kind == "summary"
                else bool(citation_checks)
                and all(chk.deterministic_valid for chk in citation_checks)
            )
            pending_tasks.append(
                (
                    idx,
                    kind,
                    item_id,
                    statement,
                    speaker_hedging,
                    is_flagged,
                    evidence,
                    citation_checks,
                    det_valid,
                )
            )

        total_retries = 0
        if workers == 1 or len(pending_tasks) <= 1:
            for task in pending_tasks:
                idx = task[0]
                ev_item, retries = self._evaluate_pending_task(
                    task, ragas_score=ragas_scores.get(task[2])
                )
                ordered_slots[idx] = ev_item
                total_retries += retries
        else:
            with ThreadPoolExecutor(max_workers=min(workers, len(pending_tasks))) as pool:
                futures = [
                    (
                        task[0],
                        pool.submit(
                            self._evaluate_pending_task,
                            task,
                            ragas_score=ragas_scores.get(task[2]),
                        ),
                    )
                    for task in pending_tasks
                ]
                try:
                    for idx, future in futures:
                        ev_item, retries = future.result()
                        ordered_slots[idx] = ev_item
                        total_retries += retries
                except LLMFatalError:
                    # Don't send the queued calls: they would all fail the same way.
                    pool.shutdown(wait=False, cancel_futures=True)
                    raise

        item_evals = [slot for slot in ordered_slots if slot is not None]

        return self._build_report(
            note=note,
            item_evals=item_evals,
            ragas_overall=ragas_overall,
            judge_retry_count=total_retries,
            max_workers=workers,
        )

    def _evaluate_pending_task(
        self,
        task: tuple[
            int, str, str, str, bool, bool, EvidenceItem, list[CitationCheckResult], bool
        ],
        *,
        ragas_score: float | None,
    ) -> tuple[ItemEvaluation, int]:
        (
            _,
            kind,
            item_id,
            statement,
            speaker_hedging,
            is_flagged,
            evidence,
            citation_checks,
            det_valid,
        ) = task
        retries_used = 0
        judge: JudgeItemPayload | None = None
        last_exc: Exception | None = None

        for attempt in range(self.max_transient_retries + 1):
            try:
                judge = self._judge_item(
                    item_kind=kind,
                    statement=statement,
                    speaker_hedging=speaker_hedging,
                    evidence=evidence,
                )
                break
            except LLMTruncatedError as exc:
                last_exc = exc
                break
            except LLMFatalError:
                raise  # account-level failure: stop the whole evaluation, don't retry
            except LLMError as exc:
                last_exc = exc
                if attempt < self.max_transient_retries:
                    retries_used += 1
                    if self.retry_backoff_seconds:
                        time.sleep(self.retry_backoff_seconds * (2**attempt))
                    continue
                break
            except (ValidationError, ValueError) as exc:
                last_exc = exc
                break

        if judge is None:
            err_msg = (
                f"{type(last_exc).__name__}: {last_exc}"
                if last_exc
                else "Unknown judge error"
            )
            return (
                ItemEvaluation(
                    item_id=item_id,
                    item_kind=kind,  # type: ignore[arg-type]
                    statement=statement,
                    speaker_hedging=speaker_hedging,
                    citation_checks=citation_checks,
                    deterministic_citations_valid=det_valid,
                    citation_supports_statement=False,
                    grounding_verdict="unsupported",
                    hedging_preserved=True,
                    assertions=[],
                    rationale=f"Evaluation incomplete ({err_msg}).",
                    best_supporting_passage_ids=[],
                    suggested_fix="Re-run evaluation; item could not be scored.",
                    needs_revision=True,
                    evaluation_error=err_msg,
                    ragas_faithfulness=ragas_score,
                ),
                retries_used,
            )

        verdict, assertions_cite_ok = self._rollup_assertions(
            judge.grounding_verdict,
            judge.assertions,
            evidence=evidence,
        )

        if kind == "summary":
            citation_supports = True
            needs_revision = verdict != "supported" or not judge.hedging_preserved or is_flagged
        else:
            # Enforce hard rule: if no valid cited passage exists, citation cannot support.
            has_valid_cited_passage = bool(evidence.cited_passages) and det_valid
            citation_supports = (
                judge.citation_supports_statement
                and has_valid_cited_passage
                and assertions_cite_ok
            )
            needs_revision = (
                not det_valid
                or not citation_supports
                or verdict != "supported"
                or not judge.hedging_preserved
                or is_flagged
            )

        if is_flagged and verdict == "supported":
            verdict = "partially_supported"

        resolved_best_ids = self._resolve_best_ids(
            judge.best_supporting_passage_ids,
            evidence=evidence,
        )
        return (
            ItemEvaluation(
                item_id=item_id,
                item_kind=kind,  # type: ignore[arg-type]
                statement=statement,
                speaker_hedging=speaker_hedging,
                citation_checks=citation_checks,
                deterministic_citations_valid=det_valid,
                citation_supports_statement=citation_supports,
                grounding_verdict=verdict,
                hedging_preserved=judge.hedging_preserved,
                assertions=judge.assertions,
                rationale=judge.rationale.strip(),
                best_supporting_passage_ids=resolved_best_ids,
                suggested_fix=judge.suggested_fix.strip() if judge.suggested_fix else None,
                needs_revision=needs_revision,
                ragas_faithfulness=ragas_score,
            ),
            retries_used,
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
                assertions=[
                    AssertionEvaluation(
                        assertion_id="a1",
                        assertion_text=statement,
                        status="unsupported",
                        citation_supports_assertion=False,
                        rationale=reason,
                        supporting_passage_ids=[],
                    )
                ],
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
            max_tokens=1800,
        )

    @classmethod
    def _rollup_assertions(
        cls,
        raw_verdict: GroundingVerdict,
        assertions: Sequence[AssertionEvaluation],
        *,
        evidence: EvidenceItem,
    ) -> tuple[GroundingVerdict, bool]:
        """Roll up per-assertion verdicts so a compound statement cannot false-pass."""
        if not assertions:
            raise ValueError("Judge response must include at least one assertion evaluation.")

        for assertion in assertions:
            if assertion.supporting_passage_ids:
                assertion.supporting_passage_ids = cls._resolve_best_ids(
                    assertion.supporting_passage_ids,
                    evidence=evidence,
                )

        verdict = rollup_verdict(assertions)
        citations_ok = all(a.citation_supports_assertion for a in assertions)
        return verdict, citations_ok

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
        judge_retry_count: int = 0,
        max_workers: int = 1,
    ) -> EvaluationReport:
        total_items = len(item_evals)
        failed_items_count = sum(1 for it in item_evals if it.evaluation_error is not None)
        scored_items_count = total_items - failed_items_count
        evaluation_incomplete = failed_items_count > 0 or scored_items_count != total_items
        scored_evals = [it for it in item_evals if it.evaluation_error is None]
        supported_count = sum(1 for it in scored_evals if it.grounding_verdict == "supported")
        partial_count = sum(
            1 for it in scored_evals if it.grounding_verdict == "partially_supported"
        )
        unsupported_count = sum(1 for it in scored_evals if it.grounding_verdict == "unsupported")
        contradicted_count = sum(
            1 for it in scored_evals if it.grounding_verdict == "contradicted"
        )

        claim_evals = [it for it in item_evals if it.item_kind == "claim"]
        total_claims = len(claim_evals)
        unsupported_claims_count = sum(
            1
            for it in claim_evals
            if it.evaluation_error is None
            and it.grounding_verdict in {"unsupported", "contradicted"}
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

        assertion_metrics = compute_assertion_metrics(item_evals)

        failing_item_ids = [it.item_id for it in item_evals if it.needs_revision]
        targets_met = (
            groundedness >= self.thresholds.min_groundedness
            and attribution_accuracy >= self.thresholds.min_attribution_accuracy
            and unsupported_claim_rate <= self.thresholds.max_unsupported_claim_rate
            and not evaluation_incomplete
        )
        passed_gate = targets_met and len(failing_item_ids) <= self.thresholds.max_failing_items
        passed_strict_gate = targets_met and not failing_item_ids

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
            contradicted_count=contradicted_count,
            total_claims=total_claims,
            unsupported_claims_count=unsupported_claims_count,
            total_citations=total_citations,
            valid_citations_count=valid_citations_count,
            groundedness=groundedness,
            attribution_accuracy=attribution_accuracy,
            unsupported_claim_rate=unsupported_claim_rate,
            total_assertions=assertion_metrics.total_assertions,
            partially_supported_assertions_count=(
                assertion_metrics.partially_supported_assertions_count
            ),
            unsupported_assertions_count=assertion_metrics.unsupported_assertions_count,
            contradicted_assertions_count=assertion_metrics.contradicted_assertions_count,
            unsupported_assertion_rate=assertion_metrics.unsupported_assertion_rate,
            not_fully_supported_assertion_rate=(
                assertion_metrics.not_fully_supported_assertion_rate
            ),
            assertion_citation_accuracy=assertion_metrics.assertion_citation_accuracy,
            ragas_faithfulness=ragas_overall,
            passed_gate=passed_gate,
            passed_strict_gate=passed_strict_gate,
            failing_item_ids=failing_item_ids,
            expected_items=total_items,
            scored_items_count=scored_items_count,
            failed_items_count=failed_items_count,
            judge_retry_count=judge_retry_count,
            evaluation_incomplete=evaluation_incomplete,
            max_workers=max_workers,
        )
