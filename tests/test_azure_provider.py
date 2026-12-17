"""Unit tests for AzureTTSProvider (mocked aiohttp, no network required)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tts_mcp.providers import _PROVIDERS, get_provider
from tts_mcp.providers.azure import AzureTTSProvider, build_ssml
from tts_mcp.providers.base import SynthesisRequest


class _FakeResponse:
    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"azure-mp3",
        json_data: Any = None,
        text_data: str = "",
    ) -> None:
        self.status = status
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
    def __init__(self, *, post_resp: _FakeResponse | None = None, get_resp: _FakeResponse | None = None) -> None:
        self._post_resp = post_resp or _FakeResponse()
        self._get_resp = get_resp or _FakeResponse(json_data=[])
        self.post_calls: list[dict[str, Any]] = []
        self.get_calls: list[dict[str, Any]] = []

    async def __aenter__(self) -> _FakeSession:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    def post(self, url: str, *, data: bytes, headers: dict[str, str]) -> _FakeResponse:
        self.post_calls.append({"url": url, "data": data, "headers": headers})
        return self._post_resp

    def get(self, url: str, *, headers: dict[str, str]) -> _FakeResponse:
        self.get_calls.append({"url": url, "headers": headers})
        return self._get_resp


def test_build_ssml_escapes_xml_characters() -> None:
    ssml = build_ssml(
        text="A & B < C > D",
        voice="zh-CN-XiaoxiaoNeural",
        rate="+10%",
        pitch="+0Hz",
        volume="+0%",
    )
    assert 'xml:lang="zh-CN"' in ssml
    assert "A &amp; B &lt; C &gt; D" in ssml
    assert 'rate="+10%"' in ssml


@pytest.mark.asyncio
async def test_azure_synthesize_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_session = _FakeSession(post_resp=_FakeResponse(status=200, body=b"azure-audio-bytes"))
    monkeypatch.setattr("tts_mcp.providers.azure.aiohttp.ClientSession", lambda **kw: fake_session)

    provider = AzureTTSProvider(api_key="test-key", region="eastasia", max_retries=0)
    out_mp3 = tmp_path / "azure_out.mp3"

    result = await provider.synthesize(
        SynthesisRequest(
            text="你好 Azure",
            output_path=out_mp3,
            voice="zh-CN-XiaoxiaoNeural",
        )
    )

    assert result.provider == "azure"
    assert result.audio_path == out_mp3.resolve()
    assert result.bytes_written == len(b"azure-audio-bytes")
    assert out_mp3.read_bytes() == b"azure-audio-bytes"
    assert fake_session.post_calls[0]["url"] == (
        "https://eastasia.tts.speech.microsoft.com/cognitiveservices/v1"
    )
    assert fake_session.post_calls[0]["headers"]["Ocp-Apim-Subscription-Key"] == "test-key"


@pytest.mark.asyncio
async def test_azure_rejects_missing_credentials_and_subtitles(tmp_path: Path) -> None:
    provider_no_key = AzureTTSProvider(api_key="", region="eastasia")
    with pytest.raises(ValueError, match="AZURE_SPEECH_KEY"):
        await provider_no_key.synthesize(
            SynthesisRequest(text="hi", output_path=tmp_path / "a.mp3", voice="zh-CN-XiaoxiaoNeural")
        )

    provider = AzureTTSProvider(api_key="k", region="eastasia")
    with pytest.raises(ValueError, match="does not support .srt"):
        await provider.synthesize(
            SynthesisRequest(
                text="hi",
                output_path=tmp_path / "a.mp3",
                voice="zh-CN-XiaoxiaoNeural",
                generate_subtitles=True,
            )
        )


@pytest.mark.asyncio
async def test_azure_list_voices_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_session = _FakeSession(
        get_resp=_FakeResponse(
            status=200,
            json_data=[
                {
                    "ShortName": "zh-CN-XiaoxiaoNeural",
                    "Locale": "zh-CN",
                    "Gender": "Female",
                    "DisplayName": "Xiaoxiao",
                },
                {
                    "ShortName": "en-US-AvaNeural",
                    "Locale": "en-US",
                    "Gender": "Female",
                    "DisplayName": "Ava",
                },
            ],
        )
    )
    monkeypatch.setattr("tts_mcp.providers.azure.aiohttp.ClientSession", lambda **kw: fake_session)

    provider = AzureTTSProvider(api_key="k", region="eastasia")
    zh = await provider.list_voices(locale="zh-CN")
    assert [v.short_name for v in zh] == ["zh-CN-XiaoxiaoNeural"]
    assert zh[0].provider == "azure"

    all_voices = await provider.list_voices()
    assert len(all_voices) == 2
    assert len(fake_session.get_calls) == 1


def test_auto_provider_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    _PROVIDERS.clear()
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    monkeypatch.delenv("AZURE_SPEECH_REGION", raising=False)
    monkeypatch.delenv("AZURE_SPEECH_ENDPOINT", raising=False)
    assert get_provider("auto").name == "edge"

    _PROVIDERS.clear()
    monkeypatch.setenv("AZURE_SPEECH_KEY", "secret")
    monkeypatch.setenv("AZURE_SPEECH_REGION", "eastasia")
    assert get_provider("auto").name == "azure"
    _PROVIDERS.clear()
