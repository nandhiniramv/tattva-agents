"""Component 7 — Markdown publisher (validated note + provenance + score report)."""

from __future__ import annotations

from pathlib import Path

from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import EvaluationReport, gate_status
from tattva.gateway.models import format_timestamp
from tattva.notes.models import Citation, StructuredNote


def _format_citations(citations: list[Citation]) -> str:
    links = [f"[{format_timestamp(c.start_seconds)}]({c.timestamp_url})" for c in citations]
    return ", ".join(links)


class MarkdownPublisher:
    """Render a ``StructuredNote`` and optional ``EvaluationReport`` into Markdown."""

    def render(
        self,
        note: StructuredNote,
        evaluation: EvaluationReport | None = None,
    ) -> str:
        title = note.title or note.video_id
        channel = note.channel or "Unknown"
        lines: list[str] = [
            f"# {title}",
            "",
            (
                f"**Channel:** {channel} | "
                f"**Source:** [YouTube]({note.source_url}) | "
                f"**Mode:** `{note.pipeline_mode}` | "
                f"**Revisions:** {note.revision_count} | "
                f"**Model:** `{note.model_name}`"
            ),
        ]
        if evaluation is not None:
            gate = "PASS" if gate_status(evaluation).passed else "FLAGGED"
            if gate == "PASS" and evaluation.failing_item_ids:
                n = len(evaluation.failing_item_ids)
                gate = f"PASS, {n} item{'s' if n > 1 else ''} to verify"
            unsupported = compute_assertion_metrics(evaluation.items).unsupported_assertion_rate
            lines.append(
                f"**Quality Gate:** `{gate}` | "
                f"**Groundedness:** {evaluation.groundedness:.1%} | "
                f"**Attribution Accuracy:** {evaluation.attribution_accuracy:.1%} | "
                f"**Unsupported Assertions:** {unsupported:.1%}"
            )
            if evaluation.evaluation_incomplete:
                unscored = [it.item_id for it in evaluation.items if it.evaluation_error]
                lines.extend(
                    [
                        "",
                        f"> ⚠️ **Evaluation incomplete:** {len(unscored)} of "
                        f"{evaluation.total_items} item(s) could not be checked by the judge "
                        f"({', '.join(unscored)}). Treat them as unverified; this note did not "
                        "pass the quality gate.",
                    ]
                )
            if evaluation.ragas_faithfulness is not None:
                lines.append(f"**Ragas Faithfulness:** {evaluation.ragas_faithfulness:.4f}")

        lines.extend(["", "## Summary", "", note.summary, "", "## Key Ideas", ""])

        flagged_items: list[tuple[str, str, str, str]] = []
        for idea in note.key_ideas:
            hedge = " *(hedged)*" if idea.speaker_hedging else ""
            flag_tag = " `⚠️ Needs verification`" if idea.flagged else ""
            cites = _format_citations(idea.citations)
            lines.append(f"- **{idea.title}**: {idea.summary}{hedge}{flag_tag} ({cites})")
            if idea.flagged:
                flagged_items.append(
                    (
                        idea.id,
                        f"{idea.title}: {idea.summary}",
                        cites,
                        idea.flag_reason or "Uncertain grounding after revision.",
                    )
                )

        lines.extend(["", "## Attributed Claims", ""])
        for claim in note.claims:
            hedge = " *(hedged)*" if claim.speaker_hedging else ""
            flag_tag = " `⚠️ Needs verification`" if claim.flagged else ""
            cites = _format_citations(claim.citations)
            lines.append(f"- {claim.statement}{hedge}{flag_tag} ({cites})")
            if claim.flagged:
                flagged_items.append(
                    (
                        claim.id,
                        claim.statement,
                        cites,
                        claim.flag_reason or "Uncertain grounding after revision.",
                    )
                )

        if flagged_items:
            lines.extend(
                [
                    "",
                    "## ⚠️ Needs Verification",
                    "",
                    "The following statements remained uncertain after bounded revision and "
                    "should be checked against the linked video timestamps:",
                    "",
                ]
            )
            for item_id, stmt, cites, reason in flagged_items:
                lines.append(f"- **{item_id}** ({cites}): {stmt}")
                lines.append(f"  - *Reason:* {reason}")

        lines.extend(
            [
                "",
                "---",
                "",
                "## Provenance & Evaluation",
                "",
                f"- **Video ID:** `{note.video_id}`",
                f"- **Transcript SHA-256:** `{note.transcript_sha256}`",
                f"- **Prompt Version:** `{note.prompt_version}`",
                f"- **Generated At:** `{note.generated_at.isoformat()}`",
            ]
        )
        if evaluation is not None:
            lines.extend(
                [
                    f"- **Judge Model:** `{evaluation.judge_model}` "
                    f"(prompt `{evaluation.judge_prompt_version}`)",
                    f"- **Supported Items:** {evaluation.supported_count}/{evaluation.total_items} "
                    f"(partial={evaluation.partially_supported_count}, "
                    f"unsupported={evaluation.unsupported_count})",
                    f"- **Valid Citations:** "
                    f"{evaluation.valid_citations_count}/{evaluation.total_citations}",
                ]
            )
        return "\n".join(lines) + "\n"

    def write(
        self,
        out_path: Path,
        note: StructuredNote,
        evaluation: EvaluationReport | None = None,
    ) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(self.render(note, evaluation), encoding="utf-8")
        return out_path
