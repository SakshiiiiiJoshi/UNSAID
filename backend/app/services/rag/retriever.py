"""Exact NumPy cosine-similarity KnowledgeRetriever over Support Skill cards."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time

import numpy as np

from app.core.config import Settings, settings as default_settings
from app.services.rag.embeddings import EmbeddingInferenceError, EmbeddingService
from app.services.rag.index_cache import DocumentIndexCache, build_cache_metadata
from app.services.rag.knowledge_loader import (
    KnowledgeCard,
    KnowledgeCategory,
    build_searchable_text,
    load_knowledge,
)


@dataclass(frozen=True)
class SearchResult:
    card: KnowledgeCard
    score: float
    rank: int


@dataclass(frozen=True)
class RetrievalResult:
    results: list[SearchResult]
    latency_ms: float
    cache_hit: bool
    library_size: int


class KnowledgeRetriever:
    """Exact cosine-similarity retriever with safe disk caching for general knowledge cards."""

    def __init__(
        self,
        *,
        embedding_service: EmbeddingService,
        knowledge_path: str | Path = "app/knowledge/support_skills.json",
        cache: DocumentIndexCache | None = None,
        cache_enabled: bool = True,
        allow_drafts: bool = False,
        default_top_k: int = 3,
        default_min_similarity: float = 0.5,
    ) -> None:
        self.embedding_service = embedding_service
        self.knowledge_path = knowledge_path
        self.cache = cache or DocumentIndexCache()
        self.cache_enabled = cache_enabled
        self.allow_drafts = allow_drafts
        self.default_top_k = default_top_k
        self.default_min_similarity = default_min_similarity

        self._cards: list[KnowledgeCard] | None = None
        self._doc_matrix: np.ndarray | None = None
        self._last_cache_hit = False

    @classmethod
    def from_settings(
        cls,
        cfg: Settings | None = None,
        *,
        embedding_service: EmbeddingService | None = None,
        allow_drafts: bool = False,
    ) -> "KnowledgeRetriever":
        active = cfg or default_settings
        service = embedding_service or EmbeddingService.from_settings(active)
        return cls(
            embedding_service=service,
            knowledge_path=active.RAG_KNOWLEDGE_PATH,
            cache=DocumentIndexCache(active.RAG_CACHE_DIR),
            cache_enabled=active.RAG_CACHE_ENABLED,
            allow_drafts=allow_drafts,
            default_top_k=active.RAG_TOP_K,
            default_min_similarity=active.RAG_MIN_SIMILARITY,
        )

    def _ensure_index(self) -> tuple[list[KnowledgeCard], np.ndarray, bool]:
        if self._cards is not None and self._doc_matrix is not None:
            return self._cards, self._doc_matrix, True

        cards = load_knowledge(self.knowledge_path, allow_drafts=self.allow_drafts, fail_on_error=False)
        if not cards:
            empty_matrix = np.empty((0, self.embedding_service.expected_dimension), dtype=np.float32)
            self._cards = []
            self._doc_matrix = empty_matrix
            self._last_cache_hit = False
            return self._cards, self._doc_matrix, False

        meta = build_cache_metadata(
            cards=cards,
            embedding_model=self.embedding_service.model_name,
            model_revision=self.embedding_service.revision,
            embedding_dimension=self.embedding_service.expected_dimension,
            max_length=self.embedding_service.max_length,
            allow_drafts=self.allow_drafts,
        )

        if self.cache_enabled:
            cached = self.cache.load(meta)
            if cached is not None:
                self._cards = cards
                self._doc_matrix = cached
                self._last_cache_hit = True
                return self._cards, self._doc_matrix, True

        texts = [build_searchable_text(card) for card in cards]
        matrix = self.embedding_service.embed_documents(texts)
        if self.cache_enabled:
            self.cache.save(matrix, meta)

        self._cards = cards
        self._doc_matrix = matrix
        self._last_cache_hit = False
        return self._cards, self._doc_matrix, False

    def search_with_vector(
        self,
        query_vector: np.ndarray,
        *,
        top_k: int | None = None,
        min_similarity: float | None = None,
        category: KnowledgeCategory | None = None,
    ) -> RetrievalResult:
        """Rank indexed knowledge cards given a precomputed normalized query vector."""
        started = time.perf_counter()
        cards, doc_matrix, cache_hit = self._ensure_index()
        if not cards or doc_matrix.shape[0] == 0:
            return RetrievalResult(results=[], latency_ms=0.0, cache_hit=cache_hit, library_size=0)

        q = np.asarray(query_vector, dtype=np.float32)
        if q.ndim != 1 or q.shape[0] != doc_matrix.shape[1]:
            raise EmbeddingInferenceError(
                f"Query dimension mismatch: expected {doc_matrix.shape[1]}, got {q.shape}"
            )
        if not np.all(np.isfinite(q)):
            raise EmbeddingInferenceError("Query vector contains non-finite values")
        q_norm = float(np.linalg.norm(q))
        if q_norm == 0.0:
            raise EmbeddingInferenceError("Zero-magnitude query vector")
        q = q / q_norm

        scores = doc_matrix @ q
        ranked_indices = np.argsort(-scores)

        k = top_k if top_k is not None else self.default_top_k
        threshold = min_similarity if min_similarity is not None else self.default_min_similarity

        results: list[SearchResult] = []
        seen_ids: set[str] = set()
        for idx in ranked_indices:
            card = cards[int(idx)]
            score = float(scores[int(idx)])
            if score < threshold:
                continue
            if category is not None and card.category != category:
                continue
            if card.id in seen_ids:
                continue
            seen_ids.add(card.id)
            results.append(SearchResult(card=card, score=round(score, 6), rank=len(results) + 1))
            if len(results) >= k:
                break

        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        return RetrievalResult(
            results=results,
            latency_ms=latency_ms,
            cache_hit=cache_hit,
            library_size=len(cards),
        )

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        min_similarity: float | None = None,
        category: KnowledgeCategory | None = None,
    ) -> RetrievalResult:
        """Embed a query in memory (never persisted) and retrieve matching cards."""
        if not isinstance(query, str) or not query.strip():
            return RetrievalResult(results=[], latency_ms=0.0, cache_hit=self._last_cache_hit, library_size=len(self._cards or []))

        started = time.perf_counter()
        cards, _, initial_cache_hit = self._ensure_index()
        if not cards:
            return RetrievalResult(results=[], latency_ms=round((time.perf_counter() - started) * 1000, 3), cache_hit=initial_cache_hit, library_size=0)

        query_vec = self.embedding_service.embed_text(query)
        result = self.search_with_vector(
            query_vec,
            top_k=top_k,
            min_similarity=min_similarity,
            category=category,
        )
        total_ms = round((time.perf_counter() - started) * 1000, 3)
        return RetrievalResult(
            results=result.results,
            latency_ms=total_ms,
            cache_hit=initial_cache_hit,
            library_size=result.library_size,
        )
