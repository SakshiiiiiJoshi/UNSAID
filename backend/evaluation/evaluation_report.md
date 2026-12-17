# Phase 4.11 — Multilingual Retrieval Evaluation Report

> **Scope & Honesty Notice:** Evaluated in an isolated synthetic environment using **24 `draft` cards** from [support_skills.json](../app/knowledge/support_skills.json) and **100 synthetic queries** ([retrieval_dataset.json](./retrieval_dataset.json)). Retrieval accuracy reflects semantic matching only and does **not** represent clinical validation.

---

## 1. Dataset & Protocol

- **Embedding Model:** `BAAI/bge-m3` (`revision=5617a9f61b028005a4858fdac845db406aefb181`, `1024`-dim `float32`, CPU `local_files_only=True`).
- **Dataset:** `100` synthetic queries (`25` English, `25` Hindi, `25` Marathi, `25` Hinglish), split into:
  - **Calibration split:** `40` queries (`36` relevant, `4` irrelevant/abstain — `10` per language).
  - **Held-out split:** `60` queries (`52` relevant, `8` irrelevant/abstain — `15` per language).
- **Procedure:** Document and query embeddings were precomputed once. Thresholds `[0.30, 0.40, 0.50, 0.60, 0.70]` and Top-K `[1, 3, 5]` were swept on the **calibration** split only; the selected provisional config was evaluated once on the **held-out** split.

---

## 2. Latency & Resource Measurements (AMD Ryzen 5 5600H CPU, ~16 GB RAM)

| Metric | Measured Value |
|---|---|
| Model cold-start load (`BAAI/bge-m3`, offline) | `5,479.41 ms` (`~5.48 s`, cold) / `~1.71 s` (warm OS page cache) |
| Indexing `24` cards (`batch_size=4`) | `4,946.24 ms` (cached on disk to `< 2 ms` on subsequent loads) |
| Batch embedding `100` queries | `5,067.42 ms` |
| Single-query end-to-end retrieval (avg / median / P95) | `113.73 ms` / `114.66 ms` / `119.09 ms` |
| Peak process RSS | `~2,021 MB` (`~2.0 GB`) |

---

## 3. Calibration Sweep Results (`40` Queries)

Selected provisional configuration on calibration split (maximizing `0.4*MRR + 0.3*Recall@K + 0.3*Abstention`): **`top_k = 5, threshold = 0.40`** (`composite = 0.8592`).

| Top-K | Threshold | Hit@1 | Hit@3 | Hit@5 | Precision@K | Recall@K | MRR | Abstention (4) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.30 | 0.8333 | 0.9167 | 0.9444 | 0.8333 | 0.4259 | 0.8333 | 0.0000 |
| 1 | 0.40 | 0.8333 | 0.9167 | 0.9444 | 0.8333 | 0.4259 | 0.8333 | 1.0000 |
| 1 | 0.50 | 0.6667 | 0.7500 | 0.7500 | 0.6667 | 0.3426 | 0.6667 | 1.0000 |
| 3 | 0.40 | 0.8333 | 0.9167 | 0.9444 | 0.3889 | 0.5880 | 0.8704 | 1.0000 |
| 3 | 0.50 | 0.6667 | 0.7500 | 0.7500 | 0.2963 | 0.4491 | 0.7037 | 1.0000 |
| **5** | **0.40** | **0.8333** | **0.9167** | **0.9444** | **0.2722** | **0.6944** | **0.8773** | **1.0000** |
| 5 | 0.50 | 0.6667 | 0.7500 | 0.7500 | 0.2056 | 0.5185 | 0.7037 | 1.0000 |
| 5 | 0.60 | 0.2222 | 0.2222 | 0.2222 | 0.0500 | 0.1250 | 0.2222 | 1.0000 |
| 5 | 0.70 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |

---

## 4. Held-Out Evaluation Results (`60` Queries @ `top_k = 5, threshold = 0.40`)

### Overall Held-Out (`52` Relevant, `8` Abstain)

- **Hit Rate@1:** `0.8077` (`42/52`)
- **Hit Rate@3:** `0.9423` (`49/52`)
- **Hit Rate@5:** `1.0000` (`52/52` — **0 false-negative misses**)
- **Precision@5:** `0.2385`
- **Recall@5:** `0.7628`
- **MRR:** `0.8843`
- **Irrelevant-Query Abstention Rate:** `0.2500` (`2/8` rejected; `6/8` false positives in `[0.419, 0.460]`)

### Grouped by Language

| Language | Relevant | Abstain | Hit@1 | Hit@3 | Hit@5 | Precision@5 | Recall@5 | MRR | Abstention |
|---|---|---|---|---|---|---|---|---|---|
| **English (`en`)** | 13 | 2 | 0.9231 | 1.0000 | 1.0000 | 0.2615 | 0.7436 | 0.9615 | 0.0000 |
| **Marathi (`mr`)** | 13 | 2 | 0.9231 | 0.9231 | 1.0000 | 0.2308 | 0.7692 | 0.9385 | 0.5000 |
| **Hindi (`hi`)** | 13 | 2 | 0.7692 | 1.0000 | 1.0000 | 0.2308 | 0.7692 | 0.8846 | 0.0000 |
| **Hinglish (`hinglish`)** | 13 | 2 | 0.6154 | 0.8462 | 1.0000 | 0.2308 | 0.7692 | 0.7526 | 0.5000 |

### Side-by-Side Comparison: `Top-K=3, threshold=0.50` vs. `Top-K=5, threshold=0.40` (Held-Out `60` Queries)

| Metric / Language | `Top-K=3, threshold=0.50` | `Top-K=5, threshold=0.40` |
|---|---|---|
| **Overall Hit@1** | `0.7692` | `0.8077` |
| **Overall Hit@3** | `0.8462` | `0.9423` |
| **Overall Hit@5** | `0.8654` | `1.0000` |
| **Overall Precision@K** | **`0.3013`** | `0.2385` |
| **Overall Recall@K** | `0.5801` | `0.7628` |
| **Overall MRR** | `0.8077` | `0.8843` |
| **Irrelevant-Query Rejection (Abstention)** | **`1.0000` (`8/8`)** | `0.2500` (`2/8`) |
| **English (`en`) Hit@1 / MRR / Abstention** | `0.9231` / `0.9615` / `1.00` | `0.9231` / `0.9615` / `0.00` |
| **Hindi (`hi`) Hit@1 / MRR / Abstention** | `0.7692` / `0.8846` / `1.00` | `0.7692` / `0.8846` / `0.00` |
| **Marathi (`mr`) Hit@1 / MRR / Abstention** | `0.9231` / `0.9231` / `1.00` | `0.9231` / `0.9385` / `0.50` |
| **Hinglish (`hinglish`) Hit@1 / MRR / Abstention** | `0.4615` / `0.4615` / `1.00` | `0.6154` / `0.7526` / `0.50` |

---

## 5. Error Analysis & Observations

1. **Irrelevant-Query False Positives (`6/8` on held-out at `0.40`):**
   - `q_en_24` (*"How do I fix a Python KeyError in a dictionary?"*) matched `skill_22_problem_decomposition` at `0.4600`.
   - `q_hi_25` (*"आज का मौसम पूर्वानुमान क्या है?"*) matched `skill_16_uncertainty` at `0.4578`.
   - `q_en_25` (`0.4312`), `q_mr_24` (`0.4291`), `q_hi_24` (`0.4199`), `q_hl_24` (`0.4193`).
   - **Root cause:** BGE-M3 dense cosine similarity has a baseline semantic noise floor around `0.40–0.46` even for unrelated queries when documents are rich instructional paragraphs. Every single false positive fell **strictly below `0.47`**.
2. **Language Disparity (Hinglish Lag):**
   - English (`MRR = 0.9615`) and Marathi (`MRR = 0.9385`) outperformed Hindi (`MRR = 0.8846`) and especially Hinglish (`MRR = 0.7526`, `Hit@1 = 0.6154`).
   - **Root cause:** Romanized Hindi/Marathi words (`padhai`, `ghabrahat`, `mana karna`) are underrepresented relative to Devanagari and English in BGE-M3's pretraining distribution.
3. **Why Application Defaults Stay `RAG_TOP_K=3`, `RAG_MIN_SIMILARITY=0.50`:**
   - In production, `RAGPipeline.retrieve_for_ece()` does **not** embed noisy raw chat text directly—it queries using the **normalized English ECE strategy/need summary** (`build_minimal_retrieval_query(ece)`), which scored `0.63–0.75` in [rag_demo.py](../experiments/rag_demo.py). Keeping `RAG_MIN_SIMILARITY=0.50` and `RAG_TOP_K=3` rejects the entire `0.40–0.46` noise band while keeping context concise (`<= 3` cards) and preserving low-latency prompts.

---

## 6. Recommended Improvements (Future Work)

1. Expand `keywords` / `contexts` with curated Romanized Hinglish & Marathi phrases once cards undergo human review.
2. Pair dense BGE-M3 retrieval with lightweight lexical/BM25 score fusion or a domain-relevance gate before passing borderline (`0.45–0.52`) hits.
3. Obtain qualified clinical/safety review before promoting any `draft` card to `approved`.
