"""Microsoft Edge online TTS provider powered by edge-tts."""

from __future__ import annotations

import asyncio
from pathlib import Path

import edge_tts

from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, VoiceInfo


class EdgeTTSProvider:
    """Zero-cost, no-API-key TTS provider backed by Microsoft Edge online voices."""

    name: str = "edge"

    def __init__(self, *, max_retries: int = 2, retry_delay: float = 0.6) -> None:
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._voices_cache: list[VoiceInfo] | None = None

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        text = request.text.strip()
        if not text:
            raise ValueError("text must not be empty")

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

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                bytes_written = await self._stream_to_files(
                    text=text,
                    voice=request.voice,
                    rate=request.rate,
                    pitch=request.pitch,
                    volume=request.volume,
                    output_path=output_path,
                    subtitle_path=subtitle_path,
                )
                return SynthesisResult(
                    audio_path=output_path,
                    provider=self.name,
                    voice=request.voice,
                    bytes_written=bytes_written,
                    subtitle_path=subtitle_path,
                )
            except Exception as exc:  # pragma: no cover - network retry path
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay * (attempt + 1))

        assert last_exc is not None
        raise last_exc

    async def _stream_to_files(
        self,
        *,
        text: str,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
        output_path: Path,
        subtitle_path: Path | None,
    ) -> int:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate,
            pitch=pitch,
            volume=volume,
        )
        submaker = edge_tts.SubMaker() if subtitle_path is not None else None

        bytes_written = 0
        with output_path.open("wb") as audio_file:
            async for chunk in communicate.stream():
                chunk_type = chunk.get("type")
                if chunk_type == "audio":
                    data = chunk["data"]
                    audio_file.write(data)
                    bytes_written += len(data)
                elif submaker is not None and chunk_type in ("WordBoundary", "SentenceBoundary"):
                    submaker.feed(chunk)

        if bytes_written == 0:
            output_path.unlink(missing_ok=True)
            raise RuntimeError("No audio data was returned by edge-tts.")

        if subtitle_path is not None and submaker is not None:
            subtitle_path.write_text(submaker.get_srt(), encoding="utf-8")

        return bytes_written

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
