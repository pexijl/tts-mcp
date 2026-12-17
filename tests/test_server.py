"""Unit tests for FastMCP tools in tts_mcp.server."""

from __future__ import annotations

from pathlib import Path

import pytest

from tts_mcp import server
from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, VoiceInfo


class _DummyProvider:
    name = "edge"
    default_voice = "zh-CN-XiaoxiaoNeural"

    def __init__(self) -> None:
        self.last_request: SynthesisRequest | None = None

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        self.last_request = request
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"mp3data")
        sub_path = None
        if request.generate_subtitles:
            sub_path = request.subtitle_path or request.output_path.with_suffix(".srt")
            sub_path.write_text("1\n00:00:00,000 --> 00:00:01,000\nhi\n", encoding="utf-8")
        return SynthesisResult(
            audio_path=request.output_path,
            provider=self.name,
            voice=request.voice,
            bytes_written=7,
            subtitle_path=sub_path,
        )

    async def list_voices(
        self,
        *,
        locale: str | None = None,
        gender: str | None = None,
        query: str | None = None,
    ) -> list[VoiceInfo]:
        return [
            VoiceInfo(
                short_name="zh-CN-XiaoxiaoNeural",
                locale="zh-CN",
                gender="Female",
                friendly_name="Xiaoxiao",
                provider=self.name,
            ),
            VoiceInfo(
                short_name="zh-CN-YunxiNeural",
                locale="zh-CN",
                gender="Male",
                friendly_name="Yunxi",
                provider=self.name,
            ),
        ]


@pytest.mark.asyncio
async def test_text_to_speech_uses_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    dummy = _DummyProvider()
    monkeypatch.setenv("TTS_OUTPUT_DIR", str(tmp_path))
    monkeypatch.delenv("TTS_DEFAULT_VOICE", raising=False)
    monkeypatch.setattr(server, "get_provider", lambda name="edge": dummy)

    result = await server.text_to_speech(text="你好，测试一下", generate_subtitles=True)

    assert dummy.last_request is not None
    assert dummy.last_request.voice == "zh-CN-XiaoxiaoNeural"
    assert Path(result["audio_path"]).parent == tmp_path.resolve()
    assert result["subtitle_path"] is not None
    assert Path(result["subtitle_path"]).exists()
    assert result["bytes_written"] == 7


@pytest.mark.asyncio
async def test_list_voices_respects_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    dummy = _DummyProvider()
    monkeypatch.setattr(server, "get_provider", lambda name="edge": dummy)

    result = await server.list_voices(locale="zh-CN", limit=1)
    assert result["provider"] == "edge"
    assert result["total"] == 2
    assert result["returned"] == 1
    assert len(result["voices"]) == 1


@pytest.mark.asyncio
async def test_text_to_speech_from_markdown_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dummy = _DummyProvider()
    monkeypatch.setenv("TTS_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setattr(server, "get_provider", lambda name="edge": dummy)

    article = tmp_path / "article.md"
    article.write_text("# 标题\n\n这是**正文**内容。", encoding="utf-8")

    result = await server.text_to_speech(input_file=str(article))

    assert dummy.last_request is not None
    assert dummy.last_request.text == "标题\n\n这是正文内容。"
    assert Path(result["audio_path"]).name.startswith("article_")


@pytest.mark.asyncio
async def test_text_to_speech_requires_exactly_one_input() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        await server.text_to_speech()

    with pytest.raises(ValueError, match="exactly one"):
        await server.text_to_speech(text="hi", input_file="a.txt")


@pytest.mark.asyncio
async def test_text_to_speech_missing_input_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="input_file not found"):
        await server.text_to_speech(input_file=str(tmp_path / "nope.md"))


@pytest.mark.asyncio
async def test_relative_output_path_resolves_inside_output_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dummy = _DummyProvider()
    out_dir = tmp_path / "tts_out"
    monkeypatch.setenv("TTS_OUTPUT_DIR", str(out_dir))
    monkeypatch.setattr(server, "get_provider", lambda name="edge": dummy)

    result = await server.text_to_speech(
        text="你好",
        output_path="./greeting.mp3",
    )
    assert Path(result["audio_path"]) == (out_dir / "greeting.mp3").resolve()

    with pytest.raises(ValueError, match="escapes TTS_OUTPUT_DIR"):
        await server.text_to_speech(text="你好", output_path="../escape.mp3")


@pytest.mark.asyncio
async def test_generate_subtitles_env_default_and_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dummy = _DummyProvider()
    monkeypatch.setenv("TTS_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.delenv("TTS_GENERATE_SUBTITLES", raising=False)
    monkeypatch.setattr(server, "get_provider", lambda name="edge": dummy)

    # Default is True for edge
    await server.text_to_speech(text="你好")
    assert dummy.last_request is not None
    assert dummy.last_request.generate_subtitles is True

    # Explicit False overrides default
    await server.text_to_speech(text="你好", generate_subtitles=False)
    assert dummy.last_request.generate_subtitles is False

    # Env var false disables by default; explicit True overrides it
    monkeypatch.setenv("TTS_GENERATE_SUBTITLES", "false")
    await server.text_to_speech(text="你好")
    assert dummy.last_request.generate_subtitles is False

    await server.text_to_speech(text="你好", generate_subtitles=True)
    assert dummy.last_request.generate_subtitles is True

    # Non-edge provider does not auto-enable subtitles when omitted
    dummy.name = "azure"
    monkeypatch.delenv("TTS_GENERATE_SUBTITLES", raising=False)
    await server.text_to_speech(text="你好", provider="azure")
    assert dummy.last_request.generate_subtitles is False



