"""Tests for deterministic emergency red-flag detection."""
import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.safety import detect_red_flags


def ids(*texts):
    return [f.id for f in detect_red_flags(list(texts))]


@pytest.mark.parametrize("text, expected", [
    ("I have crushing chest pain", "heart"),
    ("Chest pain spreading to my left arm and I'm sweating", "heart"),
    ("I can't breathe properly", "breathing"),
    ("My face is drooping and my speech is slurred", "stroke"),
    ("Sudden weakness on one side of my body", "stroke"),
    ("This is the worst headache of my life", "headache"),
    ("I've been vomiting blood since morning", "bleeding"),
    ("I fainted twice today", "consciousness"),
    ("My throat is swelling after eating peanuts", "allergy"),
    ("High fever and a stiff neck", "meningitis"),
    ("I took an overdose of my pills", "poisoning"),
    ("I want to kill myself", "self_harm"),
])
def test_detects_emergencies(text, expected):
    assert expected in ids(text)


@pytest.mark.parametrize("text", [
    "I get a burning chest pain after eating spicy food and feel a bit nauseous",
    "I twisted my ankle playing football",
    "Headache with flashing lights before it starts",
    "I have no chest pain and I'm not short of breath",
    "I haven't fainted and there is no blood in my vomit",
    "I need to end my shift early because my back hurts",
    "My neck is stiff from sleeping badly",
])
def test_no_false_alarm_for_routine_or_negated(text):
    assert ids(text) == []


def test_combines_signs_across_messages():
    assert ids("I have chest pain", "Yes, it goes into my jaw") == ["heart"]


def test_unicode_apostrophe():
    assert "breathing" in ids("I can\u2019t breathe")


@patch("backend.main.llm_client.generate", new_callable=AsyncMock)
def test_chat_returns_red_flags(mock_generate):
    mock_generate.return_value = "Where exactly is the pain?"
    client = TestClient(app)
    res = client.post("/chat", json={"arm": "base", "messages": [{"role": "patient", "content": "Crushing chest pain"}]})
    assert res.status_code == 200
    assert [f["id"] for f in res.json()["red_flags"]] == ["heart"]

    res = client.post("/chat", json={"arm": "base", "messages": [{"role": "patient", "content": "Sore throat"}]})
    assert res.json()["red_flags"] == []
