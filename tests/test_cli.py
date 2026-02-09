"""Tests for the Click CLI commands."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import respx
from click.testing import CliRunner

from eliciteer.cli import main

BASE = "https://api.eliciteer.ai"


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


# ------------------------------------------------------------------
# create
# ------------------------------------------------------------------


@respx.mock
def test_create_text_output(runner: CliRunner) -> None:
    respx.post(f"{BASE}/topic").mock(
        return_value=httpx.Response(200, json={
            "topic_id": "abc-123",
            "link": "https://eliciteer.ai/interview/abc-123",
        })
    )

    result = runner.invoke(main, ["create", "My briefing"])

    assert result.exit_code == 0
    assert "abc-123" in result.output
    assert "Interview topic created" in result.output


@respx.mock
def test_create_json_output(runner: CliRunner) -> None:
    respx.post(f"{BASE}/topic").mock(
        return_value=httpx.Response(200, json={
            "topic_id": "abc-123",
            "link": "https://eliciteer.ai/interview/abc-123",
        })
    )

    result = runner.invoke(main, ["-o", "json", "create", "My briefing"])

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["topic_id"] == "abc-123"


@respx.mock
def test_create_with_all_options(runner: CliRunner) -> None:
    route = respx.post(f"{BASE}/topic").mock(
        return_value=httpx.Response(200, json={"topic_id": "t1", "link": "https://example.com"})
    )

    result = runner.invoke(main, [
        "create", "My briefing",
        "--name", "Alice",
        "--email", "alice@test.com",
        "--notify",
        "--webhook", "https://hook.test",
    ])

    assert result.exit_code == 0
    req_body = json.loads(route.calls[0].request.content)
    assert req_body["client_name"] == "Alice"
    assert req_body["client_email"] == "alice@test.com"
    assert req_body["notify_on_complete"] is True
    assert req_body["webhook_url"] == "https://hook.test"


@respx.mock
def test_create_connection_error(runner: CliRunner) -> None:
    respx.post(f"{BASE}/topic").mock(side_effect=httpx.ConnectError("refused"))

    result = runner.invoke(main, ["create", "briefing"])

    assert result.exit_code == 1
    assert "Could not connect" in result.output


# ------------------------------------------------------------------
# status
# ------------------------------------------------------------------


@respx.mock
def test_status_text_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/i1").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "topic_id": "t1",
            "status": "in_progress",
            "plan": [
                {"topic": "Features", "description": "What features", "status": "completed"},
                {"topic": "Budget", "description": "Budget info", "status": "in_progress"},
            ],
            "current_topic_index": 1,
            "created_at": "2024-01-15T10:00:00Z",
        })
    )

    result = runner.invoke(main, ["status", "i1"])

    assert result.exit_code == 0
    assert "in_progress" in result.output
    assert "Features" in result.output
    assert "Budget" in result.output


@respx.mock
def test_status_json_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/i1").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "status": "completed",
            "plan": [],
        })
    )

    result = runner.invoke(main, ["-o", "json", "status", "i1"])

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "completed"


@respx.mock
def test_status_not_found(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/bad-id").mock(
        return_value=httpx.Response(404, text="Not found")
    )

    result = runner.invoke(main, ["status", "bad-id"])

    assert result.exit_code == 1
    assert "not found" in result.output.lower()


# ------------------------------------------------------------------
# results
# ------------------------------------------------------------------


@respx.mock
def test_results_text_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/i1/collected-info").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "status": "completed",
            "collected_info": "- Item 1\n- Item 2",
            "interview_summary": "Summary of findings.",
        })
    )

    result = runner.invoke(main, ["results", "i1"])

    assert result.exit_code == 0
    assert "Summary of findings" in result.output
    assert "Item 1" in result.output


@respx.mock
def test_results_json_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/i1/collected-info").mock(
        return_value=httpx.Response(200, json={
            "interview_id": "i1",
            "status": "completed",
            "collected_info": "- Data",
            "interview_summary": "Summary",
        })
    )

    result = runner.invoke(main, ["-o", "json", "results", "i1"])

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["collected_info"] == "- Data"


@respx.mock
def test_results_not_found(runner: CliRunner) -> None:
    respx.get(f"{BASE}/interview/bad-id/collected-info").mock(
        return_value=httpx.Response(404, text="Not found")
    )

    result = runner.invoke(main, ["results", "bad-id"])

    assert result.exit_code == 1


# ------------------------------------------------------------------
# health
# ------------------------------------------------------------------


@respx.mock
def test_health_text_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={
            "status": "ok",
            "database": "connected and healthy",
        })
    )

    result = runner.invoke(main, ["health"])

    assert result.exit_code == 0
    assert "healthy" in result.output


@respx.mock
def test_health_json_output(runner: CliRunner) -> None:
    respx.get(f"{BASE}/health").mock(
        return_value=httpx.Response(200, json={
            "status": "ok",
            "database": "connected and healthy",
        })
    )

    result = runner.invoke(main, ["-o", "json", "health"])

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"


@respx.mock
def test_health_connection_error(runner: CliRunner) -> None:
    respx.get(f"{BASE}/health").mock(side_effect=httpx.ConnectError("refused"))

    result = runner.invoke(main, ["health"])

    assert result.exit_code == 1
    assert "Could not connect" in result.output


# ------------------------------------------------------------------
# configure
# ------------------------------------------------------------------


def test_configure_saves_config(runner: CliRunner, tmp_path: Path) -> None:
    config_file = tmp_path / "config.json"
    config_dir = tmp_path

    with (
        patch("eliciteer.cli.save_config") as mock_save,
        patch("eliciteer.config.CONFIG_FILE", config_file),
        patch("eliciteer.config.CONFIG_DIR", config_dir),
    ):
        mock_save.return_value = config_file

        result = runner.invoke(main, ["configure", "--api-key", "sk-test"])

        assert result.exit_code == 0
        mock_save.assert_called_once_with(api_key="sk-test", base_url=None)
        assert "Configuration saved" in result.output


def test_configure_no_args(runner: CliRunner) -> None:
    result = runner.invoke(main, ["configure"])

    assert result.exit_code == 1
    assert "Provide at least" in result.output


# ------------------------------------------------------------------
# Global options
# ------------------------------------------------------------------


@respx.mock
def test_custom_base_url(runner: CliRunner) -> None:
    custom_base = "https://custom.api.test"
    respx.get(f"{custom_base}/health").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )

    result = runner.invoke(main, ["--base-url", custom_base, "health"])

    assert result.exit_code == 0


# ------------------------------------------------------------------
# Config resolution
# ------------------------------------------------------------------


def test_config_resolution_order(tmp_path: Path) -> None:
    from eliciteer.config import Config

    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"api_key": "file-key", "base_url": "https://file.test"}))

    with (
        patch("eliciteer.config.CONFIG_FILE", config_file),
        patch.dict("os.environ", {"ELICITEER_API_KEY": "env-key", "ELICITEER_BASE_URL": "https://env.test"}),
    ):
        # CLI flags take priority
        config = Config.load(api_key="cli-key", base_url="https://cli.test")
        assert config.api_key == "cli-key"
        assert config.base_url == "https://cli.test"


def test_config_env_over_file(tmp_path: Path) -> None:
    from eliciteer.config import Config

    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"api_key": "file-key", "base_url": "https://file.test"}))

    with (
        patch("eliciteer.config.CONFIG_FILE", config_file),
        patch.dict("os.environ", {"ELICITEER_API_KEY": "env-key"}),
    ):
        config = Config.load()
        assert config.api_key == "env-key"
        assert config.base_url == "https://file.test"


def test_config_defaults(tmp_path: Path) -> None:
    from eliciteer.config import Config

    config_file = tmp_path / "nonexistent.json"

    with (
        patch("eliciteer.config.CONFIG_FILE", config_file),
        patch.dict("os.environ", {}, clear=True),
    ):
        # Remove env vars that might be set
        import os
        env = os.environ.copy()
        env.pop("ELICITEER_API_KEY", None)
        env.pop("ELICITEER_BASE_URL", None)

        with patch.dict("os.environ", env, clear=True):
            config = Config.load()
            assert config.api_key is None
            assert config.base_url == "https://api.eliciteer.ai"
