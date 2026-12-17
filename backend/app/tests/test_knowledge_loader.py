"""Unit tests for KnowledgeCard validation and Support Skill Library loading."""

import json
from pathlib import Path
import pytest

from app.services.rag.knowledge_loader import (
    KnowledgeLibraryError,
    build_searchable_text,
    load_knowledge,
    validate_knowledge_library,
)


def _valid_card(card_id: str = "skill_test_one", status: str = "approved") -> dict:
    return {
        "id": card_id,
        "title": "Test Grounding Skill",
        "category": "grounding",
        "contexts": ["racing thoughts"],
        "keywords": ["grounding", "breathe"],
        "support_strategy": "body_first_grounding",
        "suggested_response_approach": "Offer one slow breath and sensory anchor without forcing.",
        "limitations": "Does not treat medical emergencies.",
        "contraindications": "Skip body focus if uncomfortable.",
        "source_title": "WHO — Doing What Matters in Times of Stress",
        "source_url": "https://www.who.int/publications/i/item/9789240003927",
        "review_status": status,
        "version": "1.0.0",
        "last_reviewed_at": "2026-12-16T00:00:00Z" if status == "approved" else None,
    }


def test_real_support_skills_library_validates_and_excludes_drafts_in_normal_mode():
    # Production mode must exclude all 24 draft cards safely
    normal_cards = load_knowledge("app/knowledge/support_skills.json", allow_drafts=False)
    assert normal_cards == []

    # Isolated evaluation/dev mode sees all 24 validated draft cards
    draft_cards, summary = validate_knowledge_library("app/knowledge/support_skills.json", allow_drafts=True)
    assert summary["total_raw"] >= 24
    assert len(draft_cards) >= 24
    searchable = build_searchable_text(draft_cards[0])
    assert "Strategy:" in searchable


def test_loader_filtering_draft_deprecated_and_approved(tmp_path: Path):
    lib = tmp_path / "lib.json"
    lib.write_text(
        json.dumps(
            [
                _valid_card("card_approved", "approved"),
                _valid_card("card_draft", "draft"),
                _valid_card("card_reviewed", "reviewed"),
                _valid_card("card_deprecated", "deprecated"),
            ]
        ),
        encoding="utf-8",
    )
    prod = load_knowledge(lib, allow_drafts=False, fail_on_error=True)
    assert [c.id for c in prod] == ["card_approved"]

    dev = load_knowledge(lib, allow_drafts=True, fail_on_error=True)
    assert [c.id for c in dev] == ["card_approved", "card_draft", "card_reviewed"]


def test_loader_rejects_invalid_cases(tmp_path: Path):
    # Missing file
    assert load_knowledge(tmp_path / "missing.json", fail_on_error=False) == []
    with pytest.raises(KnowledgeLibraryError):
        validate_knowledge_library(tmp_path / "missing.json")

    # Malformed JSON
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid", encoding="utf-8")
    with pytest.raises(KnowledgeLibraryError):
        validate_knowledge_library(bad_json)

    # Duplicate IDs
    dup = tmp_path / "dup.json"
    dup.write_text(json.dumps([_valid_card("same_id"), _valid_card("same_id")]), encoding="utf-8")
    with pytest.raises(KnowledgeLibraryError):
        validate_knowledge_library(dup)

    # Missing source_url / approved without last_reviewed_at
    missing_src = _valid_card("no_src", "approved")
    missing_src["source_url"] = "not-a-url"
    bad_src = tmp_path / "bad_src.json"
    bad_src.write_text(json.dumps([missing_src]), encoding="utf-8")
    with pytest.raises(KnowledgeLibraryError):
        validate_knowledge_library(bad_src)

    no_rev = _valid_card("no_rev", "approved")
    no_rev["last_reviewed_at"] = None
    bad_rev = tmp_path / "bad_rev.json"
    bad_rev.write_text(json.dumps([no_rev]), encoding="utf-8")
    with pytest.raises(KnowledgeLibraryError):
        validate_knowledge_library(bad_rev)

    # Empty library
    empty = tmp_path / "empty.json"
    empty.write_text("[]", encoding="utf-8")
    assert load_knowledge(empty, fail_on_error=True) == []
