"""Component 7 — Markdown publisher (validated note + provenance + score report).

All model-written text goes through :mod:`tattva.publishing.sanitize`, so a planted link,
image or heading in a note cannot render; citation links are built in code.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import EvaluationReport
from tattva.gateway.models import format_timestamp
from tattva.notes.models import Citation, StructuredNote
from tattva.publishing.injection import InjectionSuspect
from tattva.publishing.sanitize import clean_block, clean_inline


def _format_citations(citations: list[Citation]) -> str:
    links = [f"[{format_timestamp(c.start_seconds)}]({c.timestamp_url})" for c in citations]
    return ", ".join(links)


class MarkdownPublisher:
    """Render a ``StructuredNote`` and optional ``EvaluationReport`` into Markdown."""

    def render(
        self,
        note: StructuredNote,
        evaluation: EvaluationReport | None = None,
        *,
        injection_suspects: Sequence[InjectionSuspect] = (),
    ) -> str:
        title = clean_inline(note.title or note.video_id, max_chars=200)
        channel = clean_inline(note.channel or "Unknown", max_chars=200)
        suspect_by_id = {s.item_id: s for s in injection_suspects}
        inj_tag = " `⚠️ Possible prompt injection`"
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
            # As stored by the evaluator, under the thresholds the run used.
            gate = "PASS" if evaluation.passed_gate else "FLAGGED"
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

        if injection_suspects:
            lines.extend(
                [
                    "",
                    "> ⚠️ **Possible prompt injection:** the video contains text that reads like "
                    "instructions to an AI. It was treated as data, but check the items marked "
                    "below against the video (see *Possible Prompt Injection*).",
                ]
            )

        summary_tag = inj_tag if "summary" in suspect_by_id else ""
        lines.extend(
            ["", f"## Summary{summary_tag}", "", clean_block(note.summary), "", "## Key Ideas", ""]
        )

        flagged_items: list[tuple[str, str, str, str]] = []
        for idea in note.key_ideas:
            hedge = " *(hedged)*" if idea.speaker_hedging else ""
            flag_tag = " `⚠️ Needs verification`" if idea.flagged else ""
            flag_tag += inj_tag if idea.id in suspect_by_id else ""
            cites = _format_citations(idea.citations)
            idea_title, idea_summary = clean_inline(idea.title), clean_inline(idea.summary)
            lines.append(f"- **{idea_title}**: {idea_summary}{hedge}{flag_tag} ({cites})")
            if idea.flagged:
                flagged_items.append(
                    (
                        idea.id,
                        f"{idea_title}: {idea_summary}",
                        cites,
                        clean_inline(idea.flag_reason or "Uncertain grounding after revision."),
                    )
                )

        lines.extend(["", "## Attributed Claims", ""])
        for claim in note.claims:
            hedge = " *(hedged)*" if claim.speaker_hedging else ""
            flag_tag = " `⚠️ Needs verification`" if claim.flagged else ""
            flag_tag += inj_tag if claim.id in suspect_by_id else ""
            cites = _format_citations(claim.citations)
            statement = clean_inline(claim.statement)
            lines.append(f"- {statement}{hedge}{flag_tag} ({cites})")
            if claim.flagged:
                flagged_items.append(
                    (
                        claim.id,
                        statement,
                        cites,
                        clean_inline(claim.flag_reason or "Uncertain grounding after revision."),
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

        if injection_suspects:
            lines.extend(
                [
                    "",
                    "## ⚠️ Possible Prompt Injection",
                    "",
                    "These items rely on transcript passages that contain instruction-like text. "
                    "The text was fenced as data in every prompt; check the items against the "
                    "linked timestamps:",
                    "",
                ]
            )
            for suspect in injection_suspects:
                lines.append(f"- **{suspect.item_id}**: {suspect.reason}")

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
        *,
        injection_suspects: Sequence[InjectionSuspect] = (),
    ) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            self.render(note, evaluation, injection_suspects=injection_suspects),
            encoding="utf-8",
        )
        return out_path
