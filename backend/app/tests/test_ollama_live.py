"""Optional live integration tests for local Ollama (qwen2.5:3b).

Skipped by default so CI and offline runs stay deterministic.
Run explicitly with: RUN_LIVE_OLLAMA=1 ./venv/bin/pytest app/tests/test_ollama_live.py -v
"""

import os
import pytest

from app.core.config import Settings
from app.schemas.chat import ChatRequest
from app.services.llm_service import generate_chat_response, stream_chat_response
from app.services.providers.ollama_provider import OllamaProvider

LIVE_OLLAMA_ENABLED = os.getenv("RUN_LIVE_OLLAMA") == "1"


@pytest.mark.skipif(not LIVE_OLLAMA_ENABLED, reason="Optional live Ollama test (set RUN_LIVE_OLLAMA=1)")
@pytest.mark.anyio
async def test_live_ollama_qwen_fictional_conversation():
    provider = OllamaProvider(
        enabled=True,
        base_url="http://127.0.0.1:11434",
        default_model="qwen2.5:3b",
        num_ctx=4096,
        max_output_tokens=512,
        timeout_seconds=90.0,
    )
    models = await provider.list_models()
    assert "qwen2.5:3b" in models
    assert await provider.verify_model_available("qwen2.5:3b") is True

    cfg = Settings(
        SECRET_KEY="synthetic-live-ollama-test-key",
        LLM_PROVIDER="ollama",
        ALLOW_CLOUD_PROVIDERS=False,
        OLLAMA_ENABLED=True,
        OLLAMA_BASE_URL="http://127.0.0.1:11434",
        OLLAMA_MODEL="qwen2.5:3b",
        OLLAMA_NUM_CTX=4096,
        OLLAMA_MAX_OUTPUT_TOKENS=512,
        OLLAMA_TIMEOUT_SECONDS=90.0,
    )
    resp = await generate_chat_response(
        ChatRequest(
            message="Fictional test: I have a quiet evening ahead and want one gentle grounding suggestion in two sentences.",
            mode="calm",
            provider="ollama",
        ),
        user_id="fictional-ollama-user",
        cfg=cfg,
    )
    assert resp.fallback_used is False
    assert resp.provider_used == "ollama"
    assert resp.model_used == "qwen2.5:3b"
    assert resp.inference_location == "on_device"
    assert len(resp.reply.strip()) > 0
    assert resp.usage is not None and resp.usage.total_tokens > 0

    chunks = [
        c
        async for c in stream_chat_response(
            ChatRequest(
                message="Fictional test: Reply in one short calming sentence.",
                mode="calm",
                provider="ollama",
            ),
            user_id="fictional-ollama-user",
            cfg=cfg,
        )
    ]
    assert "".join(chunks).strip()
