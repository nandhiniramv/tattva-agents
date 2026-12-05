from __future__ import annotations

import json

import pytest

from tattva.evaluation import assertion_metrics
from tattva.evaluation.assertion_metrics import compute_assertion_metrics
from tattva.evaluation.models import AssertionEvaluation, ItemEvaluation
from tattva.pipeline import compare_evaluations, render_ab_summary_markdown
from test_publishing import _sample_eval


def _item(item_id: str, kind: str, statuses: list[str], error: str | None = None):
    return ItemEvaluation(
        item_id=item_id,
        item_kind=kind,  # type: ignore[arg-type]
        statement="Statement.",
        deterministic_citations_valid=True,
        citation_supports_statement=True,
        grounding_verdict="partially_supported",
        assertions=[
            AssertionEvaluation(
                assertion_id=f"a{i}", assertion_text="A.", status=s, rationale="R."
            )
            for i, s in enumerate(statuses, start=1)
        ],
        rationale="R.",
        needs_revision=False,
        evaluation_error=error,
    )


def test_compute_assertion_metrics_counts_all_item_kinds_and_skips_errors():
    items = [
        _item("summary", "summary", ["supported", "unsupported"]),
        _item("idea-1", "idea", ["supported", "partially_supported", "contradicted"]),
        _item("claim-1", "claim", ["supported"]),
        _item("claim-2", "claim", ["unsupported", "unsupported"], error="LLMError: down"),
    ]
    m = compute_assertion_metrics(items)
    assert m.total_assertions == 6  # errored item skipped
    assert (m.unsupported_assertions_count, m.contradicted_assertions_count) == (1, 1)
    assert m.partially_supported_assertions_count == 1
    assert m.unsupported_assertion_rate == pytest.approx(round(2 / 6, 4))
    assert m.not_fully_supported_assertion_rate == pytest.approx(0.5)


def test_compute_assertion_metrics_empty_is_zero():
    m = compute_assertion_metrics([])
    assert m.total_assertions == 0 and m.unsupported_assertion_rate == 0.0


def test_compare_evaluations_reports_assertion_rates_from_items():
    base = _sample_eval(passed=False).model_copy(
        update={"items": [_item("idea-1", "idea", ["supported", "unsupported"])]}
    )
    ver = base.model_copy(
        update={
            "pipeline_mode": "pipeline_b",
            "items": [_item("idea-1", "idea", ["supported", "supported"])],
        }
    )
    ab = compare_evaluations(
        video_id=base.video_id,
        title="T",
        transcript_sha256=base.transcript_sha256,
        generator_model="m",
        baseline=base,
        verified=ver,
        revision_count=1,
        flagged_item_ids=[],
    )
    assert ab.baseline_unsupported_assertion_rate == 0.5
    assert ab.verified_unsupported_assertion_rate == 0.0
    assert ab.unsupported_assertion_delta == -0.5
    assert (ab.baseline_total_assertions, ab.verified_total_assertions) == (2, 2)
    assert "50.0% → 0.0%" in render_ab_summary_markdown([ab])


def test_assertion_metrics_cli_reads_saved_reports(tmp_path):
    report = _sample_eval(passed=True).model_copy(
        update={"items": [_item("claim-1", "claim", ["supported", "partially_supported"])]}
    )
    run = tmp_path / "run"
    run.mkdir()
    (run / "vid.baseline_a.eval.json").write_text(report.model_dump_json(), encoding="utf-8")
    out_md, out_json = tmp_path / "m.md", tmp_path / "m.json"

    rc = assertion_metrics.main([str(tmp_path), "--out", str(out_md), "--json", str(out_json)])

    assert rc == 0
    rows = json.loads(out_json.read_text(encoding="utf-8"))
    assert rows[0]["total_assertions"] == 2
    assert rows[0]["not_fully_supported_assertion_rate"] == 0.5
    assert "50.0%" in out_md.read_text(encoding="utf-8")
    assert assertion_metrics.main([str(tmp_path / "missing")]) == 2
