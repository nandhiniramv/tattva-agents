from __future__ import annotations

import csv
import json

import pytest

from tattva.evaluation import judge_agreement as ja
from tattva.evaluation.models import AssertionEvaluation, ItemEvaluation
from test_rejudge import _benchmark_run


def _item(status: str, verdict: str, *, statement: str = "X said Y.") -> ItemEvaluation:
    return ItemEvaluation(
        item_id="idea-1",
        item_kind="idea",
        statement=statement,
        deterministic_citations_valid=True,
        citation_supports_statement=True,
        grounding_verdict=verdict,  # type: ignore[arg-type]
        assertions=[
            AssertionEvaluation(
                assertion_id="a1", assertion_text="X said Y.", status=status, rationale="r"
            )
        ],
        rationale="r",
        needs_revision=True,
    )


def test_cohen_kappa_known_values():
    assert ja.cohen_kappa([("a", "a"), ("b", "b")]).kappa == 1.0
    # 2x2 textbook case: po = 0.7, pe = 0.5 -> kappa 0.4
    pairs = [("y", "y")] * 4 + [("n", "n")] * 3 + [("y", "n")] * 1 + [("n", "y")] * 2
    stat = ja.cohen_kappa(pairs)
    assert stat.agreement == 0.7 and stat.kappa == 0.4
    # One label used by both raters: chance agreement is 1, kappa undefined.
    assert ja.cohen_kappa([("a", "a")] * 3).kappa is None
    assert ja.cohen_kappa([]).n == 0


def test_flag_text_and_flag_downgrade_are_not_the_judges_opinion():
    flagged = "Summary text.\n\n[⚠️ Needs Verification: dropped the hedge.]"
    assert ja.clean_statement(flagged) == "Summary text."
    # Every assertion supported, verdict downgraded only because the note was flagged.
    assert ja.judge_verdict(_item("supported", "partially_supported")) == "supported"
    assert ja.judge_verdict(_item("unsupported", "unsupported")) == "unsupported"


def test_parse_human_labels():
    assert ja.parse_verdict("P") == "partially_supported"
    assert ja.parse_verdict("partially supported") == "partially_supported"
    assert ja.parse_verdict(" ") is None
    with pytest.raises(ValueError):
        ja.parse_verdict("maybe")
    assert ja.parse_yes_no("Yes") is True and ja.parse_yes_no("") is None


def _read_sheet(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_sample_writes_blind_sheet_and_score_round_trips(tmp_path, monkeypatch):
    t, tdir, run_dir = _benchmark_run(tmp_path, monkeypatch)
    out = tmp_path / "ja"
    args = ["sample", str(run_dir), "--transcripts-dir", str(tdir), "--out-dir", str(out),
            "--max-words", "10", "--overlap-words", "0", "--include-summary"]
    assert ja.main(args) == 0
    assert ja.main(args) == 2  # refuses to overwrite a sheet that may hold labels

    rows = _read_sheet(out / "sheet.csv")
    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    assert list(rows[0]) == ja.SHEET_COLUMNS
    assert [r["label_id"] for r in rows] == [k["label_id"] for k in key]
    assert all("Needs Verification" not in r["statement"] for r in rows)
    assert all(r["video_link"].startswith("https://www.youtube.com/watch?v=") for r in rows)
    assert all(r["cited_passages"] for r in rows if r["item_kind"] != "summary")
    strata = {k["stratum"] for k in key}
    assert {"original", "revised"} <= strata  # the scripted judge forces one revision
    assert (out / "INSTRUCTIONS.md").is_file()

    # Human agrees with the judge on every row but skips the first.
    for row, k in zip(rows, key, strict=True):
        row["human_verdict"] = k["judge_verdict"]
        if k["judge_citation_supports"] is not None:
            row["human_citation_supports"] = "yes" if k["judge_citation_supports"] else "no"
    rows[0]["human_verdict"] = ""
    with (out / "sheet.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=ja.SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    score_args = ["score", "--sheet", str(out / "sheet.csv"), "--key", str(out / "key.json")]
    assert ja.main(score_args) == 0
    report = ja.AgreementReport.model_validate_json(
        (out / "agreement.json").read_text(encoding="utf-8")
    )
    assert report.skipped == 1 and report.labelled == len(rows) - 1
    assert report.verdict.agreement == 1.0
    assert report.supported_rate_judge == report.supported_rate_human
    assert "Judge–human agreement" in (out / "agreement.md").read_text(encoding="utf-8")


def test_score_rejects_unknown_labels(tmp_path):
    key = [
        ja.KeyEntry(
            label_id="L001", video_id="v", item_id="idea-1", item_kind="idea",
            stratum="unchanged", arms=["baseline_a", "verified"], judge_model="j",
            judge_verdict="supported", judge_citation_supports=True, source_files=[],
        )
    ]
    row = dict.fromkeys(ja.SHEET_COLUMNS, "")
    with pytest.raises(ValueError, match="L001"):
        ja.score_agreement([{**row, "label_id": "L001", "human_verdict": "maybe"}], key)
    with pytest.raises(ValueError, match="not in the key"):
        ja.score_agreement([{**row, "label_id": "L999", "human_verdict": "s"}], key)


def test_stratified_sample_is_seeded_and_bounded(tmp_path, monkeypatch):
    _, _, run_dir = _benchmark_run(tmp_path, monkeypatch)
    cands = ja.collect_candidates([run_dir])
    a = ja.stratified_sample(cands, 3, seed=1)
    b = ja.stratified_sample(ja.collect_candidates([run_dir]), 3, seed=1)
    assert [c.item.item_id for c in a] == [c.item.item_id for c in b]
    assert len(ja.stratified_sample(cands, 10_000)) == len(cands)
    assert all(c.item.item_kind != "summary" for c in cands)  # summaries are opt-in
