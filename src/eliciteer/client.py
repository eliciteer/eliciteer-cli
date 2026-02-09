"""HTTP client for the Eliciteer API."""

from __future__ import annotations

from typing import Any

import httpx

from eliciteer.exceptions import (
    APIError,
    AuthenticationError,
    ConnectionError,
    NotFoundError,
)

VERSION = "0.1.0"


class EliciteerClient:
    """Thin HTTP wrapper around the Eliciteer API.

    Usage::

        client = EliciteerClient(base_url="https://api.eliciteer.ai")
        result = client.create_topic("What features do you want?")
        print(result["link"])
    """

    def __init__(
        self,
        base_url: str = "https://api.eliciteer.ai",
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        headers: dict[str, str] = {"User-Agent": f"eliciteer-cli/{VERSION}"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        self._client = httpx.Client(
            base_url=base_url,
            headers=headers,
            timeout=timeout,
        )

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> EliciteerClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # API methods
    # ------------------------------------------------------------------

    def create_topic(
        self,
        text: str,
        *,
        client_name: str | None = None,
        client_email: str | None = None,
        notify_on_complete: bool = False,
        webhook_url: str | None = None,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Create a new interview topic from a briefing.

        Returns dict with ``topic_id`` and ``link``.
        """
        body: dict[str, Any] = {"text": text}
        if client_name is not None:
            body["client_name"] = client_name
        if client_email is not None:
            body["client_email"] = client_email
        if notify_on_complete:
            body["notify_on_complete"] = True
        if webhook_url is not None:
            body["webhook_url"] = webhook_url
        if system_prompt is not None:
            body["system_prompt"] = system_prompt

        return self._request("POST", "/topic", json=body)

    def start_interview(
        self,
        topic_id: str,
        *,
        participant_name: str | None = None,
        participant_email: str | None = None,
    ) -> dict[str, Any]:
        """Start a new interview session for an existing topic.

        Returns dict with ``interview_id``, ``topic_id``, and ``link``.
        """
        body: dict[str, Any] = {}
        if participant_name is not None:
            body["participant_name"] = participant_name
        if participant_email is not None:
            body["participant_email"] = participant_email

        return self._request("POST", f"/topic/{topic_id}/start", json=body)

    def get_interview(self, interview_id: str) -> dict[str, Any]:
        """Get the full interview state including messages, plan, and results."""
        return self._request("GET", f"/interview/{interview_id}")

    def get_collected_info(self, interview_id: str) -> dict[str, Any]:
        """Get collected information and metadata for an interview (lightweight)."""
        return self._request("GET", f"/interview/{interview_id}/collected-info")

    def send_message(
        self,
        interview_id: str,
        message: str,
        *,
        debug: bool = False,
    ) -> dict[str, Any]:
        """Send a chat message in an active interview."""
        return self._request(
            "POST",
            f"/interview/{interview_id}/chat",
            json={"message": message, "debug": debug},
        )

    def health(self) -> dict[str, Any]:
        """Check API health."""
        return self._request("GET", "/health")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        """Send an HTTP request and return the parsed JSON response."""
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.ConnectError as exc:
            raise ConnectionError(
                f"Could not connect to Eliciteer API at {self._client.base_url}. "
                "Is the server running?"
            ) from exc
        except httpx.TimeoutException as exc:
            raise ConnectionError(
                f"Request to {self._client.base_url} timed out."
            ) from exc

        if response.status_code == 404:
            raise NotFoundError(response.text)
        if response.status_code in (401, 403):
            raise AuthenticationError(
                "Authentication failed. Run `eliciteer configure` to set your API key."
            )
        if response.status_code >= 400:
            detail = response.text
            try:
                detail = response.json().get("detail", detail)
            except Exception:
                pass
            raise APIError(f"Server error ({response.status_code}): {detail}")

        return response.json()
