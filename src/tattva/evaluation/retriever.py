"""Component 4 — Evidence retriever over the Chroma passage store.

For every key idea and attributed claim in a ``StructuredNote``, resolves any
cited passage IDs directly from Chroma and queries top-k semantically similar
passages scoped strictly to the same ``video_id``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal, Protocol

from tattva.evaluation.models import EvidenceBundle, EvidenceItem
from tattva.indexing.models import Passage, PassageMatch
from tattva.notes.models import StructuredNote
from tattva.observability import traceable

if TYPE_CHECKING:
    from tattva.evaluation.models import EvaluationReport, ItemEvaluation

_SUMMARY_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "then",
        "also",
        "video",
        "covers",
        "explains",
        "describes",
        "discusses",
        "notes",
        "outlines",
        "starts",
        "moves",
        "finishes",
        "including",
        "using",
        "through",
        "how",
        "are",
        "was",
        "were",
        "its",
        "all",
    }
)


class EvidenceStore(Protocol):
    """Minimal store interface satisfied by ``ChromaPassageStore``."""

    def get_video_passages(self, video_id: str) -> list[Passage]: ...

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        video_id: str | None = None,
    ) -> list[PassageMatch]: ...


class EvidenceRetriever:
    """Retrieve supporting transcript passages from Chroma for note verification."""

    def __init__(
        self,
        store: EvidenceStore,
        *,
        top_k: int = 3,
        max_distance: float | None = 0.90,
        summary_max_passages: int = 15,
    ):
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if max_distance is not None and max_distance <= 0:
            raise ValueError("max_distance must be > 0")
        if summary_max_passages < 1:
            raise ValueError("summary_max_passages must be at least 1")
        self.store = store
        self.top_k = top_k
        self.max_distance = max_distance
        self.summary_max_passages = summary_max_passages

    @traceable(name="evaluation.retrieve", run_type="retriever")
    def retrieve_for_note(
        self,
        note: StructuredNote,
        *,
        top_k: int | None = None,
    ) -> EvidenceBundle:
        """Retrieve supporting passages for every key idea and claim in ``note``."""
        k = top_k if top_k is not None else self.top_k
        if k < 1:
            raise ValueError("top_k must be at least 1")

        video_passages = self.store.get_video_passages(note.video_id)
        if not video_passages:
            raise ValueError(
                f"No indexed passages found in store for video {note.video_id!r}. "
                "Run `tattva-indexer` on the cached transcript first."
            )
        by_id = {p.id: p for p in video_passages}
        effective_k = min(k, len(video_passages))

        items: list[EvidenceItem] = []
        if note.summary.strip():
            items.append(
                self._retrieve_summary(
                    video_id=note.video_id,
                    item_id="summary",
                    statement=note.summary,
                    per_query_k=min(max(k, 3), len(video_passages)),
                    pool_cap=min(self.summary_max_passages, len(video_passages)),
                )
            )
        for idea in note.key_ideas:
            query = f"{idea.title}: {idea.summary}"
            items.append(
                self._retrieve_item(
                    video_id=note.video_id,
                    item_id=idea.id,
                    item_kind="idea",
                    statement=query,
                    cited_passage_ids=[c.passage_id for c in idea.citations],
                    by_id=by_id,
                    effective_k=effective_k,
                )
            )
        for claim in note.claims:
            items.append(
                self._retrieve_item(
                    video_id=note.video_id,
                    item_id=claim.id,
                    item_kind="claim",
                    statement=claim.statement,
                    cited_passage_ids=[c.passage_id for c in claim.citations],
                    by_id=by_id,
                    effective_k=effective_k,
                )
            )

        return EvidenceBundle(
            video_id=note.video_id,
            transcript_sha256=note.transcript_sha256,
            top_k=k,
            items=items,
        )

    def retrieve_for_statement(
        self,
        video_id: str,
        statement: str,
        *,
        item_id: str = "ad-hoc",
        item_kind: Literal["summary", "idea", "claim"] = "claim",
        cited_passage_ids: Sequence[str] = (),
        top_k: int | None = None,
    ) -> EvidenceItem:
        """Retrieve supporting evidence for a single statement."""
        k = top_k if top_k is not None else self.top_k
        if k < 1:
            raise ValueError("top_k must be at least 1")
        video_passages = self.store.get_video_passages(video_id)
        if not video_passages:
            raise ValueError(
                f"No indexed passages found in store for video {video_id!r}. "
                "Run `tattva-indexer` on the cached transcript first."
            )
        by_id = {p.id: p for p in video_passages}
        if item_kind == "summary":
            return self._retrieve_summary(
                video_id=video_id,
                item_id=item_id,
                statement=statement,
                per_query_k=min(max(k, 3), len(video_passages)),
                pool_cap=min(self.summary_max_passages, len(video_passages)),
            )
        return self._retrieve_item(
            video_id=video_id,
            item_id=item_id,
            item_kind=item_kind,
            statement=statement,
            cited_passage_ids=list(cited_passage_ids),
            by_id=by_id,
            effective_k=min(k, len(video_passages)),
        )

    @staticmethod
    def _split_summary_queries(summary: str) -> list[str]:
        """Split a summary into sentence/clause queries for multi-topic coverage."""
        text = " ".join(summary.split())
        if not text:
            return []
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        clauses: list[str] = []
        for sent in sentences:
            parts = re.split(
                r";\s+|(?<=\))\s+to\s+|\s+and\s+(?=(?:finishes|notes|explains|describes|covers|"
                r"outlines|refines|highlights|discusses)\b)|,\s+(?:while|whereas|but)\s+|"
                r",\s+and\s+(?=(?:\S+\s+){2,})",
                sent,
            )
            for part in parts:
                cleaned = part.strip(" ,.")
                if not cleaned:
                    continue
                paren = re.search(r"\(([^)]+)\)", cleaned)
                if paren:
                    items = [x.strip() for x in paren.group(1).split(",") if x.strip()]
                    if len(items) >= 3:
                        prefix = cleaned[: paren.start()].strip(" ,.")
                        if prefix:
                            clauses.append(prefix)
                        for idx in range(0, len(items), 2):
                            clauses.append(", ".join(items[idx : idx + 2]))
                        continue
                if cleaned.count(",") >= 2:
                    raw_items = [
                        re.sub(r"^(?:and|or)\s+", "", x.strip())
                        for x in cleaned.split(",")
                        if x.strip()
                    ]
                    if len(raw_items) >= 3:
                        for idx in range(0, len(raw_items), 2):
                            clauses.append(", ".join(raw_items[idx : idx + 2]))
                        continue
                clauses.append(cleaned)

        seen: set[str] = set()
        return [c for c in clauses if not (c in seen or seen.add(c))]

    def _retrieve_summary(
        self,
        *,
        video_id: str,
        item_id: str,
        statement: str,
        per_query_k: int,
        pool_cap: int,
    ) -> EvidenceItem:
        """Retrieve a bounded, round-robin evidence pool across summary sentences/clauses."""
        queries = self._split_summary_queries(statement) or [statement.strip()]
        per_query_matches = [
            self.store.search(query, top_k=per_query_k, video_id=video_id)
            for query in queries
        ]

        retrieved_matches: list[PassageMatch] = []
        seen_ids: set[str] = set()
        for rank in range(per_query_k):
            for matches in per_query_matches:
                if rank >= len(matches):
                    continue
                match = matches[rank]
                if match.passage.id in seen_ids:
                    continue
                seen_ids.add(match.passage.id)
                retrieved_matches.append(match)
                if len(retrieved_matches) >= pool_cap:
                    break
            if len(retrieved_matches) >= pool_cap:
                break

        if self.max_distance is not None:
            confident_matches = [
                m for m in retrieved_matches if m.distance <= self.max_distance
            ]
        else:
            confident_matches = list(retrieved_matches)

        evidence_passages = [m.passage for m in confident_matches[:pool_cap]]
        return EvidenceItem(
            item_id=item_id,
            item_kind="summary",
            statement=statement,
            cited_passage_ids=[],
            cited_passages=[],
            missing_cited_ids=[],
            retrieved_matches=retrieved_matches,
            evidence_passages=evidence_passages,
            citation_in_top_k=False,
            low_confidence=not evidence_passages,
        )

    @staticmethod
    def _content_tokens(text: str) -> set[str]:
        tokens = set(re.findall(r"[a-z0-9]{2,}", text.lower()))
        return tokens - _SUMMARY_STOPWORDS

    @classmethod
    def _assertion_retained_in_summary(
        cls,
        assertion_text: str,
        revised_summary: str,
    ) -> bool:
        a_tokens = cls._content_tokens(assertion_text)
        if not a_tokens:
            return False
        s_tokens = cls._content_tokens(revised_summary)
        overlap = len(a_tokens & s_tokens)
        if len(a_tokens) <= 2:
            return overlap >= 1
        return (overlap / len(a_tokens)) >= 0.4 or overlap >= 2

    def merge_revised_summary_evidence(
        self,
        *,
        fresh_item: EvidenceItem,
        previous_item: EvidenceItem | None,
        previous_evaluation: ItemEvaluation | None,
        revised_summary: str,
    ) -> EvidenceItem:
        """Preserve pre-revision passages for retained assertions within the summary cap."""
        if previous_item is None or not previous_item.evidence_passages:
            return fresh_item

        pool_cap = self.summary_max_passages
        prev_by_id = {p.id: p for p in previous_item.evidence_passages}
        prioritized_ids: list[str] = []
        seen_prio: set[str] = set()

        def _add_prio(pid: str) -> None:
            if pid in prev_by_id and pid not in seen_prio:
                seen_prio.add(pid)
                prioritized_ids.append(pid)

        if previous_evaluation is not None and previous_evaluation.assertions:
            for target_status in ("supported", "partially_supported"):
                for assertion in previous_evaluation.assertions:
                    if assertion.status == target_status and self._assertion_retained_in_summary(
                        assertion.assertion_text, revised_summary
                    ):
                        for pid in assertion.supporting_passage_ids:
                            _add_prio(pid)
            for assertion in previous_evaluation.assertions:
                if assertion.status not in (
                    "supported",
                    "partially_supported",
                ) and self._assertion_retained_in_summary(
                    assertion.assertion_text, revised_summary
                ):
                    for pid in assertion.supporting_passage_ids:
                        _add_prio(pid)

        if previous_evaluation is not None:
            for pid in previous_evaluation.best_supporting_passage_ids:
                passage = prev_by_id.get(pid)
                if passage is not None and self._assertion_retained_in_summary(
                    passage.text, revised_summary
                ):
                    _add_prio(pid)

        if not prioritized_ids:
            return fresh_item

        fresh_passages = list(fresh_item.evidence_passages)
        novel_fresh = [p for p in fresh_passages if p.id not in seen_prio]
        reserved_fresh = min(3, len(novel_fresh)) if pool_cap >= 4 and novel_fresh else 0
        max_retained = max(1, pool_cap - reserved_fresh)

        merged: list[Passage] = []
        included_ids: set[str] = set()
        for pid in prioritized_ids[:max_retained]:
            merged.append(prev_by_id[pid])
            included_ids.add(pid)

        for passage in fresh_passages:
            if len(merged) >= pool_cap:
                break
            if passage.id not in included_ids:
                included_ids.add(passage.id)
                merged.append(passage)

        return fresh_item.model_copy(
            update={
                "evidence_passages": merged,
                "low_confidence": not merged,
            }
        )

    def merge_revised_summary_bundle(
        self,
        *,
        fresh_bundle: EvidenceBundle,
        previous_bundle: EvidenceBundle,
        previous_evaluation: EvaluationReport,
        revised_summary: str,
    ) -> EvidenceBundle:
        """Return ``fresh_bundle`` with the ``summary`` item merged with retained evidence."""
        prev_ev_by_id = previous_bundle.by_item_id()
        prev_eval_by_id = {item.item_id: item for item in previous_evaluation.items}
        prev_summary_ev = prev_ev_by_id.get("summary")
        prev_summary_eval = prev_eval_by_id.get("summary")

        updated_items: list[EvidenceItem] = []
        for item in fresh_bundle.items:
            if item.item_id == "summary":
                updated_items.append(
                    self.merge_revised_summary_evidence(
                        fresh_item=item,
                        previous_item=prev_summary_ev,
                        previous_evaluation=prev_summary_eval,
                        revised_summary=revised_summary,
                    )
                )
            else:
                updated_items.append(item)
        return fresh_bundle.model_copy(update={"items": updated_items})

    def _retrieve_item(
        self,
        *,
        video_id: str,
        item_id: str,
        item_kind: Literal["idea", "claim"],
        statement: str,
        cited_passage_ids: list[str],
        by_id: dict[str, Passage],
        effective_k: int,
    ) -> EvidenceItem:
        cited_passages: list[Passage] = []
        missing_ids: list[str] = []
        seen_cited: set[str] = set()
        for pid in cited_passage_ids:
            if pid in seen_cited:
                continue
            seen_cited.add(pid)
            passage = by_id.get(pid)
            if passage is not None:
                cited_passages.append(passage)
            else:
                missing_ids.append(pid)

        matches = self.store.search(statement, top_k=effective_k, video_id=video_id)
        retrieved_ids = {m.passage.id for m in matches}
        citation_in_top_k = bool(seen_cited & retrieved_ids)

        if self.max_distance is not None:
            confident_matches = [m for m in matches if m.distance <= self.max_distance]
        else:
            confident_matches = list(matches)
        low_confidence = not cited_passages and not confident_matches

        # Deduplicated union: cited passages first, then confident semantic matches.
        evidence_passages: list[Passage] = list(cited_passages)
        included_ids = {p.id for p in evidence_passages}
        for match in confident_matches:
            if match.passage.id not in included_ids:
                included_ids.add(match.passage.id)
                evidence_passages.append(match.passage)

        return EvidenceItem(
            item_id=item_id,
            item_kind=item_kind,
            statement=statement,
            cited_passage_ids=cited_passage_ids,
            cited_passages=cited_passages,
            missing_cited_ids=missing_ids,
            retrieved_matches=matches,
            evidence_passages=evidence_passages,
            citation_in_top_k=citation_in_top_k,
            low_confidence=low_confidence,
        )
