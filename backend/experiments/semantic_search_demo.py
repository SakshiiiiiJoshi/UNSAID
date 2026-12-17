"""Phase 4.3 — Semantic Search Demonstration using BGE-M3 + NumPy."""

from __future__ import annotations

import time
import numpy as np
from sentence_transformers import SentenceTransformer

FICTIONAL_DOCS = [
    {
        "id": "doc_01",
        "title": "Academic Overwhelm — Breaking Tasks Down",
        "text": "When college deadlines pile up, break one large assignment into a 10-minute starting step.",
    },
    {
        "id": "doc_02",
        "title": "Present-Moment Grounding — 5-4-3-2-1",
        "text": "When your mind races or feels blank, notice five things you see and four things you can feel.",
    },
    {
        "id": "doc_03",
        "title": "Boundary Setting — Saying No Gently",
        "text": "You can decline extra commitments kindly without over-explaining or feeling guilty.",
    },
    {
        "id": "doc_04",
        "title": "Active Listening — Reflecting Without Fixing",
        "text": "Sometimes someone needs to be heard and validated before hearing practical advice.",
    },
    {
        "id": "doc_05",
        "title": "Loneliness — Small Social Micro-Connections",
        "text": "Feeling isolated can soften with one low-pressure message to a trusted classmate or friend.",
    },
]

SYNTHETIC_QUERIES = [
    ("en", "My exams are tomorrow and my brain is shutting down from stress."),
    ("hi", "पढ़ाई का बहुत दबाव है और मुझे समझ नहीं आ रहा कहाँ से शुरू करूँ।"),
    ("mr", "माझं मन खूप अस्वस्थ आहे, शांत वाटण्यासाठी काहीतरी सोपं सांग."),
    ("hinglish", "Yaar friend ko mana kaise karu bina bura lage?"),
]


def main() -> None:
    t_load = time.perf_counter()
    model = SentenceTransformer("BAAI/bge-m3", device="cpu", local_files_only=True)
    load_ms = (time.perf_counter() - t_load) * 1000

    doc_texts = [f"{d['title']}: {d['text']}" for d in FICTIONAL_DOCS]
    t_doc = time.perf_counter()
    doc_embeddings = np.asarray(model.encode(doc_texts, batch_size=4, normalize_embeddings=True), dtype=np.float32)
    doc_ms = (time.perf_counter() - t_doc) * 1000

    print(f"Model loaded in {load_ms:.1f} ms | Indexed {len(FICTIONAL_DOCS)} docs in {doc_ms:.1f} ms")
    print(f"Doc matrix shape: {doc_embeddings.shape}, dtype: {doc_embeddings.dtype}\n")

    for lang, query in SYNTHETIC_QUERIES:
        t0 = time.perf_counter()
        q_vec = np.asarray(model.encode(query, normalize_embeddings=True), dtype=np.float32)
        scores = doc_embeddings @ q_vec
        ranked_idx = np.argsort(-scores)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        print(f"Query [{lang}]: {query}")
        print(f"Execution time: {elapsed_ms:.2f} ms")
        for rank, idx in enumerate(ranked_idx[:3], start=1):
            doc = FICTIONAL_DOCS[int(idx)]
            print(f"  #{rank} {doc['id']} ({scores[idx]:.4f}) — {doc['title']}")
        print()


if __name__ == "__main__":
    main()
