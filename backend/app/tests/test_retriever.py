"""Unit tests for NumPy KnowledgeRetriever ranking, filtering, and cache integration."""

import json
from pathlib import Path
import numpy as np
import pytest

from app.services.rag.embeddings import EmbeddingInferenceError, EmbeddingService
from app.services.rag.index_cache import DocumentIndexCache
from app.services.rag.retriever import KnowledgeRetriever


class DeterministicKeywordEmbedder:
    """Mock 4D embedding model mapping keywords onto orthogonal axes."""

    def get_sentence_embedding_dimension(self) -> int:
        return 4

    def encode(self, texts, **kwargs):
        def _vec(t: str) -> np.ndarray:
            low = t.lower()
            v = np.array(
                [
                    1.0 if ("exam" in low or "academic" in low) else 0.0,
                    1.0 if ("grounding" in low or "breathe" in low) else 0.0,
                    1.0 if ("boundary" in low or "say no" in low) else 0.0,
                    0.1,
                ],
                dtype=np.float32,
            )
            return v / np.linalg.norm(v)

        if isinstance(texts, str):
            return _vec(texts)
        return np.stack([_vec(t) for t in texts], axis=0)


def _write_test_library(path: Path) -> None:
    cards = [
        {
            "id": "skill_academic",
            "title": "Academic Overwhelm",
            "category": "stress_management",
            "contexts": ["exam deadlines"],
            "keywords": ["exam", "academic"],
            "support_strategy": "one_small_concrete_step",
            "suggested_response_approach": "Break one exam task into 10 minutes.",
            "limitations": "Non-clinical.",
            "contraindications": "Skip if urgent.",
            "source_title": "NIMH",
            "source_url": "https://www.nimh.nih.gov/health/topics/caring-for-your-mental-health",
            "review_status": "approved",
            "version": "1.0.0",
            "last_reviewed_at": "2026-12-16T00:00:00Z",
        },
        {
            "id": "skill_grounding",
            "title": "Sensory Grounding",
            "category": "grounding",
            "contexts": ["panic"],
            "keywords": ["grounding", "breathe"],
            "support_strategy": "body_first_grounding",
            "suggested_response_approach": "Notice three objects and breathe out slowly.",
            "limitations": "Keep optional.",
            "contraindications": "Avoid forcing somatic focus.",
            "source_title": "WHO",
            "source_url": "https://www.who.int/publications/i/item/9789240003927",
            "review_status": "approved",
            "version": "1.0.0",
            "last_reviewed_at": "2026-12-16T00:00:00Z",
        },
        {
            "id": "skill_boundary",
            "title": "Boundary Setting",
            "category": "boundaries",
            "contexts": ["saying no"],
            "keywords": ["boundary", "say no"],
            "support_strategy": "one_small_concrete_step",
            "suggested_response_approach": "Decline gently without over-explaining.",
            "limitations": "Assumes safe relationship.",
            "contraindications": "Prioritize safety in abuse.",
            "source_title": "NIMH",
            "source_url": "https://www.nimh.nih.gov/health/topics/caring-for-your-mental-health",
            "review_status": "approved",
            "version": "1.0.0",
            "last_reviewed_at": "2026-12-16T00:00:00Z",
        },
    ]
    path.write_text(json.dumps(cards), encoding="utf-8")


def test_retriever_ranking_topk_threshold_category_and_cache(tmp_path: Path):
    lib_path = tmp_path / "skills.json"
    _write_test_library(lib_path)

    svc = EmbeddingService(expected_dimension=4, model_loader=lambda *a: DeterministicKeywordEmbedder())
    cache = DocumentIndexCache(tmp_path / "cache")
    retriever = KnowledgeRetriever(
        embedding_service=svc,
        knowledge_path=lib_path,
        cache=cache,
        allow_drafts=False,
        default_top_k=2,
        default_min_similarity=0.5,
    )

    res = retriever.retrieve("My exam stress is high", top_k=2, min_similarity=0.5)
    assert res.cache_hit is False
    assert res.library_size == 3
    assert len(res.results) >= 1
    assert res.results[0].card.id == "skill_academic"
    assert res.results[0].rank == 1
    assert len({r.card.id for r in res.results}) == len(res.results)

    # New retriever instance loads from disk cache
    retriever2 = KnowledgeRetriever(
        embedding_service=svc,
        knowledge_path=lib_path,
        cache=cache,
        allow_drafts=False,
    )
    res2 = retriever2.retrieve("grounding and breathe", top_k=2, min_similarity=0.5)
    assert res2.cache_hit is True
    assert res2.results[0].card.id == "skill_grounding"

    # Category filter
    cat_res = retriever2.retrieve("grounding and exam", top_k=3, min_similarity=0.3, category="boundaries")
    assert all(r.card.category == "boundaries" for r in cat_res.results)

    # Empty & irrelevant queries
    assert retriever2.retrieve("   ").results == []
    irrelevant = retriever2.retrieve("quantum toaster carburetor", min_similarity=0.95)
    assert irrelevant.results == []


def test_retriever_empty_library_and_dimension_mismatch(tmp_path: Path):
    empty_lib = tmp_path / "empty.json"
    empty_lib.write_text("[]", encoding="utf-8")
    svc = EmbeddingService(expected_dimension=4, model_loader=lambda *a: DeterministicKeywordEmbedder())
    retriever = KnowledgeRetriever(embedding_service=svc, knowledge_path=empty_lib, cache=DocumentIndexCache(tmp_path / "c1"))
    assert retriever.retrieve("exam").results == []

    lib_path = tmp_path / "skills.json"
    _write_test_library(lib_path)
    retriever2 = KnowledgeRetriever(embedding_service=svc, knowledge_path=lib_path, cache=DocumentIndexCache(tmp_path / "c2"))
    with pytest.raises(EmbeddingInferenceError):
        retriever2.search_with_vector(np.ones(8, dtype=np.float32))
