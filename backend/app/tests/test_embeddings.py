"""Unit tests for the local EmbeddingService (mocked by default; optional live BGE-M3 test)."""

import os
import threading
import time
import numpy as np
import pytest

from app.services.rag.embeddings import (
    EmbeddingInferenceError,
    EmbeddingService,
    EmbeddingUnavailableError,
)


class FakeSentenceModel:
    def __init__(self, *, dim: int = 1024, delay: float = 0.0, bad_value: float | None = None, fail: bool = False):
        self.dim = dim
        self.delay = delay
        self.bad_value = bad_value
        self.fail = fail
        self.calls = 0
        self.max_seq_length = 512

    def get_sentence_embedding_dimension(self) -> int:
        return self.dim

    def encode(self, texts, **kwargs):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("inference failed")
        is_single = isinstance(texts, str)
        count = 1 if is_single else len(texts)
        arr = np.ones((count, self.dim), dtype=np.float32)
        if self.bad_value is not None:
            arr[0, 0] = self.bad_value
        elif self.bad_value is None:
            arr = arr / np.linalg.norm(arr, axis=1, keepdims=True)
        return arr[0] if is_single else arr


def test_embedding_dimensions_normalization_and_batch_inference():
    fake = FakeSentenceModel(dim=1024)
    svc = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: fake)

    vec = svc.embed_text("Synthetic single query")
    assert vec.shape == (1024,)
    assert vec.dtype == np.float32
    assert np.isclose(np.linalg.norm(vec), 1.0, atol=1e-5)

    batch = svc.embed_documents(["Doc one", "Doc two"])
    assert batch.shape == (2, 1024)
    assert np.allclose(np.linalg.norm(batch, axis=1), 1.0, atol=1e-5)
    assert svc.embed_documents([]).shape == (0, 1024)


def test_empty_input_rejected():
    svc = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: FakeSentenceModel())
    with pytest.raises(ValueError):
        svc.embed_text("   ")
    with pytest.raises(ValueError):
        svc.embed_documents(["valid", "   "])


def test_model_caching_and_concurrent_initialization():
    loader_calls = 0
    lock = threading.Lock()

    def slow_loader(*args):
        nonlocal loader_calls
        time.sleep(0.03)
        with lock:
            loader_calls += 1
        return FakeSentenceModel(dim=1024)

    svc = EmbeddingService(expected_dimension=1024, model_loader=slow_loader)
    results = []
    threads = [threading.Thread(target=lambda: results.append(svc.get_model())) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert loader_calls == 1
    assert len(set(id(m) for m in results)) == 1
    assert svc.get_embedding_dimension() == 1024


def test_initialization_and_inference_failures_and_invalid_vectors():
    def broken_loader(*args):
        raise EmbeddingUnavailableError("no model files")

    unavailable = EmbeddingService(expected_dimension=1024, model_loader=broken_loader)
    assert unavailable.check_availability() is False
    with pytest.raises(EmbeddingUnavailableError):
        unavailable.embed_text("Synthetic text")

    failing_infer = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: FakeSentenceModel(fail=True))
    with pytest.raises(EmbeddingInferenceError):
        failing_infer.embed_text("Synthetic text")

    nan_infer = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: FakeSentenceModel(bad_value=float("nan")))
    with pytest.raises(EmbeddingInferenceError):
        nan_infer.embed_text("Synthetic text")

    zero_vec_model = FakeSentenceModel(dim=1024)
    zero_vec_model.encode = lambda *a, **kw: np.zeros(1024, dtype=np.float32)
    zero_svc = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: zero_vec_model)
    with pytest.raises(EmbeddingInferenceError):
        zero_svc.embed_text("Synthetic text")

    wrong_dim = EmbeddingService(expected_dimension=1024, model_loader=lambda *a: FakeSentenceModel(dim=384))
    with pytest.raises(EmbeddingInferenceError):
        wrong_dim.embed_text("Synthetic text")


@pytest.mark.skipif(os.getenv("RUN_LIVE_EMBEDDINGS") != "1", reason="Optional live BGE-M3 test (set RUN_LIVE_EMBEDDINGS=1)")
def test_live_bge_m3_offline_inference():
    svc = EmbeddingService(
        model_name="BAAI/bge-m3",
        revision="5617a9f61b028005a4858fdac845db406aefb181",
        device="cpu",
        expected_dimension=1024,
        local_files_only=True,
    )
    vec = svc.embed_text("Synthetic live embedding check.")
    assert vec.shape == (1024,)
    assert np.isclose(np.linalg.norm(vec), 1.0, atol=1e-5)
