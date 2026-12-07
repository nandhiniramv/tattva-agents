"""Prompt rules shared by the generator and the reviser."""

from __future__ import annotations

from tattva.notes import prompts
from tattva.pipeline.reviser import _REVISE_SYSTEM_PROMPT


def _norm(text: str) -> str:
    return " ".join(text.split())


def test_every_writing_prompt_forbids_outside_knowledge():
    rule = _norm(prompts.NO_OUTSIDE_KNOWLEDGE_RULE)
    for name, system in {
        "section": prompts._SECTION_SYSTEM_PROMPT.format(max_items=3),
        "group merge": prompts._GROUP_MERGE_SYSTEM_PROMPT.format(max_items=3),
        "final merge": prompts._FINAL_MERGE_SYSTEM_PROMPT.format(max_ideas=3, max_claims=3),
        "reviser": _REVISE_SYSTEM_PROMPT,
    }.items():
        assert rule in _norm(system), name
        assert "{no_outside_knowledge}" not in system, name


def test_reviser_deletes_unfound_details_and_cites_every_supporting_passage():
    text = _norm(_REVISE_SYSTEM_PROMPT)
    assert "DELETE it" in text and "1-4" in text


def test_prompt_version_bumped_for_the_new_rule():
    assert prompts.PROMPT_VERSION == "2.3"


def test_rule_drops_the_detail_not_the_item():
    assert "do not drop a whole item" in _norm(prompts.NO_OUTSIDE_KNOWLEDGE_RULE)


def test_final_merge_fills_the_budget_when_material_exists_without_padding():
    text = _norm(prompts._FINAL_MERGE_SYSTEM_PROMPT.format(max_ideas=16, max_claims=10))
    assert "fill the budget: return 16 key_ideas and 10 claims" in text
    assert "Never pad" in text and "Merge only true duplicates" in text
