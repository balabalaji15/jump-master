"""OpenAI Responses reply options: reasoning effort and reply detail are sent
in the request body only when chosen, validated at config load, and ignored
from a working-directory config file."""

import json

import httpx
import pytest

from freefall.config import Config, ConfigError, load_config
from freefall.providers.base import Frame, Message
from freefall.providers import openai_responses
from freefall.providers.openai_responses import OpenAIResponses


@pytest.mark.parametrize("extra, expected", [
    ({}, {}),
    ({"reasoning_effort": "high"}, {"reasoning": {"effort": "high"}}),
    ({"verbosity": "low"}, {"text": {"verbosity": "low"}}),
    ({"reasoning_effort": "medium", "verbosity": "high"},
     {"reasoning": {"effort": "medium"}, "text": {"verbosity": "high"}}),
])
def test_chosen_reply_options_are_sent_and_defaults_add_nothing(extra, expected):
    import asyncio

    seen = []

    def handle(request):
        seen.append(json.loads(request.content))

        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.output_text.delta","delta":"ok"}\n\n'
                yield b'data: {"type":"response.completed","response":{"status":"completed"}}\n\n'

        return httpx.Response(200, stream=Stream())

    from contextlib import contextmanager
    from unittest.mock import patch

    @contextmanager
    def mock_http(h):
        client = httpx.AsyncClient(transport=httpx.MockTransport(h))
        with patch("freefall.providers.openai_responses.client", return_value=client):
            yield client

    provider = OpenAIResponses(api_key="test", **extra)

    async def run():
        with mock_http(handle):
            return [x async for x in provider.stream([Message("user", "Hi")], images=[Frame(b"abc", 2, 1, 0)])]

    assert asyncio.run(run()) == ["ok"]
    (body,) = seen
    for key, value in expected.items():
        assert body[key] == value
    if "reasoning_effort" not in extra:
        assert "reasoning" not in body
    if "verbosity" not in extra:
        assert "text" not in body


def test_openai_reply_options_come_from_config(tmp_path, monkeypatch):
    monkeypatch.delenv("FREEFALL_OPENAI_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("FREEFALL_OPENAI_VERBOSITY", raising=False)
    path = tmp_path / "freefall.toml"
    path.write_text('openai_reasoning_effort = "HIGH"\nopenai_verbosity = "low"\n', encoding="utf-8")
    cfg = load_config(path)
    assert cfg.openai_reasoning_effort == "high" and cfg.openai_verbosity == "low"
    provider = openai_responses.create("gpt-4.1-mini", cfg)
    assert provider.reasoning_effort == "high" and provider.verbosity == "low"


@pytest.mark.parametrize("body", ['openai_reasoning_effort = "max"\n', 'openai_verbosity = "brief"\n'])
def test_invalid_openai_reply_options_are_refused(tmp_path, body):
    path = tmp_path / "freefall.toml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError, match="openai_"):
        load_config(path)


def test_a_working_folder_config_cannot_set_openai_reply_options(tmp_path, monkeypatch, capsys):
    import freefall.config as config

    monkeypatch.delenv("FREEFALL_OPENAI_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("FREEFALL_OPENAI_VERBOSITY", raising=False)
    user = tmp_path / "user.toml"
    user.write_text("max_turns = 2\n", encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_PATHS", [user, config.CWD_CONFIG])
    monkeypatch.chdir(tmp_path)
    (tmp_path / "freefall.toml").write_text(
        'max_turns = 3\nopenai_reasoning_effort = "high"\nopenai_verbosity = "high"\n', encoding="utf-8")
    cfg = config.load_config()
    assert cfg.max_turns == 3
    assert cfg.openai_reasoning_effort == "" and cfg.openai_verbosity == ""
    err = capsys.readouterr().err
    assert "ignoring openai_reasoning_effort, openai_verbosity" in err
    # An explicit --config path keeps full trust.
    trusted = config.load_config(tmp_path / "freefall.toml")
    assert trusted.openai_reasoning_effort == "high" and trusted.openai_verbosity == "high"
    assert Config().openai_reasoning_effort == "" and Config().openai_verbosity == ""
