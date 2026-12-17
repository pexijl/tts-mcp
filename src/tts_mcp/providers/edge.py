"""Microsoft Edge online TTS provider powered by edge-tts."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import edge_tts

from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, VoiceInfo
from tts_mcp.text_utils import (
    DEFAULT_MAX_CHUNK_CHARS,
    split_text_into_chunks,
    validate_prosody,
)


class EdgeTTSProvider:
    """Zero-cost, no-API-key TTS provider backed by Microsoft Edge online voices."""

    name: str = "edge"
    default_voice: str = "zh-CN-XiaoxiaoNeural"

    def __init__(
        self,
        *,
        max_retries: int = 2,
        retry_delay: float = 0.6,
        max_chunk_chars: int = DEFAULT_MAX_CHUNK_CHARS,
    ) -> None:
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._max_chunk_chars = max_chunk_chars
        self._voices_cache: list[VoiceInfo] | None = None

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        text = request.text.strip()
        if not text:
            raise ValueError("text must not be empty")

        validate_prosody(rate=request.rate, pitch=request.pitch, volume=request.volume)

        chunks = split_text_into_chunks(text, max_chars=self._max_chunk_chars)

        output_path = Path(request.output_path).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        subtitle_path: Path | None = None
        if request.generate_subtitles:
            subtitle_path = (
                Path(request.subtitle_path).expanduser().resolve()
                if request.subtitle_path
                else output_path.with_suffix(".srt")
            )
            subtitle_path.parent.mkdir(parents=True, exist_ok=True)

        submaker = edge_tts.SubMaker() if subtitle_path is not None else None
        cumulative_offset_ticks = 0
        total_bytes = 0

        try:
            with output_path.open("wb") as audio_file:
                for chunk_text in chunks:
                    audio_bytes, boundary_events = await self._synthesize_chunk_with_retry(
                        text=chunk_text,
                        voice=request.voice,
                        rate=request.rate,
                        pitch=request.pitch,
                        volume=request.volume,
                        collect_subtitles=submaker is not None,
                    )
                    audio_file.write(audio_bytes)
                    total_bytes += len(audio_bytes)

                    if submaker is not None and boundary_events:
                        chunk_max_end = 0
                        for event in boundary_events:
                            offset = int(event.get("offset", 0))
                            duration = int(event.get("duration", 0))
                            chunk_max_end = max(chunk_max_end, offset + duration)
                            shifted = dict(event)
                            shifted["offset"] = offset + cumulative_offset_ticks
                            submaker.feed(shifted)
                        cumulative_offset_ticks += chunk_max_end
        except Exception:
            output_path.unlink(missing_ok=True)
            raise

        if subtitle_path is not None and submaker is not None:
            subtitle_path.write_text(submaker.get_srt(), encoding="utf-8")

        return SynthesisResult(
            audio_path=output_path,
            provider=self.name,
            voice=request.voice,
            bytes_written=total_bytes,
            subtitle_path=subtitle_path,
            chunks_count=len(chunks),
        )

    async def _synthesize_chunk_with_retry(
        self,
        *,
        text: str,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
        collect_subtitles: bool,
    ) -> tuple[bytes, list[dict[str, Any]]]:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await self._stream_chunk(
                    text=text,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                    volume=volume,
                    collect_subtitles=collect_subtitles,
                )
            except Exception as exc:  # pragma: no cover - network retry path
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay * (attempt + 1))

        assert last_exc is not None
        raise last_exc

    async def _stream_chunk(
        self,
        *,
        text: str,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
        collect_subtitles: bool,
    ) -> tuple[bytes, list[dict[str, Any]]]:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            volume=volume,
        )
        audio_parts: list[bytes] = []
        boundary_events: list[dict[str, Any]] = []

        async for chunk in communicate.stream():
            chunk_type = chunk.get("type")
            if chunk_type == "audio":
                audio_parts.append(chunk["data"])
            elif collect_subtitles and chunk_type in ("WordBoundary", "SentenceBoundary"):
                boundary_events.append(chunk)

        audio_bytes = b"".join(audio_parts)
        if not audio_bytes:
            raise RuntimeError("No audio data was returned by edge-tts.")

        return audio_bytes, boundary_events

    async def list_voices(
        self,
        *,
        locale: str | None = None,
        gender: str | None = None,
        query: str | None = None,
    ) -> list[VoiceInfo]:
        if self._voices_cache is None:
            raw_voices = await edge_tts.list_voices()
            self._voices_cache = [
                VoiceInfo(
                    short_name=v.get("ShortName", ""),
                    locale=v.get("Locale", ""),
                    gender=v.get("Gender", ""),
                    friendly_name=v.get("FriendlyName", v.get("Name", "")),
                    provider=self.name,
                )
                for v in raw_voices
            ]

        voices = self._voices_cache
        if locale:
            locale_lower = locale.strip().lower()
            voices = [v for v in voices if v.locale.lower().startswith(locale_lower)]
        if gender:
            gender_lower = gender.strip().lower()
            voices = [v for v in voices if v.gender.lower() == gender_lower]
        if query:
            query_lower = query.strip().lower()
            voices = [
                v
                for v in voices
                if query_lower in v.short_name.lower() or query_lower in v.friendly_name.lower()
            ]
        return voices
