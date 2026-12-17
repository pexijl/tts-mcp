"""Unit tests for QwenTTSProvider (mocked aiohttp, no network required)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import pytest

from tts_mcp.providers import _PROVIDERS, get_provider
from tts_mcp.providers.base import SynthesisRequest
from tts_mcp.providers.qwen import QwenTTSProvider, prosody_to_qwen_params


class _FakeResponse:
    def __init__(
        self,
        *,
        status: int = 200,
        headers: dict[str, str] | None = None,
        body: bytes = b"qwen-mp3",
        json_data: Any = None,
        text_data: str = "",
    ) -> None:
        self.status = status
        self.headers = headers or {"Content-Type": "audio/mpeg"}
        self._body = body
        self._json_data = json_data
        self._text_data = text_data

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def read(self) -> bytes:
        return self._body

    async def json(self) -> Any:
        return self._json_data

    async def text(self) -> str:
        return self._text_data


class _FakeSession:
    def __init__(self, *, post_resp: _FakeResponse, get_resp: _FakeResponse | None = None) -> None:
        self._post_resp = post_resp
        self._get_resp = get_resp or _FakeResponse(body=b"downloaded-mp3")
        self.post_calls: list[dict[str, Any]] = []
        self.get_calls: list[str] = []

    async def __aenter__(self) -> _FakeSession:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    def post(self, url: str, *, json: dict[str, Any], headers: dict[str, str]) -> _FakeResponse:
        self.post_calls.append({"url": url, "json": json, "headers": headers})
        return self._post_resp

    def get(self, url: str) -> _FakeResponse:
        self.get_calls.append(url)
        return self._get_resp


def test_prosody_to_qwen_params() -> None:
    params = prosody_to_qwen_params(rate="+20%", pitch="-10Hz", volume="+20%")
    assert params == {"rate": 1.2, "pitch": 0.9, "volume": 60}


@pytest.mark.asyncio
async def test_qwen_synthesize_json_url_response(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_session = _FakeSession(
        post_resp=_FakeResponse(
            status=200,
            headers={"Content-Type": "application/json"},
            json_data={"output": {"audio": {"url": "https://oss.example.com/audio.mp3"}}},
        ),
        get_resp=_FakeResponse(status=200, body=b"qwen-url-mp3"),
    )
    monkeypatch.setattr("tts_mcp.providers.qwen.aiohttp.ClientSession", lambda **kw: fake_session)

    provider = QwenTTSProvider(
        api_key="sk-test",
        model="qwen-audio-3.1-tts-flash",
        max_retries=0,
    )
    out_mp3 = tmp_path / "qwen.mp3"

    result = await provider.synthesize(
        SynthesisRequest(
            text="你好，通义千问语音合成。",
            output_path=out_mp3,
            voice="longanqian_v3.1",
            instruction="用温柔治愈的语气朗读",
        )
    )

    assert result.provider == "qwen"
    assert result.bytes_written == len(b"qwen-url-mp3")
    assert out_mp3.read_bytes() == b"qwen-url-mp3"
    assert fake_session.get_calls == ["https://oss.example.com/audio.mp3"]
    sent_payload = fake_session.post_calls[0]["json"]
    assert sent_payload["model"] == "qwen-audio-3.1-tts-flash"
    assert sent_payload["parameters"]["instruction"] == "用温柔治愈的语气朗读"


@pytest.mark.asyncio
async def test_qwen_synthesize_base64_response(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    encoded = base64.b64encode(b"qwen-b64-audio").decode("ascii")
    fake_session = _FakeSession(
        post_resp=_FakeResponse(
            status=200,
            headers={"Content-Type": "application/json"},
            json_data={"output": {"audio": {"data": encoded}}},
        )
    )
    monkeypatch.setattr("tts_mcp.providers.qwen.aiohttp.ClientSession", lambda **kw: fake_session)

    provider = QwenTTSProvider(api_key="sk-test", max_retries=0)
    out_mp3 = tmp_path / "b64.mp3"
    result = await provider.synthesize(
        SynthesisRequest(text="测试 base64", output_path=out_mp3, voice="longanqian_v3.1")
    )
    assert out_mp3.read_bytes() == b"qwen-b64-audio"
    assert result.bytes_written == len(b"qwen-b64-audio")


@pytest.mark.asyncio
async def test_qwen_rejects_missing_key_and_subtitles(tmp_path: Path) -> None:
    no_key = QwenTTSProvider(api_key="")
    with pytest.raises(ValueError, match="DASHSCOPE_API_KEY"):
        await no_key.synthesize(
            SynthesisRequest(text="hi", output_path=tmp_path / "a.mp3", voice="longanqian_v3.1")
        )

    provider = QwenTTSProvider(api_key="sk-test")
    with pytest.raises(ValueError, match="does not support .srt"):
        await provider.synthesize(
            SynthesisRequest(
                text="hi",
                output_path=tmp_path / "a.mp3",
                voice="longanqian_v3.1",
                generate_subtitles=True,
            )
        )


@pytest.mark.asyncio
async def test_qwen_list_voices_filtering() -> None:
    provider = QwenTTSProvider(api_key="sk-test")
    male = await provider.list_voices(gender="male")
    assert [v.short_name for v in male] == ["xunanchuan_v3.1"]


def test_auto_selects_qwen_when_dashscope_key_present(monkeypatch: pytest.MonkeyPatch) -> None:
    _PROVIDERS.clear()
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    monkeypatch.delenv("AZURE_SPEECH_REGION", raising=False)
    monkeypatch.delenv("AZURE_SPEECH_ENDPOINT", raising=False)
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-qwen")

    provider = get_provider("auto")
    assert provider.name == "qwen"
    assert provider.default_voice == "longanqian_v3.1"
    _PROVIDERS.clear()
