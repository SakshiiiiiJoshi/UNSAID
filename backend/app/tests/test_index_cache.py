"""Unit tests for DocumentIndexCache invalidation, safety, and corruption handling."""

from pathlib import Path
import numpy as np

from app.services.rag.index_cache import DocumentIndexCache, build_cache_metadata
from app.services.rag.knowledge_loader import KnowledgeCard


def _card(card_id: str, approach: str = "Offer a steady grounding breath.") -> KnowledgeCard:
    return KnowledgeCard(
        id=card_id,
        title="Cache Test Card",
        category="grounding",
        contexts=["stress"],
        keywords=["calm"],
        support_strategy="body_first_grounding",
        suggested_response_approach=approach,
        limitations="Non-clinical.",
        contraindications="Avoid if urgent.",
        source_title="WHO",
        source_url="https://www.who.int/publications/i/item/9789240003927",
        review_status="approved",
        version="1.0.0",
        last_reviewed_at="2026-12-16T00:00:00Z",
    )


def test_cache_save_load_and_invalidation(tmp_path: Path):
    cache = DocumentIndexCache(tmp_path / "rag_cache")
    cards = [_card("card_a"), _card("card_b")]
    vecs = np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], dtype=np.float32)

    meta = build_cache_metadata(
        cards=cards,
        embedding_model="BAAI/bge-m3",
        model_revision="rev1",
        embedding_dimension=4,
        max_length=512,
        allow_drafts=False,
    )
    cache.save(vecs, meta)

    loaded = cache.load(meta)
    assert loaded is not None
    assert np.allclose(loaded, vecs)

    # Content change invalidates cache
    changed_cards = [_card("card_a", approach="Updated response approach text."), _card("card_b")]
    meta_content = build_cache_metadata(
        cards=changed_cards,
        embedding_model="BAAI/bge-m3",
        model_revision="rev1",
        embedding_dimension=4,
        max_length=512,
        allow_drafts=False,
    )
    assert cache.load(meta_content) is None

    # Model / revision / dimension / preprocessing changes invalidate cache
    assert cache.load({**meta, "embedding_model": "other-model"}) is None
    assert cache.load({**meta, "model_revision": "rev2"}) is None
    assert cache.load({**meta, "embedding_dimension": 8}) is None
    assert cache.load({**meta, "preprocessing_config": {**meta["preprocessing_config"], "max_length": 256}}) is None


def test_cache_handles_corrupted_files_safely(tmp_path: Path):
    cache = DocumentIndexCache(tmp_path / "rag_cache")
    cards = [_card("card_a")]
    meta = build_cache_metadata(
        cards=cards,
        embedding_model="BAAI/bge-m3",
        model_revision="rev1",
        embedding_dimension=4,
        max_length=512,
        allow_drafts=False,
    )
    cache.save(np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32), meta)

    # Corrupt .npz archive
    cache.vectors_path.write_bytes(b"corrupted-binary-garbage")
    assert cache.load(meta) is None

    # Corrupt JSON metadata
    cache.meta_path.write_text("{broken json", encoding="utf-8")
    assert cache.load(meta) is None
