"""Azure AI Speech TTS provider via lightweight REST API (aiohttp)."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import aiohttp

from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, VoiceInfo
from tts_mcp.text_utils import (
    DEFAULT_MAX_CHUNK_CHARS,
    split_text_into_chunks,
    validate_prosody,
)

DEFAULT_AZURE_OUTPUT_FORMAT = "audio-24khz-96kbitrate-mono-mp3"


def _locale_from_voice(voice: str) -> str:
    parts = voice.split("-")
    if len(parts) >= 2:
        return f"{parts[0]}-{parts[1]}"
    return "zh-CN"


def build_ssml(*, text: str, voice: str, rate: str, pitch: str, volume: str) -> str:
    """Build W3C SSML payload for Azure Speech TTS REST API."""
    lang = _locale_from_voice(voice)
    escaped_text = xml_escape(text)
    escaped_voice = xml_escape(voice)
    return (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{lang}">'
        f'<voice name="{escaped_voice}">'
        f'<prosody rate="{rate}" pitch="{pitch}" volume="{volume}">'
        f"{escaped_text}"
        f"</prosody></voice></speak>"
    )


class AzureTTSProvider:
    """Azure AI Speech TTS provider backed by the official REST API (zero extra dependencies)."""

    name: str = "azure"
    default_voice: str = "zh-CN-XiaoxiaoNeural"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        region: str | None = None,
        endpoint: str | None = None,
        output_format: str | None = None,
        max_retries: int = 2,
        retry_delay: float = 0.8,
        max_chunk_chars: int = DEFAULT_MAX_CHUNK_CHARS,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._api_key = (api_key or os.getenv("AZURE_SPEECH_KEY", "")).strip()
        self._region = (region or os.getenv("AZURE_SPEECH_REGION", "")).strip()
        self._endpoint = (endpoint or os.getenv("AZURE_SPEECH_ENDPOINT", "")).strip().rstrip("/")
        self._output_format = (
            output_format
            or os.getenv("AZURE_OUTPUT_FORMAT", DEFAULT_AZURE_OUTPUT_FORMAT)
        ).strip() or DEFAULT_AZURE_OUTPUT_FORMAT
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._max_chunk_chars = max_chunk_chars
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        self._voices_cache: list[VoiceInfo] | None = None

    def _require_credentials(self) -> None:
        if not self._api_key:
            raise ValueError(
                "AZURE_SPEECH_KEY is required when using the 'azure' TTS provider."
            )
        if not self._region and not self._endpoint:
            raise ValueError(
                "AZURE_SPEECH_REGION (or AZURE_SPEECH_ENDPOINT) is required when using the 'azure' TTS provider."
            )

    @property
    def synthesis_url(self) -> str:
        if self._endpoint:
            if self._endpoint.endswith("/cognitiveservices/v1"):
                return self._endpoint
            return f"{self._endpoint}/tts/cognitiveservices/v1"
        return f"https://{self._region}.tts.speech.microsoft.com/cognitiveservices/v1"

    @property
    def voices_url(self) -> str:
        if self._endpoint:
            if self._endpoint.endswith("/cognitiveservices/voices/list"):
                return self._endpoint
            return f"{self._endpoint}/tts/cognitiveservices/voices/list"
        return f"https://{self._region}.tts.speech.microsoft.com/cognitiveservices/voices/list"

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        self._require_credentials()

        text = request.text.strip()
        if not text:
            raise ValueError("text must not be empty")

        if request.generate_subtitles:
            raise ValueError(
                "Azure REST TTS provider does not support .srt subtitle generation. "
                "Use provider='edge' for subtitles or set generate_subtitles=False."
            )

        validate_prosody(rate=request.rate, pitch=request.pitch, volume=request.volume)
        chunks = split_text_into_chunks(text, max_chars=self._max_chunk_chars)

        output_path = Path(request.output_path).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        total_bytes = 0
        try:
            async with aiohttp.ClientSession(timeout=self._timeout) as session:
                with output_path.open("wb") as audio_file:
                    for chunk_text in chunks:
                        audio_bytes = await self._synthesize_chunk_with_retry(
                            session=session,
                            text=chunk_text,
                            voice=request.voice,
                            rate=request.rate,
                            pitch=request.pitch,
                            volume=request.volume,
                        )
                        audio_file.write(audio_bytes)
                        total_bytes += len(audio_bytes)
        except Exception:
            output_path.unlink(missing_ok=True)
            raise

        return SynthesisResult(
            audio_path=output_path,
            provider=self.name,
            voice=request.voice,
            bytes_written=total_bytes,
            subtitle_path=None,
            chunks_count=len(chunks),
        )

    async def _synthesize_chunk_with_retry(
        self,
        *,
        session: aiohttp.ClientSession,
        text: str,
        voice: str,
        rate: str,
        pitch: str,
        volume: str,
    ) -> bytes:
        ssml = build_ssml(text=text, voice=voice, rate=rate, pitch=pitch, volume=volume)
        headers = {
            "Ocp-Apim-Subscription-Key": self._api_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": self._output_format,
            "User-Agent": "tts-mcp",
        }

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with session.post(
                    self.synthesis_url,
                    data=ssml.encode("utf-8"),
                    headers=headers,
                ) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        if not data:
                            raise RuntimeError("No audio data was returned by Azure Speech TTS.")
                        return data

                    body = await resp.text()
                    retryable = resp.status == 429 or resp.status >= 500
                    err = RuntimeError(
                        f"Azure Speech TTS failed with HTTP {resp.status}: {body.strip()}"
                    )
                    if not retryable:
                        raise err
                    last_exc = err
            except aiohttp.ClientError as exc:
                last_exc = exc

            if attempt < self._max_retries:
                await asyncio.sleep(self._retry_delay * (attempt + 1))

        assert last_exc is not None
        raise last_exc

    async def list_voices(
        self,
        *,
        locale: str | None = None,
        gender: str | None = None,
        query: str | None = None,
    ) -> list[VoiceInfo]:
        self._require_credentials()

        if self._voices_cache is None:
            headers = {
                "Ocp-Apim-Subscription-Key": self._api_key,
                "User-Agent": "tts-mcp",
            }
            async with aiohttp.ClientSession(timeout=self._timeout) as session:
                async with session.get(self.voices_url, headers=headers) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        raise RuntimeError(
                            f"Azure voices list failed with HTTP {resp.status}: {body.strip()}"
                        )
                    raw_voices = await resp.json()

            self._voices_cache = [
                VoiceInfo(
                    short_name=v.get("ShortName", ""),
                    locale=v.get("Locale", ""),
                    gender=v.get("Gender", ""),
                    friendly_name=v.get("DisplayName", v.get("LocalName", v.get("Name", ""))),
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
