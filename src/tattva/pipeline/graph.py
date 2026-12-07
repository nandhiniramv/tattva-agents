"""Component 6 — LangGraph generation-evaluation-revision state machine.

Enforces the design's strict one-retry limit:
    generate -> retrieve -> evaluate -> quality_gate
      - pass                  -> publish
      - fail & revisions < 1  -> revise -> retrieve -> evaluate -> quality_gate
      - fail & revisions >= 1 -> flag_uncertain -> publish

In ``revise``, items whose only failure is an incomplete citation get the judge's supporting
passage added to their citations (``citation_repair``) instead of being rewritten; every
other failing item goes to the LLM reviser. Both kinds are re-judged. After that re-judge,
``keep_better`` puts back any item whose rewrite scored a worse verdict than the original
(``revision_guard``), so the single revision never makes an item worse.
"""

from __future__ import annotations

import os
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from tattva.evaluation.evaluator import JUDGE_PROMPT_VERSION, NotesEvaluator
from tattva.evaluation.models import EvaluationReport, ItemEvaluation
from tattva.evaluation.retriever import EvidenceRetriever
from tattva.gateway.models import Transcript
from tattva.indexing.models import Passage
from tattva.indexing.passages import PassageIndexer
from tattva.notes.generator import NotesGenerator
from tattva.notes.models import StructuredNote
from tattva.notes.prompts import PROMPT_VERSION
from tattva.observability import build_run_config
from tattva.pipeline.citation_repair import repair_citations
from tattva.pipeline.reviser import NoteReviser
from tattva.pipeline.revision_guard import keep_better_versions
from tattva.pipeline.state import TattvaState
from tattva.publishing.gdrive import DrivePublishResult, GoogleDrivePublisher
from tattva.publishing.injection import injection_suspects
from tattva.publishing.markdown import MarkdownPublisher

DEFAULT_LANGGRAPH_DB = "data/cache/langgraph_checkpoints.sqlite"


def new_run_id() -> str:
    """Return a short unique run ID used to isolate LangGraph threads per run."""
    return uuid.uuid4().hex[:12]


def build_thread_id(
    *,
    video_id: str,
    transcript_sha256: str,
    detail: str,
    generator_model: str,
    judge_model: str,
    run_id: str,
) -> str:
    """Build a LangGraph thread ID that is unique per run.

    ``revision_count`` and ``audit_log`` use additive reducers, so reusing a thread
    across runs (a retry, or concise after standard) would carry the previous run's
    revision count and stale evaluation forward and skip revision. Including the
    run ID guarantees every ``tattva-run`` starts from empty state.
    """

    def _slug(value: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "-", value)

    return ":".join(
        [
            video_id,
            transcript_sha256[:12],
            detail,
            _slug(generator_model),
            _slug(judge_model),
            run_id,
        ]
    )


def create_sqlite_checkpointer(
    db_path: str | os.PathLike[str] = DEFAULT_LANGGRAPH_DB,
) -> tuple[Any, sqlite3.Connection]:
    """Create a durable ``SqliteSaver`` checkpointer and return ``(saver, conn)``."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    return SqliteSaver(conn), conn


def flag_uncertain_items(
    note: StructuredNote,
    evaluation: EvaluationReport,
) -> StructuredNote:
    """Explicitly flag any items that still fail after bounded revision.

    Items the judge could not score (``evaluation_error``) are flagged as unverified rather
    than published silently.
    """
    eval_by_id = {it.item_id: it for it in evaluation.items}

    def reason(ev: ItemEvaluation) -> str:
        if ev.evaluation_error is not None:
            return "Not verified: the judge could not score this item; check it against the video."
        return ev.rationale

    flagged_ideas = []
    for idea in note.key_ideas:
        ev = eval_by_id.get(idea.id)
        if ev is not None and ev.needs_revision:
            flagged_ideas.append(
                idea.model_copy(update={"flagged": True, "flag_reason": reason(ev)})
            )
        else:
            flagged_ideas.append(idea)

    flagged_claims = []
    for claim in note.claims:
        ev = eval_by_id.get(claim.id)
        if ev is not None and ev.needs_revision:
            flagged_claims.append(
                claim.model_copy(update={"flagged": True, "flag_reason": reason(ev)})
            )
        else:
            flagged_claims.append(claim)

    flagged_summary = note.summary
    summary_ev = eval_by_id.get("summary")
    if summary_ev is not None and summary_ev.needs_revision:
        flagged_summary = f"{note.summary}\n\n[⚠️ Needs Verification: {reason(summary_ev)}]"

    return note.model_copy(
        update={
            "summary": flagged_summary,
            "key_ideas": flagged_ideas,
            "claims": flagged_claims,
        }
    )


def route_after_evaluation(
    evaluation: EvaluationReport, revision_count: int, max_revisions: int = 1
) -> Literal["publish", "revise", "flag_uncertain"]:
    """Where Pipeline B goes after an evaluation.

    Any failing item gets the one revision, even when the note already passes the gate
    (which allows one failing item); whatever still fails after it is flagged for the reader.
    """
    if evaluation.passed_gate and not evaluation.failing_item_ids:
        return "publish"
    if revision_count < max_revisions:
        return "revise"
    return "flag_uncertain"


def build_tattva_graph(
    *,
    generator: NotesGenerator,
    retriever: EvidenceRetriever,
    evaluator: NotesEvaluator,
    reviser: NoteReviser,
    publisher: MarkdownPublisher | None = None,
    gdrive_publisher: GoogleDrivePublisher | None = None,
    checkpointer: Any | None = None,
    transcript: Transcript | None = None,
    passages: list[Passage] | None = None,
    max_revisions: int = 1,
    citation_repair: bool = True,
    revision_guard: bool = True,
):
    """Build and compile the LangGraph state machine for Pipeline B."""
    if max_revisions < 0 or max_revisions > 1:
        raise ValueError("Tattva MVP enforces max_revisions in {0, 1}")
    md_publisher = publisher or MarkdownPublisher()

    def _resolve_passages(video_id: str) -> list[Passage]:
        if passages is not None:
            return passages
        return retriever.store.get_video_passages(video_id)

    def generate_node(state: TattvaState) -> dict:
        if "draft" in state and state["draft"] is not None:
            draft = state["draft"].model_copy(update={"pipeline_mode": "pipeline_b"})
            source = "reused"
        else:
            if transcript is None:
                raise ValueError(
                    "generate_node requires either an initial_draft in state or transcript."
                )
            draft = generator.generate(transcript, _resolve_passages(state["video_id"]))
            draft = draft.model_copy(update={"pipeline_mode": "pipeline_b"})
            source = "generated"
        return {
            "draft": draft,
            "audit_log": [f"generate:{source}"],
        }

    def retrieve_node(state: TattvaState) -> dict:
        bundle = retriever.retrieve_for_note(state["draft"])
        revised_ids = state.get("revised_item_ids") or []
        if (
            "summary" in revised_ids
            and state.get("evidence") is not None
            and state.get("evaluation") is not None
            and hasattr(retriever, "merge_revised_summary_bundle")
        ):
            bundle = retriever.merge_revised_summary_bundle(
                fresh_bundle=bundle,
                previous_bundle=state["evidence"],
                previous_evaluation=state["evaluation"],
                revised_summary=state["draft"].summary,
            )
        return {
            "evidence": bundle,
            "audit_log": [f"retrieve:{len(bundle.items)}"],
        }

    def evaluate_node(state: TattvaState) -> dict:
        video_passages = _resolve_passages(state["video_id"])
        duration = state.get("duration_seconds")
        revised_ids = state.get("revised_item_ids")
        report = evaluator.evaluate(
            state["draft"],
            state["evidence"],
            video_passages=video_passages,
            video_duration_seconds=duration,
            previous_evaluation=state.get("evaluation") if revised_ids else None,
            only_item_ids=set(revised_ids) if revised_ids else None,
        )
        return {
            "evaluation": report,
            "audit_log": [f"evaluate:groundedness={report.groundedness:.3f}"],
        }

    def revise_node(state: TattvaState) -> dict:
        prev_eval = state["evaluation"]
        # Items the judge could not score (e.g. a 429) have no feedback to revise from, so
        # they keep their text and are only re-judged; judged failures are revised.
        unscored_ids = [it.item_id for it in prev_eval.items if it.evaluation_error is not None]
        draft, repaired_ids = state["draft"], []
        if citation_repair:
            # Accurate items that only missed a citation: add the judge's supporting passage.
            draft, repaired_ids = repair_citations(draft, state["evidence"], prev_eval.items)
        skip = set(unscored_ids) | set(repaired_ids)
        revise_ids = [
            it.item_id
            for it in prev_eval.items
            if it.needs_revision and it.evaluation_error is None and it.item_id not in skip
        ]
        reviser_eval = prev_eval.model_copy(
            update={
                "items": [
                    it.model_copy(update={"needs_revision": False}) if it.item_id in skip else it
                    for it in prev_eval.items
                ]
            }
        )
        revised = reviser.revise(draft, state["evidence"], reviser_eval)
        audit = [f"revise:{','.join(revise_ids)}"]
        if repaired_ids:
            audit.append(f"repair_citations:{','.join(repaired_ids)}")
        if unscored_ids:
            audit.append(f"rejudge_unscored:{','.join(unscored_ids)}")
        return {
            "draft": revised,
            "pre_revision_draft": state["draft"],
            "pre_revision_evidence": state["evidence"],
            "pre_revision_evaluation": prev_eval,
            "revision_count": 1,  # operator.add reducer increments total
            # Items to re-judge next: revised, citation-repaired and unscored ones.
            "revised_item_ids": revise_ids + repaired_ids + unscored_ids,
            "audit_log": audit,
        }

    def keep_better_node(state: TattvaState) -> dict:
        revised_ids = state.get("revised_item_ids") or []
        before = state.get("pre_revision_evaluation")
        if not revision_guard or before is None or not revised_ids:
            return {"audit_log": []}
        note, evidence, merged, restored = keep_better_versions(
            note_before=state["pre_revision_draft"],
            note_after=state["draft"],
            evidence_before=state["pre_revision_evidence"],
            evidence_after=state["evidence"],
            eval_before=before,
            eval_after=state["evaluation"],
            revised_ids=revised_ids,
        )
        if not restored:
            return {"audit_log": []}
        # Rebuild the totals from the merged per-item results; every item carries forward,
        # so this makes no judge calls.
        report = evaluator.evaluate(
            note,
            evidence,
            video_passages=_resolve_passages(state["video_id"]),
            video_duration_seconds=state.get("duration_seconds"),
            previous_evaluation=merged,
            only_item_ids=set(),
        )
        return {
            "draft": note,
            "evidence": evidence,
            "evaluation": report,
            "audit_log": [
                f"keep_original:{','.join(restored)}",
                f"evaluate:groundedness={report.groundedness:.3f}",
            ],
        }

    def flag_uncertain_node(state: TattvaState) -> dict:
        flagged = flag_uncertain_items(state["draft"], state["evaluation"])
        flagged_ids = state["evaluation"].failing_item_ids
        return {
            "draft": flagged,
            "audit_log": [f"flag:{','.join(flagged_ids)}"],
        }

    def publish_node(state: TattvaState) -> dict:
        final_note = state["draft"]
        evaluation = state["evaluation"]
        # Warn (never block) on items that rely on instruction-like transcript text.
        suspects = injection_suspects(final_note, _resolve_passages(state["video_id"]))
        md = md_publisher.render(final_note, evaluation, injection_suspects=suspects)
        gdrive_res: DrivePublishResult | None = None
        audit = ["publish:done"]
        if gdrive_publisher is not None and evaluation.evaluation_incomplete:
            # Guardrail: never share a note externally when some items were not checked.
            audit.append("publish:gdrive_skipped_incomplete_evaluation")
        elif gdrive_publisher is not None:
            desc = (
                f"mode={final_note.pipeline_mode} | "
                f"sha256={final_note.transcript_sha256[:12]} | "
                f"groundedness={evaluation.groundedness:.1%} | "
                f"attribution={evaluation.attribution_accuracy:.1%}"
            )
            gdrive_res = gdrive_publisher.publish(
                video_id=final_note.video_id,
                title=final_note.title or final_note.video_id,
                markdown_content=md,
                description=desc,
            )
        if suspects:
            audit.append(f"injection_suspects:{','.join(s.item_id for s in suspects)}")
        return {
            "final_note": final_note,
            "published_markdown": md,
            "injection_suspect_ids": [s.item_id for s in suspects],
            "gdrive_result": gdrive_res,
            "audit_log": audit,
        }

    def quality_gate(state: TattvaState) -> Literal["publish", "revise", "flag_uncertain"]:
        return route_after_evaluation(
            state["evaluation"], state.get("revision_count", 0), max_revisions
        )

    graph = StateGraph(TattvaState)
    graph.add_node("generate", generate_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("evaluate", evaluate_node)
    graph.add_node("keep_better", keep_better_node)
    graph.add_node("revise", revise_node)
    graph.add_node("flag_uncertain", flag_uncertain_node)
    graph.add_node("publish", publish_node)

    graph.add_edge(START, "generate")
    graph.add_edge("generate", "retrieve")
    graph.add_edge("retrieve", "evaluate")
    graph.add_edge("evaluate", "keep_better")
    graph.add_conditional_edges(
        "keep_better",
        quality_gate,
        {
            "publish": "publish",
            "revise": "revise",
            "flag_uncertain": "flag_uncertain",
        },
    )
    graph.add_edge("revise", "retrieve")
    graph.add_edge("flag_uncertain", "publish")
    graph.add_edge("publish", END)

    return graph.compile(checkpointer=checkpointer)


class TattvaPipeline:
    """High-level runner for Baseline A and Pipeline B (LangGraph)."""

    def __init__(
        self,
        *,
        generator: NotesGenerator,
        retriever: EvidenceRetriever,
        evaluator: NotesEvaluator,
        reviser: NoteReviser,
        publisher: MarkdownPublisher | None = None,
        gdrive_publisher: GoogleDrivePublisher | None = None,
        checkpointer: Any | None = None,
        citation_repair: bool = True,
        revision_guard: bool = True,
    ):
        self.generator = generator
        self.retriever = retriever
        self.evaluator = evaluator
        self.reviser = reviser
        self.publisher = publisher or MarkdownPublisher()
        self.gdrive_publisher = gdrive_publisher
        self.checkpointer = checkpointer
        self.citation_repair = citation_repair
        self.revision_guard = revision_guard

    def run_baseline_a(
        self,
        transcript: Transcript,
        passages: list[Passage] | None = None,
        *,
        draft: StructuredNote | None = None,
    ) -> TattvaState:
        """One-shot Baseline A: generate (or reuse draft), retrieve & score, publish."""
        resolved_passages = (
            passages if passages is not None else PassageIndexer().build(transcript)
        )
        note = draft or self.generator.generate(transcript, resolved_passages)
        note = note.model_copy(update={"pipeline_mode": "baseline_a", "revision_count": 0})
        evidence = self.retriever.retrieve_for_note(note)
        evaluation = self.evaluator.evaluate(
            note,
            evidence,
            video_passages=resolved_passages,
            video_duration_seconds=transcript.duration_seconds,
        )
        suspects = injection_suspects(note, resolved_passages)
        md = self.publisher.render(note, evaluation, injection_suspects=suspects)
        return TattvaState(
            video_id=transcript.video_id,
            transcript_sha256=transcript.content_sha256,
            duration_seconds=transcript.duration_seconds,
            draft=note,
            evidence=evidence,
            evaluation=evaluation,
            revision_count=0,
            final_note=note,
            published_markdown=md,
            injection_suspect_ids=[s.item_id for s in suspects],
            gdrive_result=None,
            audit_log=["baseline_a:done"],
        )

    def run_pipeline_b(
        self,
        transcript: Transcript,
        passages: list[Passage] | None = None,
        *,
        initial_draft: StructuredNote | None = None,
        thread_id: str | None = None,
        run_id: str | None = None,
    ) -> TattvaState:
        """Full LangGraph Pipeline B with bounded 1-retry revision and flagging."""
        resolved_passages = (
            passages if passages is not None else PassageIndexer().build(transcript)
        )
        graph = build_tattva_graph(
            generator=self.generator,
            retriever=self.retriever,
            evaluator=self.evaluator,
            reviser=self.reviser,
            publisher=self.publisher,
            gdrive_publisher=self.gdrive_publisher,
            checkpointer=self.checkpointer,
            transcript=transcript,
            passages=resolved_passages,
            citation_repair=self.citation_repair,
            revision_guard=self.revision_guard,
        )
        resolved_thread = thread_id or build_thread_id(
            video_id=transcript.video_id,
            transcript_sha256=transcript.content_sha256,
            detail=str(getattr(self.generator, "default_detail", "standard")),
            generator_model=self.generator.llm_client.model,
            judge_model=self.evaluator.llm_client.model,
            run_id=run_id or new_run_id(),
        )
        initial_state: TattvaState = {
            "thread_id": resolved_thread,
            "video_id": transcript.video_id,
            "transcript_sha256": transcript.content_sha256,
            "duration_seconds": transcript.duration_seconds,
            "revision_count": 0,
            "audit_log": [],
        }
        if initial_draft is not None:
            initial_state["draft"] = initial_draft

        config = build_run_config(
            video_id=transcript.video_id,
            pipeline_mode="pipeline_b",
            transcript_sha256=transcript.content_sha256,
            model_name=self.generator.llm_client.model,
            judge_model=self.evaluator.llm_client.model,
            prompt_version=PROMPT_VERSION,
            judge_prompt_version=JUDGE_PROMPT_VERSION,
            thread_id=resolved_thread,
            recursion_limit=12,  # longest path is 10 nodes (one revision)
        )
        return graph.invoke(initial_state, config=config)
