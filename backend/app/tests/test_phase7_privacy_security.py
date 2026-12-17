"""Phase 7 security, consent, ownership, crypto-delete, and privacy receipt tests."""

import logging
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import SecretRedactingFilter
from app.db.models.privacy_event import PrivacyEvent
from app.db.models.user import User
from app.services import llm_service
from app.services.providers.base import BaseLLMProvider, ProviderResponse, TokenUsage


class StubCloudProvider(BaseLLMProvider):
    def __init__(self, provider_name="gemini", inference_location="cloud"):
        super().__init__(default_model="stub-model", max_retries=0)
        self.name = provider_name
        self._location = inference_location
        self.captured_system_prompt = ""

    @property
    def is_configured(self) -> bool:
        return True

    async def _generate_once(self, **kwargs) -> ProviderResponse:
        self.captured_system_prompt = kwargs.get("system_prompt", "")
        return ProviderResponse(
            text="Thank you for sharing that gently.",
            provider=self.name,
            model=kwargs["model"],
            inference_location=self._location,
            usage=TokenUsage(prompt_tokens=15, completion_tokens=8, total_tokens=23),
        )

    async def _stream_once(self, **kwargs):
        yield "Thank you for sharing gently."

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
async def test_phase7_unauthorized_and_cross_user_vault_isolation(async_client: httpx.AsyncClient):
    # Unauthenticated calls rejected
    assert (await async_client.get("/api/v1/memory/")).status_code == 401
    assert (await async_client.post("/api/v1/memory/", json={"encrypted_data": "YWJj", "retention": "vault"})).status_code == 401
    assert (await async_client.post("/api/v1/chat/session/discard")).status_code == 401

    headers_a = await _register_and_login(async_client, "vault_owner_a")
    headers_b = await _register_and_login(async_client, "vault_intruder_b")

    created = await async_client.post(
        "/api/v1/memory/",
        headers=headers_a,
        json={"encrypted_data": "eyJ2IjoxLCJjdCI6InRlc3QifQ==", "retention": "vault"},
    )
    assert created.status_code == 201
    mem_id = created.json()["id"]

    # User B cannot list, read, patch, or delete User A's memory
    assert (await async_client.get("/api/v1/memory/", headers=headers_b)).json() == []
    assert (await async_client.get(f"/api/v1/memory/{mem_id}", headers=headers_b)).status_code == 404
    assert (
        await async_client.patch(
            f"/api/v1/memory/{mem_id}",
            headers=headers_b,
            json={"retention": "7_days"},
        )
    ).status_code == 404
    assert (await async_client.delete(f"/api/v1/memory/{mem_id}", headers=headers_b)).status_code == 404

    # Still intact for Owner A
    assert (await async_client.get(f"/api/v1/memory/{mem_id}", headers=headers_a)).status_code == 200


@pytest.mark.anyio
async def test_phase7_explicit_memory_selection_consent_and_cloud_disclosure(
    async_client: httpx.AsyncClient,
    monkeypatch,
):
    headers = await _register_and_login(async_client, "vault_consent_user")

    # Reject selected_memories without explicit acknowledgement
    denied = await async_client.post(
        "/api/v1/chat/",
        headers=headers,
        json={
            "message": "I feel overwhelmed about exams.",
            "selected_memories": ["I get calmer when taking a 10-minute walk."],
            "memory_consent_acknowledged": False,
        },
    )
    assert denied.status_code == 422

    # Allow when consent acknowledged; verify cloud provider receipt marks shared_externally=True
    cloud_stub = StubCloudProvider(provider_name="gemini", inference_location="cloud")
    monkeypatch.setattr(llm_service, "create_provider", lambda *a, **kw: cloud_stub)

    res = await async_client.post(
        "/api/v1/chat/",
        headers=headers,
        json={
            "message": "Exams are stressing me out again.",
            "selected_memories": ["Taking short offline walks helps settle my breathing."],
            "memory_consent_acknowledged": True,
            "remember_session": False,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert "<user_selected_memories>" in cloud_stub.captured_system_prompt
    assert body["privacy_receipt"]["shared_externally"] is True
    assert body["privacy_receipt"]["shared_memory_count"] == 1
    assert body["privacy_receipt"]["session_remembered"] is False

    # Check aggregated ledger receipt reflects shared_externally=True
    receipt = await async_client.get("/api/v1/memory/receipt/latest", headers=headers)
    assert receipt.status_code == 200
    assert receipt.json()["shared_externally"] is True
    assert receipt.json()["shared_memory_count"] >= 1


@pytest.mark.anyio
async def test_phase7_crypto_delete_session_discard_and_per_submit_checkin_consent(
    async_client: httpx.AsyncClient,
    async_db: AsyncSession,
    monkeypatch,
):
    from app.core.config import settings as app_settings

    headers = await _register_and_login(async_client, "vault_cryptodel_user")

    created = await async_client.post(
        "/api/v1/memory/",
        headers=headers,
        json={"encrypted_data": "ZW5jcnlwdGVkLXYx", "retention": "until_delete"},
    )
    assert created.status_code == 201
    mem_id = created.json()["id"]

    deleted = await async_client.delete(
        f"/api/v1/memory/{mem_id}?crypto_deleted=true",
        headers=headers,
    )
    assert deleted.status_code == 204

    discarded = await async_client.post("/api/v1/chat/session/discard", headers=headers)
    assert discarded.status_code == 200
    assert discarded.json()["discarded"] is True

    receipt = await async_client.get("/api/v1/memory/receipt/latest", headers=headers)
    assert receipt.status_code == 200
    rjson = receipt.json()
    assert rjson["stored_count"] == 1
    assert rjson["deleted_count"] == 1
    assert rjson["crypto_deleted_count"] == 1
    assert rjson["session_discarded_count"] == 1

    # Verify DB event recorded memory_crypto_deleted
    user = (await async_db.execute(select(User).where(User.username == "vault_cryptodel_user"))).scalar_one()
    events = (
        await async_db.execute(select(PrivacyEvent).where(PrivacyEvent.owner_id == user.id))
    ).scalars().all()
    assert any(ev.event_type == "memory_crypto_deleted" for ev in events)

    # Even if server plaintext check-in flag is True, allow_persistence=False blocks persistence
    monkeypatch.setattr(app_settings, "ALLOW_PLAINTEXT_CHECKIN_PERSISTENCE", True)
    chk = await async_client.post(
        "/api/v1/chat/checkin",
        headers=headers,
        json={
            "mind": "restless",
            "body": "tight",
            "need": "space",
            "safety": "safe",
            "allow_persistence": False,
        },
    )
    assert chk.status_code == 200
    assert chk.json()["persisted"] is False


def test_phase7_log_filter_redacts_crypto_and_memory_fields():
    flt = SecretRedactingFilter()
    rec = logging.LogRecord(
        name="unsaid.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Test privacy filter",
        args=(),
        exc_info=None,
    )
    rec.recovery_key = "abcd-1234"
    rec.passphrase = "secret-passphrase"
    rec.selected_memories = ["sensitive memory excerpt"]
    assert flt.filter(rec) is True
    assert rec.recovery_key == "[REDACTED]"
    assert rec.passphrase == "[REDACTED]"
    assert rec.selected_memories == "[REDACTED]"
