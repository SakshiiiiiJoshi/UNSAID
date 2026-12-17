"""Phase 4.3 — Manual Cosine Similarity Demonstration using NumPy."""

from __future__ import annotations

import numpy as np


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine_similarity(A, B) = dot(A, B) / (norm(A) * norm(B)) safely."""
    norm_a = float(np.linalg.norm(vec_a))
    norm_b = float(np.linalg.norm(vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / (norm_a * norm_b))


def normalize_rows(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize rows safely so zero-magnitude rows remain zero."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    safe_norms = np.where(norms == 0.0, 1.0, norms)
    return matrix / safe_norms


def main() -> None:
    print("=== Manual NumPy Cosine Similarity Demo ===")
    v1 = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    v_identical = np.array([2.0, 4.0, 6.0], dtype=np.float32)  # scaled identical direction
    v_ortho_a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    v_ortho_b = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    v_opposite = np.array([-1.0, -2.0, -3.0], dtype=np.float32)
    v_zero = np.array([0.0, 0.0, 0.0], dtype=np.float32)

    print(f"Identical direction (scaled): {cosine_similarity(v1, v_identical):.4f}")
    print(f"Orthogonal vectors:           {cosine_similarity(v_ortho_a, v_ortho_b):.4f}")
    print(f"Opposite vectors:             {cosine_similarity(v1, v_opposite):.4f}")
    print(f"Zero-magnitude vector:        {cosine_similarity(v1, v_zero):.4f}")

    # Matrix multiplication on L2-normalized vectors equals cosine similarity
    docs = np.array(
        [
            [3.0, 4.0, 0.0],
            [0.0, 5.0, 0.0],
            [-3.0, -4.0, 0.0],
        ],
        dtype=np.float32,
    )
    query = np.array([[6.0, 8.0, 0.0]], dtype=np.float32)
    docs_norm = normalize_rows(docs)
    query_norm = normalize_rows(query)[0]
    scores = docs_norm @ query_norm
    print(f"Normalized doc norms:         {np.linalg.norm(docs_norm, axis=1).round(4).tolist()}")
    print(f"Matrix-mul cosine scores:     {scores.round(4).tolist()}")

    # Semantic similarity between fictional sentences using local BGE-M3
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-m3", device="cpu", local_files_only=True)
    sentences = [
        "I feel overwhelmed by my exam deadlines and cannot focus.",
        "Too many assignments are piling up and I am stressed.",
        "I would like to practice saying no politely to my friend.",
        "The weather forecast predicts light rain tomorrow afternoon.",
    ]
    embeddings = model.encode(sentences, normalize_embeddings=True)
    sim_matrix = embeddings @ embeddings.T
    print("\n=== Sentence Cosine Similarity Matrix (BGE-M3 CPU) ===")
    for i, s in enumerate(sentences):
        row_scores = [round(float(sim_matrix[i, j]), 4) for j in range(len(sentences))]
        print(f"[{i}] {s[:52]:52s} -> {row_scores}")


if __name__ == "__main__":
    main()
