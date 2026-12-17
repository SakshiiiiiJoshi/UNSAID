# UNSAID Support Skill Library

This directory holds UNSAID's **general, non-clinical Support Skill Library** ([support_skills.json](./support_skills.json)).

## Separation from Private User Data

- **General knowledge only:** Cards describe evidence-informed, non-clinical conversational support skills (active listening, grounding, boundary setting, tiny task steps, etc.).
- **Strict privacy boundary:** Private Memory Vault records, check-ins, and user conversations are **never** stored in or mixed with this library.

## Review Status & Governance

Every card carries an explicit `review_status`:

| Status | Meaning | Normal App Retrieval |
|---|---|---|
| `draft` | Authored for development/synthetic evaluation; **not professionally reviewed** | **Excluded** |
| `reviewed` | Checked for non-clinical scope, tone, and source accuracy | **Excluded** until approved |
| `approved` | Verified by qualified safety/clinical reviewer, sourced, and active | **Included** |
| `deprecated` | Superseded or retired | **Excluded** |

### Important Honesty & Safety Rule

- Having a `source_url` from WHO, NHS, or NIMH does **not** automatically make a card `approved`.
- **Current status:** All 24 initial cards in [support_skills.json](./support_skills.json) are marked **`draft`** (`last_reviewed_at: null`). No qualified mental-health professional review has been claimed or completed yet.
- During normal application operation (`allow_drafts=False`), the loader **excludes all `draft` cards**, so RAG safely returns empty retrieved context until cards undergo real review and promotion to `approved`.
- `draft` cards may only be loaded inside explicitly isolated synthetic development scripts (`backend/experiments/rag_demo.py`) and offline evaluation (`backend/evaluation/evaluate_retrieval.py`), never exposed via public API toggles.

## Card Schema Fields

Each card in `support_skills.json` validates against `KnowledgeCard`:
- `id`, `title`, `category`
- `contexts`, `keywords`
- `support_strategy`, `suggested_response_approach`
- `limitations`, `contraindications` (always preserved in retrieved context)
- `source_title`, `source_url`
- `review_status`, `version`, `last_reviewed_at`

## Quick Verification Commands

```fish
cd ~/Projects/UNSAID/backend
venv/bin/pytest app/tests/test_knowledge_loader.py -v
venv/bin/python -m experiments.rag_demo
```
