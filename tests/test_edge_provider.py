"""Unit tests for EdgeTTSProvider (mocked edge_tts, no network required)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tts_mcp.providers.base import SynthesisRequest
from tts_mcp.providers.edge import EdgeTTSProvider


class _FakeCommunicate:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def stream(self):
        yield {"type": "audio", "data": b"ID3-fake-mp3-bytes"}
        yield {
            "type": "SentenceBoundary",
            "offset": 1000000,
            "duration": 5000000,
            "text": "你好世界",
        }


class _FakeSubMaker:
    def __init__(self) -> None:
        self.chunks: list[dict[str, Any]] = []

    def feed(self, chunk: dict[str, Any]) -> None:
        self.chunks.append(chunk)

    def get_srt(self) -> str:
        return "1\n00:00:00,100 --> 00:00:00,600\n你好世界\n"


@pytest.mark.asyncio
async def test_edge_synthesize_audio_and_srt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("tts_mcp.providers.edge.edge_tts.Communicate", _FakeCommunicate)
    monkeypatch.setattr("tts_mcp.providers.edge.edge_tts.SubMaker", _FakeSubMaker)

    provider = EdgeTTSProvider(max_retries=0)
    out_mp3 = tmp_path / "nested" / "hello.mp3"

    result = await provider.synthesize(
        SynthesisRequest(
            text="你好世界",
            output_path=out_mp3,
            voice="zh-CN-XiaoxiaoNeural",
            generate_subtitles=True,
        )
    )

    assert result.audio_path == out_mp3.resolve()
    assert result.audio_path.read_bytes() == b"ID3-fake-mp3-bytes"
    assert result.bytes_written == len(b"ID3-fake-mp3-bytes")
    assert result.provider == "edge"
    assert result.voice == "zh-CN-XiaoxiaoNeural"
    assert result.subtitle_path == out_mp3.with_suffix(".srt").resolve()
    assert "你好世界" in result.subtitle_path.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_edge_synthesize_rejects_empty_text(tmp_path: Path) -> None:
    provider = EdgeTTSProvider(max_retries=0)
    with pytest.raises(ValueError, match="empty"):
        await provider.synthesize(
            SynthesisRequest(
                text="   ",
                output_path=tmp_path / "empty.mp3",
                voice="zh-CN-XiaoxiaoNeural",
            )
        )


@pytest.mark.asyncio
async def test_edge_list_voices_filtering_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def _fake_list_voices():
        nonlocal calls
        calls += 1
        return [
            {
                "ShortName": "zh-CN-XiaoxiaoNeural",
                "Locale": "zh-CN",
                "Gender": "Female",
                "FriendlyName": "Microsoft Xiaoxiao Online (Natural) - Chinese (Mainland)",
            },
            {
                "ShortName": "zh-CN-YunxiNeural",
                "Locale": "zh-CN",
                "Gender": "Male",
                "FriendlyName": "Microsoft Yunxi Online (Natural) - Chinese (Mainland)",
            },
            {
                "ShortName": "en-US-AriaNeural",
                "Locale": "en-US",
                "Gender": "Female",
                "FriendlyName": "Microsoft Aria Online (Natural) - English (United States)",
            },
        ]

    monkeypatch.setattr("tts_mcp.providers.edge.edge_tts.list_voices", _fake_list_voices)

    provider = EdgeTTSProvider()
    zh_female = await provider.list_voices(locale="zh-CN", gender="female")
    assert [v.short_name for v in zh_female] == ["zh-CN-XiaoxiaoNeural"]

    by_query = await provider.list_voices(query="yunxi")
    assert [v.short_name for v in by_query] == ["zh-CN-YunxiNeural"]

    assert calls == 1


@pytest.mark.asyncio
async def test_edge_synthesize_rejects_invalid_prosody(tmp_path: Path) -> None:
    provider = EdgeTTSProvider(max_retries=0)
    with pytest.raises(ValueError, match="Invalid rate"):
        await provider.synthesize(
            SynthesisRequest(
                text="测试语速校验",
                output_path=tmp_path / "bad.mp3",
                voice="zh-CN-XiaoxiaoNeural",
                rate="20%",
            )
        )


@pytest.mark.asyncio
async def test_edge_synthesize_multi_chunk_shifts_srt_offsets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fed_events: list[dict[str, Any]] = []

    class _ChunkCommunicate:
        def __init__(self, text: str, **kwargs: Any) -> None:
            self.text = text

        async def stream(self):
            yield {"type": "audio", "data": self.text.encode("utf-8")}
            yield {
                "type": "SentenceBoundary",
                "offset": 1_000_000,
                "duration": 4_000_000,
                "text": self.text,
            }

    class _CaptureSubMaker:
        def feed(self, chunk: dict[str, Any]) -> None:
            fed_events.append(chunk)

        def get_srt(self) -> str:
            return "\n".join(f"{e['offset']}:{e['text']}" for e in fed_events)

    monkeypatch.setattr("tts_mcp.providers.edge.edge_tts.Communicate", _ChunkCommunicate)
    monkeypatch.setattr("tts_mcp.providers.edge.edge_tts.SubMaker", _CaptureSubMaker)

    provider = EdgeTTSProvider(max_retries=0, max_chunk_chars=6)
    out_mp3 = tmp_path / "long.mp3"

    result = await provider.synthesize(
        SynthesisRequest(
            text="第一段话。第二段话。",
            output_path=out_mp3,
            voice="zh-CN-XiaoxiaoNeural",
            generate_subtitles=True,
        )
    )

    assert result.chunks_count == 2
    assert out_mp3.read_bytes() == "第一段话。第二段话。".encode("utf-8")
    assert len(fed_events) == 2
    # Chunk 1 ends at 1_000_000 + 4_000_000 = 5_000_000, so chunk 2 starts at 1_000_000 + 5_000_000
    assert fed_events[0]["offset"] == 1_000_000
    assert fed_events[1]["offset"] == 6_000_000

