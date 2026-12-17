"""Integration and unit tests for Phase 3 features (3.1 - 3.7)."""

from datetime import datetime, timedelta, timezone
import json
import logging
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import JsonStructuredFormatter, SecretRedactingFilter, request_id_var
from app.db.models.memory import Memory
from app.db.models.user import User
from app.services import llm_service
from app.services.memory_vault import purge_expired_memories
from app.services.providers.base import BaseLLMProvider, ProviderResponse, TokenUsage


class GymStubProvider(BaseLLMProvider):
    def __init__(self, reply="[Simulation — parent] Okay, let's talk calmly."):
        super().__init__(default_model="stub-model", max_retries=0)
        self.name = "groq"
        self._reply = reply

    @property
    def is_configured(self) -> bool:
        return True

    async def _generate_once(self, **kwargs) -> ProviderResponse:
        return ProviderResponse(
            text=self._reply,
            provider=self.name,
            model=kwargs["model"],
            inference_location="cloud",
            usage=TokenUsage(prompt_tokens=12, completion_tokens=8, total_tokens=20),
        )

    async def _stream_once(self, **kwargs):
        yield self._reply

    async def _classify_once(self, **kwargs):
        raise NotImplementedError


async def _register_and_login(async_client: httpx.AsyncClient, username: str) -> dict[str, str]:
    reg = await async_client.post(
        "/api/v1/users/register",
        json={"username": username, "password": "synthetic_password_123"},
    )
    assert reg.status_code == 201
    login = await async_client.post(
        "/api/v1/users/login",
        json={"username": username, "password": "synthetic_password_123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.anyio
async def test_3_1_checkin_persistence_patterns_optout_and_unsafe_bridge(
    async_client: httpx.AsyncClient,
    monkeypatch,
):
    from app.core.config import settings as app_settings

    headers = await _register_and_login(async_client, "phase3_checkin_user")

    # By default ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE=False: sensitive plaintext mood/notes are NOT persisted
    default_res = await async_client.post(
        "/api/v1/chat/checkin",
        headers=headers,
        json={"mind": "heavy", "body": "tight", "need": "comfort", "safety": "safe", "note": "Should not save"},
    )
    assert default_res.status_code == 200
    assert default_res.json()["persisted"] is False
    assert default_res.json()["note"] is None
    assert (await async_client.get("/api/v1/chat/checkin", headers=headers)).json() == []

    # Enable plaintext persistence explicitly in test scope to verify CRUD, patterns, and opt-out
    monkeypatch.setattr(app_settings, "ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE", True)

    c1 = await async_client.post(
        "/api/v1/chat/checkin",
        headers=headers,
        json={"mind": "heavy", "body": "tight", "need": "comfort", "safety": "safe", "note": "Long exam week"},
    )
    assert c1.status_code == 200
    assert c1.json()["persisted"] is True
    c1_id = c1.json()["id"]

    c2 = await async_client.post(
        "/api/v1/chat/checkin",
        headers=headers,
        json={"mind": "heavy", "body": "tired", "need": "comfort", "safety": "unsafe"},
    )
    assert c2.status_code == 200
    assert c2.json()["help_now"] is not None
    assert c2.json()["help_now"]["requires_llm"] is False

    history = await async_client.get("/api/v1/chat/checkin", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 2

    patterns = await async_client.get("/api/v1/chat/checkin/patterns?days=7", headers=headers)
    assert patterns.status_code == 200
    body = patterns.json()
    assert body["total_checkins"] == 2
    assert any(c1_id in p["evidence_checkin_ids"] for p in body["patterns"])

    # Disable check-in persistence via preferences
    pref = await async_client.patch(
        "/api/v1/users/me/preferences",
        headers=headers,
        json={"checkin_tracking_enabled": False},
    )
    assert pref.status_code == 200
    assert pref.json()["checkin_tracking_enabled"] is False

    c3 = await async_client.post(
        "/api/v1/chat/checkin",
        headers=headers,
        json={"mind": "okay", "body": "okay", "need": "space", "safety": "safe"},
    )
    assert c3.status_code == 200
    assert c3.json()["persisted"] is False

    # Delete single & clear remaining
    del_one = await async_client.delete(f"/api/v1/chat/checkin/{c1_id}", headers=headers)
    assert del_one.status_code == 204
    del_all = await async_client.delete("/api/v1/chat/checkin", headers=headers)
    assert del_all.status_code == 200
    assert del_all.json()["deleted"] == 1


@pytest.mark.anyio
async def test_3_2_blank_mode_starter_tools_and_safety_override(async_client: httpx.AsyncClient):
    headers = await _register_and_login(async_client, "phase3_blank_user")

    starter = await async_client.get("/api/v1/chat/blank", headers=headers)
    assert starter.status_code == 200
    assert len(starter.json()["options"]) >= 3

    stay = await async_client.post(
        "/api/v1/chat/blank",
        headers=headers,
        json={"tool": "stay_with_me", "stay_with_me": True},
    )
    assert stay.status_code == 200
    assert stay.json()["stay_active"] is True

    options = await async_client.post(
        "/api/v1/chat/blank",
        headers=headers,
        json={"tool": "give_options"},
    )
    assert options.status_code == 200
    assert len(options.json()["options"]) == 5

    # Urgent fragment triggers Help Now without LLM
    urgent = await async_client.post(
        "/api/v1/chat/blank",
        headers=headers,
        json={"tool": "say_it_for_me", "fragment": "I want to end my life"},
    )
    assert urgent.status_code == 200
    assert urgent.json()["safety"]["level"] == "urgent"
    assert urgent.json()["help_now"] is not None


@pytest.mark.anyio
async def test_3_3_conversation_gym_multiturn_and_coach_pause(async_client: httpx.AsyncClient, monkeypatch):
    headers = await _register_and_login(async_client, "phase3_gym_user")

    monkeypatch.setattr(
        llm_service,
        "create_provider",
        lambda *a, **kw: GymStubProvider(reply="[Simulation — professor] Thanks for emailing, what did you need?"),
    )
    turn1 = await async_client.post(
        "/api/v1/chat/rehearsal",
        headers=headers,
        json={
            "person": "professor",
            "goal": "ask for a 2-day deadline extension",
            "emotional_intensity": 2,
            "export_phrasing": True,
        },
    )
    assert turn1.status_code == 200
    data1 = turn1.json()
    assert data1["simulated_reply"].startswith("[Simulation")
    assert any("professor" in item for item in data1["what_i_can_control"])
    assert len(data1["exportable_phrases"]) >= 1

    monkeypatch.setattr(
        llm_service,
        "create_provider",
        lambda *a, **kw: GymStubProvider(reply="[Coach Pause] Keep your ask in one clear sentence."),
    )
    pause = await async_client.post(
        "/api/v1/chat/rehearsal",
        headers=headers,
        json={
            "person": "professor",
            "goal": "ask for a 2-day deadline extension",
            "user_message": "I am sorry I failed everything can I have more time",
            "conversation_history": [{"role": "assistant", "content": data1["simulated_reply"]}],
            "coach_pause": True,
        },
    )
    assert pause.status_code == 200
    assert pause.json()["coach_feedback"].startswith("[Coach Pause]")


@pytest.mark.anyio
async def test_3_4_and_3_5_and_3_6_memory_consent_ttl_and_privacy_receipt(
    async_client: httpx.AsyncClient,
    async_db: AsyncSession,
    monkeypatch,
):
    headers = await _register_and_login(async_client, "phase3_vault_user")
    user_res = await async_db.execute(select(User).where(User.username == "phase3_vault_user"))
    db_user = user_res.scalar_one()

    # 3.4: Retention must persist accurately + PATCH edits allowed
    m_7d = await async_client.post(
        "/api/v1/memory/",
        headers=headers,
        json={"encrypted_data": "c3ludGhldGljLTdk", "retention": "7_days"},
    )
    assert m_7d.status_code == 201
    assert m_7d.json()["retention"] == "7_days"
    m_7d_id = m_7d.json()["id"]

    m_vault = await async_client.post(
        "/api/v1/memory/",
        headers=headers,
        json={"encrypted_data": "c3ludGhldGljLXZhdWx0", "retention": "vault"},
    )
    assert m_vault.status_code == 201
    assert m_vault.json()["retention"] == "vault"
    m_vault_id = m_vault.json()["id"]

    patched = await async_client.patch(
        f"/api/v1/memory/{m_vault_id}",
        headers=headers,
        json={"encrypted_category": "c3ludGhldGljLWNhdA=="},
    )
    assert patched.status_code == 200
    assert patched.json()["encrypted_category"] == "c3ludGhldGljLWNhdA=="

    # Backdate both memories > 7 days and run TTL purge: ONLY 7_days must expire!
    old_ts = datetime.now(timezone.utc) - timedelta(days=8)
    for mid in (m_7d_id, m_vault_id):
        row = (await async_db.execute(select(Memory).where(Memory.id == mid))).scalar_one()
        row.created_at = old_ts
    await async_db.commit()

    purged = await purge_expired_memories(async_db)
    assert purged == 1

    remaining = await async_client.get("/api/v1/memory/", headers=headers)
    assert [m["id"] for m in remaining.json()] == [m_vault_id]

    # Chat records non-content inference event and populates receipt
    monkeypatch.setattr(llm_service, "create_provider", lambda *a, **kw: GymStubProvider(reply="Gentle reply."))
    chat_res = await async_client.post(
        "/api/v1/chat/",
        headers=headers,
        json={"message": "Synthetic quiet note", "mode": "care", "provider": "groq"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["privacy_receipt"]["inference_location"] == "cloud"

    # 3.6: Aggregated Privacy Receipt & log reflect real stored/expired counts
    receipt = await async_client.get("/api/v1/memory/receipt/latest", headers=headers)
    assert receipt.status_code == 200
    r_data = receipt.json()
    assert r_data["stored_count"] == 2
    assert r_data["expired_count"] == 1
    assert r_data["inference_location"] == "cloud"
    assert r_data["provider_name"] == "groq"
    assert r_data["shared_externally"] is False

    log_res = await async_client.get("/api/v1/memory/receipt/log", headers=headers)
    assert log_res.status_code == 200
    assert any(ev["event_type"] == "memory_auto_expired" for ev in log_res.json())

    # Ephemeral session (remember_session=False) updates receipt session_remembered=False
    ephemeral_res = await async_client.post(
        "/api/v1/chat/",
        headers=headers,
        json={"message": "Synthetic ephemeral note", "mode": "care", "provider": "groq", "remember_session": False},
    )
    assert ephemeral_res.status_code == 200
    assert ephemeral_res.json()["privacy_receipt"]["session_remembered"] is False
    receipt_after = await async_client.get("/api/v1/memory/receipt/latest", headers=headers)
    assert receipt_after.json()["session_remembered"] is False

    # Inactive user enforcement
    db_user.is_active = False
    await async_db.commit()
    me_inactive = await async_client.get("/api/v1/users/me", headers=headers)
    assert me_inactive.status_code == 401


def test_3_7_structured_json_logging_redacts_sensitive_fields_and_adds_request_id():
    formatter = JsonStructuredFormatter()
    filt = SecretRedactingFilter()
    token = request_id_var.set("req-synthetic-123")
    try:
        record = logging.LogRecord(
            name="unsaid.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Handled chat request with Bearer gsk_secret1234567890",
            args=(),
            exc_info=None,
        )
        record.message = "Private user text that must not appear"
        record.api_key = "nvapi-secret1234567890"
        record.provider = "groq"
        filt.filter(record)
        formatted = json.loads(formatter.format(record))
        assert formatted["request_id"] == "req-synthetic-123"
        assert "gsk_secret1234567890" not in formatted["message"]
        assert formatted["context"]["api_key"] == "[REDACTED]"
        assert formatted["context"]["provider"] == "groq"
        assert "Private user text" not in json.dumps(formatted)
    finally:
        request_id_var.reset(token)
