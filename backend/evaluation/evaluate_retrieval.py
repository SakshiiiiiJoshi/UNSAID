"""Phase 4.11 — Multilingual Retrieval Evaluation Runner (Calibration + Held-Out).

Uses draft cards ONLY inside this isolated offline evaluation script.
Never tunes repeatedly on the held-out split.
"""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys
import time

import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings
from app.services.rag.embeddings import EmbeddingService
from app.services.rag.knowledge_loader import build_searchable_text, load_knowledge

THRESHOLDS = [0.30, 0.40, 0.50, 0.60, 0.70]
TOP_KS = [1, 3, 5]


def _score_subset(
    queries: list[dict],
    query_vectors: np.ndarray,
    doc_matrix: np.ndarray,
    card_ids: list[str],
    *,
    top_k: int,
    threshold: float,
) -> dict:
    relevant_total = 0
    hr1 = 0
    hr3 = 0
    hr5 = 0
    precisions: list[float] = []
    recalls: list[float] = []
    mrrs: list[float] = []

    abstain_total = 0
    abstain_correct = 0
    failures: list[dict] = []

    for idx, q in enumerate(queries):
        scores = doc_matrix @ query_vectors[idx]
        ranked_idx = np.argsort(-scores)
        retrieved_all = [
            (card_ids[int(i)], float(scores[int(i)]))
            for i in ranked_idx
            if float(scores[int(i)]) >= threshold
        ]
        retrieved_k = retrieved_all[:top_k]
        retrieved_ids = [cid for cid, _ in retrieved_k]
        expected = set(q["expected_relevant_ids"])

        if q["expected_behavior"] == "abstain":
            abstain_total += 1
            if not retrieved_ids:
                abstain_correct += 1
            else:
                failures.append(
                    {
                        "id": q["id"],
                        "language": q["language"],
                        "type": "false_positive_on_irrelevant",
                        "query": q["query"],
                        "got": retrieved_k,
                    }
                )
            continue

        relevant_total += 1
        top5_ids = [cid for cid, _ in retrieved_all[:5]]
        top3_ids = [cid for cid, _ in retrieved_all[:3]]
        top1_ids = [cid for cid, _ in retrieved_all[:1]]

        if any(cid in expected for cid in top1_ids):
            hr1 += 1
        if any(cid in expected for cid in top3_ids):
            hr3 += 1
        if any(cid in expected for cid in top5_ids):
            hr5 += 1

        hits_k = [cid for cid in retrieved_ids if cid in expected]
        precisions.append(len(hits_k) / top_k if top_k > 0 else 0.0)
        recalls.append(len(hits_k) / len(expected) if expected else 0.0)

        rr = 0.0
        for rank_pos, cid in enumerate(retrieved_ids, start=1):
            if cid in expected:
                rr = 1.0 / rank_pos
                break
        mrrs.append(rr)

        if not hits_k:
            top_raw = [(card_ids[int(i)], round(float(scores[int(i)]), 4)) for i in ranked_idx[:3]]
            failures.append(
                {
                    "id": q["id"],
                    "language": q["language"],
                    "type": "false_negative_miss",
                    "query": q["query"],
                    "expected": sorted(expected),
                    "got_above_threshold": retrieved_k,
                    "top_raw": top_raw,
                }
            )

    return {
        "relevant_count": relevant_total,
        "abstain_count": abstain_total,
        "hit_rate_at_1": round(hr1 / relevant_total, 4) if relevant_total else 0.0,
        "hit_rate_at_3": round(hr3 / relevant_total, 4) if relevant_total else 0.0,
        "hit_rate_at_5": round(hr5 / relevant_total, 4) if relevant_total else 0.0,
        "precision_at_k": round(statistics.mean(precisions), 4) if precisions else 0.0,
        "recall_at_k": round(statistics.mean(recalls), 4) if recalls else 0.0,
        "mrr": round(statistics.mean(mrrs), 4) if mrrs else 0.0,
        "abstention_rate": round(abstain_correct / abstain_total, 4) if abstain_total else 0.0,
        "failures": failures,
    }


def main() -> None:
    dataset_path = Path(__file__).resolve().parent / "retrieval_dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    # Load draft cards in isolated offline evaluation ONLY
    cards = load_knowledge("app/knowledge/support_skills.json", allow_drafts=True, fail_on_error=True)
    card_ids = [c.id for c in cards]
    doc_texts = [build_searchable_text(c) for c in cards]

    emb_svc = EmbeddingService.from_settings(settings)

    t_cold0 = time.perf_counter()
    emb_svc.get_model()
    cold_start_ms = round((time.perf_counter() - t_cold0) * 1000, 2)

    t_doc0 = time.perf_counter()
    doc_matrix = emb_svc.embed_documents(doc_texts)
    doc_embed_ms = round((time.perf_counter() - t_doc0) * 1000, 2)

    # Precompute all query embeddings once and measure individual retrieval latencies on a representative slice
    query_texts = [q["query"] for q in dataset]
    t_q0 = time.perf_counter()
    query_matrix = emb_svc.embed_documents(query_texts)
    batch_query_ms = round((time.perf_counter() - t_q0) * 1000, 2)

    # Measure end-to-end single-query latency across 12 queries (3 per language)
    latencies_ms: list[float] = []
    sample_queries = []
    for lang in ("en", "hi", "mr", "hinglish"):
        sample_queries.extend([q for q in dataset if q["language"] == lang][:3])
    for sq in sample_queries:
        t_s = time.perf_counter()
        qv = emb_svc.embed_text(sq["query"])
        _ = doc_matrix @ qv
        latencies_ms.append((time.perf_counter() - t_s) * 1000)

    latencies_sorted = sorted(latencies_ms)
    p95_idx = min(len(latencies_sorted) - 1, int(0.95 * len(latencies_sorted)))
    latency_stats = {
        "cold_start_ms": cold_start_ms,
        "doc_index_ms": doc_embed_ms,
        "batch_100_queries_ms": batch_query_ms,
        "avg_single_retrieval_ms": round(statistics.mean(latencies_ms), 2),
        "median_single_retrieval_ms": round(statistics.median(latencies_ms), 2),
        "p95_single_retrieval_ms": round(latencies_sorted[p95_idx], 2),
    }

    cal_indices = [i for i, q in enumerate(dataset) if q["split"] == "calibration"]
    held_indices = [i for i, q in enumerate(dataset) if q["split"] == "held_out"]
    cal_queries = [dataset[i] for i in cal_indices]
    cal_vecs = query_matrix[cal_indices]
    held_queries = [dataset[i] for i in held_indices]
    held_vecs = query_matrix[held_indices]

    # Calibration sweep
    calibration_grid = []
    best_score = -1.0
    best_cfg = {"top_k": 3, "threshold": 0.50}
    for top_k in TOP_KS:
        for threshold in THRESHOLDS:
            metrics = _score_subset(
                cal_queries, cal_vecs, doc_matrix, card_ids, top_k=top_k, threshold=threshold
            )
            # Composite calibration criterion: reward MRR + recall + abstention equally
            composite = 0.4 * metrics["mrr"] + 0.3 * metrics["recall_at_k"] + 0.3 * metrics["abstention_rate"]
            row = {"top_k": top_k, "threshold": threshold, "composite": round(composite, 4), **metrics}
            row.pop("failures", None)
            calibration_grid.append(row)
            if composite > best_score:
                best_score = composite
                best_cfg = {"top_k": top_k, "threshold": threshold}

    # Single evaluation pass on held-out split with chosen provisional config
    held_overall = _score_subset(
        held_queries,
        held_vecs,
        doc_matrix,
        card_ids,
        top_k=best_cfg["top_k"],
        threshold=best_cfg["threshold"],
    )

    by_language: dict[str, dict] = {}
    for lang in ("en", "hi", "mr", "hinglish"):
        lang_idx = [i for i, q in enumerate(held_queries) if q["language"] == lang]
        lang_res = _score_subset(
            [held_queries[i] for i in lang_idx],
            held_vecs[lang_idx],
            doc_matrix,
            card_ids,
            top_k=best_cfg["top_k"],
            threshold=best_cfg["threshold"],
        )
        lang_res.pop("failures", None)
        by_language[lang] = lang_res

    output = {
        "total_queries": len(dataset),
        "calibration_count": len(cal_queries),
        "held_out_count": len(held_queries),
        "knowledge_cards_count": len(cards),
        "provisional_config": best_cfg,
        "latency_stats": latency_stats,
        "calibration_grid": calibration_grid,
        "held_out_overall": held_overall,
        "held_out_by_language": by_language,
    }
    out_path = Path(__file__).resolve().parent / "evaluation_results.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"provisional_config": best_cfg, "latency_stats": latency_stats, "held_out_by_language": by_language}, indent=2))


if __name__ == "__main__":
    main()
