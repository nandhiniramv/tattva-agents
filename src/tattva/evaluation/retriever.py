"""Component 4 — Evidence retriever over the Chroma passage store.

For every key idea and attributed claim in a ``StructuredNote``, resolves any
cited passage IDs directly from Chroma and queries top-k semantically similar
passages scoped strictly to the same ``video_id``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Protocol

from tattva.evaluation.models import EvidenceBundle, EvidenceItem
from tattva.indexing.models import Passage, PassageMatch
from tattva.notes.models import StructuredNote
from tattva.observability import traceable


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
    ):
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if max_distance is not None and max_distance <= 0:
            raise ValueError("max_distance must be > 0")
        self.store = store
        self.top_k = top_k
        self.max_distance = max_distance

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
        item_kind: Literal["idea", "claim"] = "claim",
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
        return self._retrieve_item(
            video_id=video_id,
            item_id=item_id,
            item_kind=item_kind,
            statement=statement,
            cited_passage_ids=list(cited_passage_ids),
            by_id=by_id,
            effective_k=min(k, len(video_passages)),
        )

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
