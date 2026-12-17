"""Phase 4.7 — Isolated Synthetic RAG Demonstration (draft cards enabled in demo ONLY)."""

from __future__ import annotations

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings
from app.services.rag import EmbeddingService, KnowledgeRetriever


def main() -> None:
    embedding_service = EmbeddingService.from_settings(settings)
    # Isolated synthetic experiment explicitly enables draft cards; production uses allow_drafts=False.
    retriever = KnowledgeRetriever.from_settings(
        settings,
        embedding_service=embedding_service,
        allow_drafts=True,
    )

    synthetic_queries = [
        "listen_and_validate: user says no advice please, just hear me out",
        "one_small_concrete_step: overwhelmed by college exam deadlines",
        "body_first_grounding: racing thoughts and panicky feeling",
        "structured_rehearsal: practicing how to say no gently to a friend",
    ]

    for query in synthetic_queries:
        res = retriever.retrieve(query, top_k=3, min_similarity=0.45)
        print(f"Query: {query}")
        print(f"Cache hit: {res.cache_hit} | Library size: {res.library_size} | Latency: {res.latency_ms:.2f} ms")
        for hit in res.results:
            print(
                f"  #{hit.rank} {hit.card.id} | {hit.card.title} | "
                f"cat={hit.card.category} | score={hit.score:.4f} | strategy={hit.card.support_strategy}"
            )
        print()


if __name__ == "__main__":
    main()
