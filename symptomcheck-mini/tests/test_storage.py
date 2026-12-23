"""Tests for anonymous consultation storage in Supabase (HTTP is faked; no database needed)."""
import asyncio
import json
import uuid
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

import backend.main as main
from backend.storage import ConsultationStore

URL = "https://example.supabase.co"
KEY = "service-role-test-key"


class Recorder:
    """httpx transport that records requests and answers with a fixed status."""

    def __init__(self, status=201, error=None):
        self.status, self.error, self.requests = status, error, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.error:
            raise self.error
        return httpx.Response(self.status, text="" if self.status < 300 else '{"message":"boom"}')

    def transport(self):
        return httpx.MockTransport(self)


def save(store, **overrides):
    args = dict(
        consultation_id=str(uuid.uuid4()), client="web", arm="dynamic", model="m",
        messages=[{"role": "patient", "content": "headache"}, {"role": "assistant", "content": "How long?"}],
        complete=False, ddx_result=None, explanation=None, red_flags=[],
    )
    args.update(overrides)
    return asyncio.run(store.save_consultation(**args))


def test_disabled_without_config():
    rec = Recorder()
    store = ConsultationStore(url="", service_key="", transport=rec.transport())
    assert not store.enabled
    assert save(store) is False
    assert rec.requests == []


def test_upserts_row_with_service_key():
    rec = Recorder()
    store = ConsultationStore(url=URL + "/", service_key=KEY, transport=rec.transport())
    cid = str(uuid.uuid4())
    assert save(store, consultation_id=cid, red_flags=["heart"]) is True

    (req,) = rec.requests
    assert req.method == "POST"
    assert str(req.url) == f"{URL}/rest/v1/consultations"
    assert req.headers["apikey"] == KEY
    assert req.headers["authorization"] == f"Bearer {KEY}"
    assert "resolution=merge-duplicates" in req.headers["prefer"]
    row = json.loads(req.content)
    assert row["id"] == cid
    assert row["patient_turns"] == 1
    assert row["red_flags"] == ["heart"]
    assert "created_at" not in row  # keeps the value from the first insert


def test_error_log_never_contains_patient_text(caplog):
    class Leaky(Recorder):
        def __call__(self, request):
            self.requests.append(request)
            return httpx.Response(400, json={"code": "23514", "message": "violates check constraint",
                                             "details": "Failing row contains (..., I have crushing chest pain, ...)"})
    store = ConsultationStore(url=URL, service_key=KEY, transport=Leaky().transport())
    assert save(store, messages=[{"role": "patient", "content": "I have crushing chest pain"}]) is False
    assert "23514" in caplog.text
    assert "chest pain" not in caplog.text


def test_failures_are_swallowed():
    for rec in (Recorder(status=401), Recorder(error=httpx.ConnectError("down"))):
        store = ConsultationStore(url=URL, service_key=KEY, transport=rec.transport())
        assert save(store) is False


@patch("backend.main.llm_client.generate", new_callable=AsyncMock)
def test_chat_stores_consultation_in_background(mock_generate):
    mock_generate.return_value = "Where does it hurt?"
    rec = Recorder()
    cid = str(uuid.uuid4())
    with patch.object(main, "store", ConsultationStore(url=URL, service_key=KEY, transport=rec.transport())):
        res = TestClient(main.app).post("/chat", json={
            "arm": "structured", "client": "mobile", "consultation_id": cid,
            "messages": [{"role": "patient", "content": "Crushing chest pain"}],
        })
    assert res.status_code == 200
    (req,) = rec.requests
    row = json.loads(req.content)
    assert row["id"] == cid and row["client"] == "mobile" and row["arm"] == "structured"
    assert row["messages"][-1] == {"role": "assistant", "content": "Where does it hurt?"}
    assert row["red_flags"] == ["heart"]


@patch("backend.main.llm_client.generate", new_callable=AsyncMock)
def test_chat_without_consultation_id_is_not_stored(mock_generate):
    mock_generate.return_value = "Where does it hurt?"
    rec = Recorder()
    with patch.object(main, "store", ConsultationStore(url=URL, service_key=KEY, transport=rec.transport())):
        res = TestClient(main.app).post("/chat", json={"arm": "base", "messages": [{"role": "patient", "content": "hi"}]})
    assert res.status_code == 200
    assert rec.requests == []


def test_chat_rejects_malformed_consultation_id():
    res = TestClient(main.app).post("/chat", json={
        "arm": "base", "consultation_id": "not-a-uuid", "messages": [{"role": "patient", "content": "hi"}],
    })
    assert res.status_code == 422
