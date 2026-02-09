"""Tests for the EliciteerClient HTTP wrapper."""

from __future__ import annotations

import httpx
import pytest
import respx

from eliciteer.client import EliciteerClient
from eliciteer.exceptions import (
    APIError,
    AuthenticationError,
    ConnectionError,
    NotFoundError,
)

BASE = "https://api.eliciteer.ai"


@pytest.fixture()
def client() -> EliciteerClient:
    return EliciteerClient(base_url=BASE, api_key="test-key")


# ------------------------------------------------------------------
# create_topic
# ------------------------------------------------------------------


@respx.mock
def test_create_topic_minimal(client: EliciteerClient) -> None:
    route = respx.post(f"{BASE}/topic").mock(
        return_value=httpx.Response(200, json={
            "topic_id": "abc-123",
            "link": "https://eliciteer.ai/interview/abc-123",
        })
    )

    result = client.create_topic("Tell me about your needs")

    assert result["topic_id"] == "abc-123"
    assert "link" in result
    req = route.calls[0].request
    body = req.content.decode()
    assert "Tell me about your needs" in body


@respx.mock
def test_create_topic_all_options(client: EliciteerClient) -> None:
    respx.post(f"{BASE}/topic").mock(
        return_value=httpx.Response(200, json={"topic_id": "t1", "link": "https://example.com"})
    )

    result = client.create_topic(
        "briefing",
        client_name="Alice",
        client_email="alice@test.com",
        notify_on_complete=True,
        webhook_url="https://hook.test",
        system_prompt="Be friendly.",
    )

    assert result["topic_id"] == "t1"


# ------------------------------------------------------------------
# start_interview
# ------------------------------------------------------------------


@respx.mock
def test_start_interview(client: EliciteerClient) -> None:
    respx.post(f"{BASE}/topic/t1/start").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "topic_id": "t1",
            "link": "https://eliciteer.ai/interview/i1",
        })
    )

    result = client.start_interview("t1", participant_name="Bob")
    assert result["interview_id"] == "i1"


# ------------------------------------------------------------------
# get_interview
# ------------------------------------------------------------------


@respx.mock
def test_get_interview(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/interview/i1").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "status": "in_progress",
            "plan": [],
        })
    )

    result = client.get_interview("i1")
    assert result["status"] == "in_progress"


# ------------------------------------------------------------------
# get_collected_info
# ------------------------------------------------------------------


@respx.mock
def test_get_collected_info(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/interview/i1/collected-info").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "status": "completed",
            "collected_info": "- Item 1",
            "interview_summary": "Summary here",
        })
    )

    result = client.get_collected_info("i1")
    assert result["status"] == "completed"
    assert result["collected_info"] == "- Item 1"


# ------------------------------------------------------------------
# send_message
# ------------------------------------------------------------------


@respx.mock
def test_send_message(client: EliciteerClient) -> None:
    respx.post(f"{BASE}/interview/i1/chat").mock(
        return_value=httpx.Response(200, json={
            "response": "Thanks for sharing!",
            "status": "continue",
            "is_complete": False,
        })
    )

    result = client.send_message("i1", "I need reporting")
    assert result["response"] == "Thanks for sharing!"


# ------------------------------------------------------------------
# health
# ------------------------------------------------------------------


@respx.mock
def test_health(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={
            "status": "ok",
            "database": "connected and healthy",
        })
    )

    result = client.health()
    assert result["status"] == "ok"


# ------------------------------------------------------------------
# Error handling
# ------------------------------------------------------------------


@respx.mock
def test_404_raises_not_found(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/interview/bad-id").mock(
        return_value=httpx.Response(404, text="Not found")
    )

    with pytest.raises(NotFoundError):
        client.get_interview("bad-id")


@respx.mock
def test_401_raises_auth_error(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(401, text="Unauthorized")
    )

    with pytest.raises(AuthenticationError):
        client.health()


@respx.mock
def test_403_raises_auth_error(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(403, text="Forbidden")
    )

    with pytest.raises(AuthenticationError):
        client.health()


@respx.mock
def test_500_raises_api_error(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(500, json={"detail": "Internal failure"})
    )

    with pytest.raises(APIError, match="Internal failure"):
        client.health()


@respx.mock
def test_connection_error(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(side_effect=httpx.ConnectError("refused"))

    with pytest.raises(ConnectionError, match="Could not connect"):
        client.health()


@respx.mock
def test_timeout_error(client: EliciteerClient) -> None:
    respx.get(f"{BASE}/health").mock(side_effect=httpx.ReadTimeout("timed out"))

    with pytest.raises(ConnectionError, match="timed out"):
        client.health()


# ------------------------------------------------------------------
# Headers
# ------------------------------------------------------------------


@respx.mock
def test_user_agent_header(client: EliciteerClient) -> None:
    route = respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )

    client.health()

    req = route.calls[0].request
    assert "eliciteer-cli/" in req.headers["user-agent"]


@respx.mock
def test_auth_header_when_key_set(client: EliciteerClient) -> None:
    route = respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )

    client.health()

    req = route.calls[0].request
    assert req.headers["authorization"] == "Bearer test-key"


@respx.mock
def test_no_auth_header_when_no_key() -> None:
    no_key_client = EliciteerClient(base_url=BASE)
    route = respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )

    no_key_client.health()

    req = route.calls[0].request
    assert "authorization" not in req.headers


# ------------------------------------------------------------------
# Context manager
# ------------------------------------------------------------------


def test_context_manager() -> None:
    with EliciteerClient(base_url=BASE) as client:
        assert client is not None
