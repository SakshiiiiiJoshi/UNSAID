"""Reusable CPU-safe local embedding service for UNSAID RAG.

Privacy & Safety Guarantees:
- Never logs private query text or persists query embeddings.
- Lazy, thread-safe initialization (never blocks backend startup).
- Bounded concurrent inference via semaphore to protect 16 GB RAM budget.
- Enforces trust_remote_code=False and offline local_files_only support.
"""

from __future__ import annotations

import threading
from typing import Any, Callable, Sequence

import numpy as np

from app.core.config import Settings, settings as default_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingError(Exception):
    """Base exception for embedding initialization or inference failures."""


class EmbeddingUnavailableError(EmbeddingError):
    """Raised when the embedding model cannot be loaded or initialized."""


class EmbeddingInferenceError(EmbeddingError):
    """Raised when embedding generation fails or yields invalid vectors."""


def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
    """L2-normalize a 1D or 2D float32 array without dividing by zero."""
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        if norm == 0.0:
            raise EmbeddingInferenceError("Zero-magnitude embedding vector encountered")
        return arr / norm
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    if np.any(norms == 0.0):
        raise EmbeddingInferenceError("Zero-magnitude embedding vector encountered in batch")
    return arr / norms


def _validate_vectors(arr: np.ndarray, expected_dim: int) -> np.ndarray:
    if not np.all(np.isfinite(arr)):
        raise EmbeddingInferenceError("Embedding vector contains NaN or Inf")
    actual_dim = arr.shape[-1]
    if actual_dim != expected_dim:
        raise EmbeddingInferenceError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {actual_dim}"
        )
    return _l2_normalize(arr)


def _default_model_loader(
    model_name: str,
    revision: str | None,
    device: str,
    local_files_only: bool,
    max_seq_length: int,
) -> Any:
    try:
        from sentence_transformers import SentenceTransformer

        kwargs: dict[str, Any] = {
            "device": device,
            "local_files_only": local_files_only,
            "trust_remote_code": False,
        }
        if revision:
            kwargs["revision"] = revision
        model = SentenceTransformer(model_name, **kwargs)
        model.max_seq_length = max_seq_length
        return model
    except Exception as exc:
        raise EmbeddingUnavailableError(
            f"Failed to load embedding model '{model_name}': {type(exc).__name__}"
        ) from exc


class EmbeddingService:
    """Thread-safe lazy embedding service with bounded CPU concurrency."""

    def __init__(
        self,
        *,
        model_name: str = "BAAI/bge-m3",
        revision: str | None = "5617a9f61b028005a4858fdac845db406aefb181",
        device: str = "cpu",
        expected_dimension: int = 1024,
        batch_size: int = 4,
        max_length: int = 512,
        local_files_only: bool = True,
        max_concurrent_inference: int = 1,
        model_loader: Callable[..., Any] | None = None,
    ) -> None:
        self.model_name = model_name
        self.revision = revision or None
        self.device = device
        self.expected_dimension = expected_dimension
        self.batch_size = batch_size
        self.max_length = max_length
        self.local_files_only = local_files_only
        self._model_loader = model_loader or _default_model_loader
        self._init_lock = threading.Lock()
        self._inference_sem = threading.BoundedSemaphore(max(1, max_concurrent_inference))
        self._model: Any | None = None

    @classmethod
    def from_settings(cls, cfg: Settings | None = None) -> "EmbeddingService":
        active = cfg or default_settings
        return cls(
            model_name=active.RAG_EMBEDDING_MODEL,
            revision=active.RAG_EMBEDDING_REVISION,
            device=active.RAG_EMBEDDING_DEVICE,
            expected_dimension=active.RAG_EMBEDDING_DIMENSION,
            batch_size=active.RAG_EMBEDDING_BATCH_SIZE,
            max_length=active.RAG_EMBEDDING_MAX_LENGTH,
            local_files_only=active.RAG_LOCAL_FILES_ONLY,
            max_concurrent_inference=active.RAG_MAX_CONCURRENT_INFERENCE,
        )

    def get_model(self) -> Any:
        """Return cached embedding model, initializing lazily and thread-safely."""
        if self._model is not None:
            return self._model
        with self._init_lock:
            if self._model is None:
                logger.info(
                    "Initializing local embedding model",
                    extra={
                        "model": self.model_name,
                        "device": self.device,
                        "local_files_only": self.local_files_only,
                    },
                )
                self._model = self._model_loader(
                    self.model_name,
                    self.revision,
                    self.device,
                    self.local_files_only,
                    self.max_length,
                )
        return self._model

    def reset_cache(self) -> None:
        with self._init_lock:
            self._model = None

    def get_embedding_dimension(self) -> int:
        if self._model is not None and hasattr(self._model, "get_sentence_embedding_dimension"):
            dim = self._model.get_sentence_embedding_dimension()
            if isinstance(dim, int) and dim > 0:
                return dim
        return self.expected_dimension

    def check_availability(self) -> bool:
        try:
            self.get_model()
            return True
        except EmbeddingUnavailableError:
            return False

    def embed_text(self, text: str) -> np.ndarray:
        """Generate a normalized 1D float32 embedding for a single non-empty string."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Cannot embed empty text")
        cleaned = text.strip()
        model = self.get_model()
        with self._inference_sem:
            try:
                raw = model.encode(
                    cleaned,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            except Exception as exc:
                raise EmbeddingInferenceError(
                    f"Single-text embedding failed: {type(exc).__name__}"
                ) from exc

        arr = np.asarray(raw, dtype=np.float32)
        if arr.ndim == 2 and arr.shape[0] == 1:
            arr = arr[0]
        if arr.ndim != 1:
            raise EmbeddingInferenceError(f"Expected 1D vector, got shape {arr.shape}")
        return _validate_vectors(arr, self.expected_dimension)

    def embed_documents(self, documents: Sequence[str]) -> np.ndarray:
        """Generate normalized 2D float32 embeddings (N, D) for a sequence of texts."""
        if not documents:
            return np.empty((0, self.expected_dimension), dtype=np.float32)
        cleaned = [doc.strip() for doc in documents]
        if any(not doc for doc in cleaned):
            raise ValueError("Document batch contains empty text")

        model = self.get_model()
        with self._inference_sem:
            try:
                raw = model.encode(
                    cleaned,
                    batch_size=self.batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            except Exception as exc:
                raise EmbeddingInferenceError(
                    f"Batch document embedding failed: {type(exc).__name__}"
                ) from exc

        arr = np.asarray(raw, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] != len(cleaned):
            raise EmbeddingInferenceError(
                f"Expected shape ({len(cleaned)}, {self.expected_dimension}), got {arr.shape}"
            )
        return _validate_vectors(arr, self.expected_dimension)


_default_service_lock = threading.Lock()
_default_service: EmbeddingService | None = None


def _get_default_service() -> EmbeddingService:
    global _default_service
    if _default_service is None:
        with _default_service_lock:
            if _default_service is None:
                _default_service = EmbeddingService.from_settings()
    return _default_service


def reset_embedding_service() -> None:
    """Reset module-level embedding singleton (intended for tests)."""
    global _default_service
    with _default_service_lock:
        if _default_service is not None:
            _default_service.reset_cache()
        _default_service = None


def get_embedding_model() -> Any:
    return _get_default_service().get_model()


def embed_text(text: str) -> np.ndarray:
    return _get_default_service().embed_text(text)


def embed_documents(documents: Sequence[str]) -> np.ndarray:
    return _get_default_service().embed_documents(documents)


def get_embedding_dimension() -> int:
    return _get_default_service().get_embedding_dimension()


def check_embedding_availability() -> bool:
    return _get_default_service().check_availability()
