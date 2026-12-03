"""Golden reference annotations and Key-idea coverage evaluator (design doc §6-7)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from tattva.gateway.models import Transcript
from tattva.llm.client import LLMClient, LLMMessage
from tattva.notes.models import StructuredNote
from tattva.observability import traceable

_COVERAGE_SYSTEM_PROMPT = """You are Tattva's benchmark coverage judge.
Given ONE gold-standard key idea annotated by a human reviewer and the full set of
generated note items (summary, key ideas, and claims), determine whether the note
faithfully captured that key idea.

Rules:
1. Set "captured": true if the note clearly communicates the core concept of the
   gold-standard idea (even if phrased differently).
2. Set "captured": false if the idea is missing or its core meaning is distorted.
3. In "matched_item_id", return the ID of the matching note item (e.g. "idea-2",
   "claim-1", or "summary"), or null if not captured.
4. Return ONLY a single valid JSON object (no markdown or prose):
{
  "captured": true | false,
  "matched_item_id": "idea-1" | null,
  "rationale": "1 concise sentence."
}"""


class GoldenKeyIdea(BaseModel):
    id: str = Field(min_length=1)
    idea: str = ""
    start_seconds: float | None = Field(default=None, ge=0)
    end_seconds: float | None = Field(default=None, ge=0)
    timestamp_url: str | None = None


class GoldenClaim(BaseModel):
    id: str = Field(min_length=1)
    claim: str = ""
    start_seconds: float | None = Field(default=None, ge=0)
    end_seconds: float | None = Field(default=None, ge=0)
    timestamp_url: str | None = None


class VideoAnnotation(BaseModel):
    """Human-reviewed reference set (10 key ideas + 5 factual claims) for one video."""

    video_id: str = Field(min_length=1)
    title: str | None = None
    channel: str | None = None
    canonical_url: str
    duration_seconds: float = Field(ge=0)
    annotators: list[str] = Field(default_factory=lambda: ["Nandhini", "Srividhya"])
    key_ideas: list[GoldenKeyIdea] = Field(default_factory=list)
    claims: list[GoldenClaim] = Field(default_factory=list)
    notes: str = ""


class GoldenIdeaMatchPayload(BaseModel):
    captured: bool
    matched_item_id: str | None = None
    rationale: str = Field(min_length=1)


class GoldenIdeaCoverageItem(BaseModel):
    golden_id: str
    golden_idea: str
    captured: bool
    matched_item_id: str | None = None
    rationale: str


class KeyIdeaCoverageReport(BaseModel):
    """Key-idea coverage score (target >= 85% per design doc §6)."""

    video_id: str
    pipeline_mode: str
    judge_model: str
    total_golden_ideas: int = Field(ge=0)
    captured_count: int = Field(ge=0)
    key_idea_coverage: float = Field(ge=0.0, le=1.0)
    meets_target: bool
    items: list[GoldenIdeaCoverageItem] = Field(default_factory=list)


def build_annotation_template(
    transcript: Transcript,
    *,
    num_ideas: int = 10,
    num_claims: int = 5,
) -> VideoAnnotation:
    """Create a pre-filled human annotation template for one cached transcript."""
    return VideoAnnotation(
        video_id=transcript.video_id,
        title=transcript.metadata.title,
        channel=transcript.metadata.channel,
        canonical_url=transcript.canonical_url,
        duration_seconds=round(transcript.duration_seconds, 1),
        key_ideas=[GoldenKeyIdea(id=f"gold-idea-{i}") for i in range(1, num_ideas + 1)],
        claims=[GoldenClaim(id=f"gold-claim-{i}") for i in range(1, num_claims + 1)],
    )


def generate_annotation_templates(
    transcripts_dir: Path = Path("data/cache/transcripts"),
    out_dir: Path = Path("data/benchmarks/annotations"),
    *,
    overwrite: bool = False,
) -> list[Path]:
    """Write annotation templates for all cached transcripts (preserves filled files)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for tf in sorted(transcripts_dir.glob("*.json")):
        transcript = Transcript.model_validate_json(tf.read_text(encoding="utf-8"))
        dest = out_dir / f"{transcript.video_id}.json"
        if dest.exists() and not overwrite:
            continue
        template = build_annotation_template(transcript)
        dest.write_text(template.model_dump_json(indent=2), encoding="utf-8")
        written.append(dest)
    return written


class KeyIdeaCoverageEvaluator:
    """Measure key-idea coverage of a ``StructuredNote`` against a ``VideoAnnotation``."""

    def __init__(self, llm_client: LLMClient, *, target_coverage: float = 0.85):
        self.llm_client = llm_client
        self.target_coverage = target_coverage

    @traceable(name="evaluation.coverage", run_type="chain")
    def evaluate(
        self,
        note: StructuredNote,
        annotation: VideoAnnotation,
    ) -> KeyIdeaCoverageReport:
        if note.video_id != annotation.video_id:
            raise ValueError(
                f"Note video_id ({note.video_id!r}) does not match "
                f"annotation video_id ({annotation.video_id!r})."
            )
        active_ideas = [g for g in annotation.key_ideas if g.idea.strip()]
        if not active_ideas:
            raise ValueError(
                f"Annotation for {annotation.video_id!r} has no filled key_ideas yet."
            )

        note_lines = [f"[summary] {note.summary}"]
        for idea in note.key_ideas:
            note_lines.append(f"[{idea.id}] {idea.title}: {idea.summary}")
        for claim in note.claims:
            note_lines.append(f"[{claim.id}] {claim.statement}")
        note_blob = "\n".join(note_lines)

        results: list[GoldenIdeaCoverageItem] = []
        for g in active_ideas:
            messages = [
                LLMMessage(role="system", content=_COVERAGE_SYSTEM_PROMPT),
                LLMMessage(
                    role="user",
                    content=(
                        f"Gold-standard key idea ({g.id}):\n{g.idea.strip()}\n\n"
                        f"Generated note items:\n{note_blob}"
                    ),
                ),
            ]
            res = self.llm_client.complete_structured(
                messages,
                GoldenIdeaMatchPayload,
                temperature=0.0,
                max_tokens=250,
            )
            results.append(
                GoldenIdeaCoverageItem(
                    golden_id=g.id,
                    golden_idea=g.idea.strip(),
                    captured=res.captured,
                    matched_item_id=res.matched_item_id,
                    rationale=res.rationale.strip(),
                )
            )

        captured_count = sum(1 for r in results if r.captured)
        coverage = round(captured_count / len(results), 4)
        return KeyIdeaCoverageReport(
            video_id=note.video_id,
            pipeline_mode=note.pipeline_mode,
            judge_model=self.llm_client.model,
            total_golden_ideas=len(results),
            captured_count=captured_count,
            key_idea_coverage=coverage,
            meets_target=coverage >= self.target_coverage,
            items=results,
        )
