"""Safe local document embedding cache (NumPy .npz allow_pickle=False + JSON metadata)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.core.logging import get_logger
from app.services.rag.knowledge_loader import KnowledgeCard, build_searchable_text

logger = get_logger(__name__)

CACHE_FORMAT_VERSION = "1.0.0"
PREPROCESSING_SCHEMA_VERSION = "1.0.0"


def compute_library_content_hash(cards: list[KnowledgeCard]) -> str:
    """Compute a deterministic SHA-256 hash over card IDs, versions, and searchable text."""
    canonical = [
        {
            "id": c.id,
            "version": c.version,
            "review_status": c.review_status,
            "text": build_searchable_text(c),
        }
        for c in cards
    ]
    encoded = json.dumps(canonical, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_cache_metadata(
    *,
    cards: list[KnowledgeCard],
    embedding_model: str,
    model_revision: str | None,
    embedding_dimension: int,
    max_length: int,
    allow_drafts: bool,
) -> dict[str, Any]:
    return {
        "cache_format_version": CACHE_FORMAT_VERSION,
        "embedding_model": embedding_model,
        "model_revision": model_revision or "",
        "embedding_dimension": embedding_dimension,
        "library_content_hash": compute_library_content_hash(cards),
        "preprocessing_config": {
            "schema_version": PREPROCESSING_SCHEMA_VERSION,
            "max_length": max_length,
            "allow_drafts": allow_drafts,
        },
        "card_ids": [c.id for c in cards],
    }


class DocumentIndexCache:
    """Persist and validate document embeddings only — never user query embeddings."""

    def __init__(self, cache_dir: str | Path = ".cache/rag") -> None:
        candidate = Path(cache_dir)
        if not candidate.is_absolute():
            backend_root = Path(__file__).resolve().parents[3]
            candidate = backend_root / candidate
        self.cache_dir = candidate
        self.vectors_path = self.cache_dir / "knowledge_embeddings.npz"
        self.meta_path = self.cache_dir / "knowledge_meta.json"

    def load(self, expected_meta: dict[str, Any]) -> np.ndarray | None:
        """Load cached document embeddings if metadata matches exactly and vectors are valid."""
        if not self.vectors_path.exists() or not self.meta_path.exists():
            return None
        try:
            stored_meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.warning("Knowledge index cache metadata unreadable; invalidating cache")
            return None

        if stored_meta != expected_meta:
            logger.info("Knowledge index cache invalidated due to metadata/content change")
            return None

        try:
            with np.load(self.vectors_path, allow_pickle=False) as archive:
                if "embeddings" not in archive:
                    return None
                embeddings = np.asarray(archive["embeddings"], dtype=np.float32)
        except Exception as exc:
            logger.warning("Knowledge index cache archive corrupted (%s); rebuilding", type(exc).__name__)
            return None

        expected_rows = len(expected_meta["card_ids"])
        expected_dim = int(expected_meta["embedding_dimension"])
        if embeddings.shape != (expected_rows, expected_dim):
            logger.warning("Cached embedding shape mismatch; rebuilding")
            return None
        if expected_rows > 0 and not np.all(np.isfinite(embeddings)):
            logger.warning("Cached embeddings contain non-finite values; rebuilding")
            return None
        return embeddings

    def save(self, embeddings: np.ndarray, metadata: dict[str, Any]) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        arr = np.asarray(embeddings, dtype=np.float32)
        np.savez(self.vectors_path, embeddings=arr)
        self.meta_path.write_text(json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8")
