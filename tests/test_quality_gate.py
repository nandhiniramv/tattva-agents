"""Quality gate: the three §6 targets plus at most one item still failing (flagged).

The strict gate (every item passes) is reported alongside. Any failing item still gets the
one revision in Pipeline B.
"""

from __future__ import annotations

from tattva.evaluation import EvaluationReport, EvaluationThresholds, gate_status
from tattva.pipeline.benchmark import compare_evaluations, render_ab_summary_markdown
from tattva.pipeline.graph import route_after_evaluation
from tattva.publishing.markdown import MarkdownPublisher


def _report(*, failing=0, grounded=1.0, citations=1.0, unsupported=0.0, incomplete=False,
            passed_gate=False) -> EvaluationReport:
    return EvaluationReport(
        video_id="v", transcript_sha256="s", pipeline_mode="pipeline_b", judge_model="j",
        judge_prompt_version="2.1", total_items=27, supported_count=26, partially_supported_count=1,
        unsupported_count=0, total_claims=10, unsupported_claims_count=0, total_citations=40,
        valid_citations_count=40, groundedness=grounded, attribution_accuracy=citations,
        unsupported_claim_rate=unsupported, passed_gate=passed_gate,
        failing_item_ids=[f"idea-{i}" for i in range(1, failing + 1)],
        evaluation_incomplete=incomplete,
    )


def test_one_failing_item_passes_the_gate_but_not_the_strict_gate():
    assert gate_status(_report(failing=0)) == (True, True)
    assert gate_status(_report(failing=1, grounded=0.963)) == (True, False)
    assert gate_status(_report(failing=2, grounded=0.963)) == (False, False)


def test_the_three_targets_still_apply():
    assert gate_status(_report(failing=1, grounded=0.926)) == (False, False)
    assert gate_status(_report(failing=0, citations=0.94)) == (False, False)
    assert gate_status(_report(failing=0, unsupported=0.06)) == (False, False)
    assert gate_status(_report(failing=0, incomplete=True)) == (False, False)


def test_allowance_is_configurable():
    strict = EvaluationThresholds(max_failing_items=0)
    assert gate_status(_report(failing=1, grounded=0.963), strict) == (False, False)


def test_old_files_are_recounted_from_their_rates():
    # Saved before the rule: stored passed_gate was the strict gate, no passed_strict_gate.
    old = _report(failing=1, grounded=0.963)
    assert old.passed_strict_gate is None
    assert gate_status(old).passed is True


def test_any_failing_item_is_revised_once_then_flagged():
    passing_with_one = _report(failing=1, grounded=0.963, passed_gate=True)
    assert route_after_evaluation(passing_with_one, revision_count=0) == "revise"
    assert route_after_evaluation(passing_with_one, revision_count=1) == "flag_uncertain"
    clean = _report(failing=0, passed_gate=True)
    assert route_after_evaluation(clean, revision_count=0) == "publish"


def test_ab_report_and_markdown_show_both_gates():
    base, ver = _report(failing=2, grounded=0.926), _report(failing=1, grounded=0.963)
    ab = compare_evaluations(
        video_id="v", title=None, transcript_sha256="s", generator_model="g",
        baseline=base, verified=ver, revision_count=1, flagged_item_ids=["idea-1"],
    )
    assert (ab.verified_passed_gate, ab.verified_passed_strict_gate) == (True, False)
    assert (ab.baseline_passed_gate, ab.baseline_passed_strict_gate) == (False, False)
    assert "| PASS | FAIL |" in render_ab_summary_markdown([ab])


def test_markdown_header_names_the_item_to_verify():
    from test_publishing import _sample_eval, _sample_note

    ev = _sample_eval(passed=False).model_copy(
        update={"groundedness": 0.963, "attribution_accuracy": 1.0, "failing_item_ids": ["claim-1"]}
    )
    md = MarkdownPublisher().render(_sample_note(flagged_claim=True), ev)
    assert "`PASS, 1 item to verify`" in md
