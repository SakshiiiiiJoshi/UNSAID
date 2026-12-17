# Phase 4.10 — Vector Database Readiness Assessment

## 1. Current Observed Environment & Baseline

- **PostgreSQL installed on host:** `18.7` (`pacman`: `postgresql 18.7-1`, `pgvector 1.0.0-1` available in Arch repos — **not installed** and no vector migrations applied).
- **Current Support Skill Library:** `24` general non-clinical cards (`backend/app/knowledge/support_skills.json`).
- **Embedding model:** `BAAI/bge-m3` (`1024`-dimensional `float32` normalized dense vectors).
- **Current retrieval index size in memory:** $24 \times 1024 \times 4\text{ bytes} = 98,304\text{ bytes} \approx 96\text{ KB}$ (under 0.1 MB).
- **Measured model RAM footprint (CPU):** ~`2.0 GB` RSS (dominated by BGE-M3 weights, not the vector array).
- **Measured exact cosine matrix-multiply time:** `< 1 ms` for the NumPy dot product (`doc_matrix @ query_vec`), with query embedding generation (`~115–130 ms` on AMD Ryzen 5 5600H CPU) dominating end-to-end latency.

---

## 2. Storage & Retrieval Comparison

| Engine | Search Type | Storage & Index Overhead | Operational Complexity | Best Fit |
|---|---|---|---|---|
| **NumPy (`@` matrix multiply)** | Exact nearest-neighbor (brute force) | Negligible (`~96 KB` for 24 cards; `~4 MB` for 1,000 cards) | **Minimal** — pure Python/NumPy + `.npz` cache | Current UNSAID library (`< 5,000` general cards) |
| **FAISS** | Exact (`IndexFlatIP`) or ANN (`IVF`, `HNSW`) | In-process C++ index + binary persistence | Medium — adds native C++ index lifecycle | Single-node large read-only corpora (`10k–1M+` vectors) |
| **Chroma** | Local/server ANN (HNSW + SQLite/DuckDB metadata) | Extra disk store + service/dependency surface | High — extra dependency tree & drift from Postgres | Rapid prototyping when no relational DB exists |
| **PostgreSQL + `pgvector`** | Exact (`<=>` seq scan) or ANN (`HNSW`, `IVFFlat`) | Reuses existing PostgreSQL instance; HNSW graph uses ~1.5–2× vector RAM | Low-Medium once Postgres is already running in production | Transactional filtering + `> 5,000` general cards or multi-worker shared index |

---

## 3. Technical Concepts

- **Exact Nearest-Neighbor (Exact NN):** Computes similarity against every stored vector (`O(N · D)`). Zero recall loss, deterministic ranking, no index-build tuning.
- **Approximate Nearest-Neighbor (ANN):** Uses graph or partitioning structures to search only a subset of vectors in sub-linear time, trading a small recall loss (`~1–5%`) for speed at large `N`.
- **IVFFlat:** Inverted File with Flat quantization. Clusters vectors into `lists` via k-means; queries probe `probes` nearest clusters. Requires training (`lists` tuning) and re-clustering as data shifts.
- **HNSW:** Hierarchical Navigable Small World multi-layer proximity graph. Faster query-time recall/latency tradeoff than IVFFlat and incremental inserts, at the cost of higher RAM and index build time.
- **Cosine Similarity vs. Cosine Distance:**
  - Cosine similarity $\in [-1, 1]$ (`1.0` = identical direction): $\frac{A \cdot B}{\|A\|\|B\|}$.
  - Cosine distance (`pgvector` `<=>` operator) $= 1 - \text{cosine\_similarity} \in [0, 2]$ (`0.0` = identical).

---

## 4. Proposed Future PostgreSQL + `pgvector` Schema (Deferred)

**Privacy rule:** This table stores **only general Support Skill Library embeddings** — **never** private user memories, check-ins, or user query embeddings.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE knowledge_embeddings (
    knowledge_card_id VARCHAR(100) PRIMARY KEY,
    embedding vector(1024) NOT NULL,
    model_id VARCHAR(160) NOT NULL,
    model_revision VARCHAR(64) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    knowledge_version VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Added only when N exceeds exact-scan budget (e.g. > 5,000 rows):
-- CREATE INDEX idx_knowledge_embeddings_hnsw
--     ON knowledge_embeddings USING hnsw (embedding vector_cosine_ops);
```

---

## 5. Measurable Criteria to Migrate from NumPy to `pgvector`

Remain on **NumPy + `.npz` disk cache** until **one or more** of these measurable thresholds is met:

1. **Corpus scale:** General approved knowledge library grows past **`5,000` cards** (or exact NumPy dot-product latency alone exceeds **`15 ms` P95**).
2. **Multi-worker / horizontal API scaling:** Multiple stateless API workers need shared dynamic updates to approved knowledge without restarting or duplicating `.npz` caches.
3. **Complex relational pre-filtering:** Retrieval requires transactional SQL joins across review audit tables, regional editions, and tags inside one query.
