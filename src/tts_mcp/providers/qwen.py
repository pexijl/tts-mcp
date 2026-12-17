"""Alibaba Cloud DashScope Qwen-Audio-3.1-TTS provider via REST API (aiohttp)."""

from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
from typing import Any

import aiohttp

from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, VoiceInfo
from tts_mcp.text_utils import split_text_into_chunks, validate_prosody

DEFAULT_QWEN_MODEL = "qwen-audio-3.1-tts-flash"
DEFAULT_QWEN_VOICE = "longanqian_v3.1"
DEFAULT_QWEN_BASE_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer"
)
DEFAULT_QWEN_MAX_CHUNK_CHARS = 1000

_PRESET_VOICES: tuple[VoiceInfo, ...] = (
    VoiceInfo(
        short_name="longanqian_v3.1",
        locale="zh-CN",
        gender="Female",
        friendly_name="龙安浅 v3.1 (Qwen-Audio-3.1 默认女声)",
        provider="qwen",
    ),
    VoiceInfo(
        short_name="longanlingxin_v3.1",
        locale="zh-CN",
        gender="Female",
        friendly_name="龙安灵心 v3.1 (温柔治愈女声，支持指令控制)",
        provider="qwen",
    ),
    VoiceInfo(
        short_name="longanhuan_v3.1",
        locale="zh-CN",
        gender="Female",
        friendly_name="龙安欢 v3.1 (活泼开朗女声)",
        provider="qwen",
    ),
    VoiceInfo(
        short_name="xunanchuan_v3.1",
        locale="zh-CN",
        gender="Male",
        friendly_name="许南川 v3.1 (磁性故事感男声，支持指令控制)",
        provider="qwen",
    ),
)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def prosody_to_qwen_params(*, rate: str, pitch: str, volume: str) -> dict[str, float | int]:
    """Convert unified prosody strings (+10%, +5Hz, +10%) to Qwen numeric parameters."""
    validate_prosody(rate=rate, pitch=pitch, volume=volume)

    rate_pct = int(rate[:-1])
    pitch_hz = int(pitch[:-2])
    volume_pct = int(volume[:-1])

    qwen_rate = round(_clamp(1.0 + rate_pct / 100.0, 0.5, 2.0), 2)
    qwen_pitch = round(_clamp(1.0 + pitch_hz / 100.0, 0.5, 2.0), 2)
    qwen_volume = int(round(_clamp(50.0 * (1.0 + volume_pct / 100.0), 0.0, 100.0)))

    return {
        "rate": qwen_rate,
        "pitch": qwen_pitch,
        "volume": qwen_volume,
    }


class QwenTTSProvider:
    """DashScope Qwen-Audio-3.1-TTS provider (qwen-audio-3.1-tts-flash / next)."""

    name: str = "qwen"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        default_voice: str | None = None,
        max_retries: int = 2,
        retry_delay: float = 0.8,
        max_chunk_chars: int = DEFAULT_QWEN_MAX_CHUNK_CHARS,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._api_key = (api_key or os.getenv("DASHSCOPE_API_KEY", "")).strip()
        self._model = (
            model or os.getenv("QWEN_TTS_MODEL", DEFAULT_QWEN_MODEL)
        ).strip() or DEFAULT_QWEN_MODEL
        self._base_url = (
            base_url or os.getenv("QWEN_TTS_BASE_URL", DEFAULT_QWEN_BASE_URL)
        ).strip() or DEFAULT_QWEN_BASE_URL
        self.default_voice = (
            default_voice or os.getenv("QWEN_TTS_DEFAULT_VOICE", DEFAULT_QWEN_VOICE)
        ).strip() or DEFAULT_QWEN_VOICE
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._max_chunk_chars = max_chunk_chars
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    def _require_credentials(self) -> None:
        if not self._api_key:
            raise ValueError(
                "DASHSCOPE_API_KEY is required when using the 'qwen' TTS provider."
            )

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        self._require_credentials()

        text = request.text.strip()
        if not text:
            raise ValueError("text must not be empty")

        if request.generate_subtitles:
            raise ValueError(
                "Qwen REST TTS provider does not support .srt subtitle generation. "
                "Use provider='edge' for subtitles or set generate_subtitles=False."
            )

        qwen_prosody = prosody_to_qwen_params(
            rate=request.rate,
            pitch=request.pitch,
            volume=request.volume,
        )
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
                            prosody=qwen_prosody,
                            instruction=request.instruction,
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
        prosody: dict[str, float | int],
        instruction: str | None,
    ) -> bytes:
        parameters: dict[str, Any] = {
            "voice": voice,
            "format": "mp3",
            "sample_rate": 22050,
            "rate": prosody["rate"],
            "pitch": prosody["pitch"],
            "volume": prosody["volume"],
            "language_type": "Auto",
        }
        if instruction and instruction.strip():
            parameters["instruction"] = instruction.strip()

        payload: dict[str, Any] = {
            "model": self._model,
            "input": {"text": text},
            "parameters": parameters,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with session.post(
                    self._base_url,
                    json=payload,
                    headers=headers,
                ) as resp:
                    if resp.status == 200:
                        content_type = resp.headers.get("Content-Type", "").lower()
                        if "application/json" in content_type:
                            data_json = await resp.json()
                            return await self._extract_audio_from_json(session, data_json)
                        raw_bytes = await resp.read()
                        if not raw_bytes:
                            raise RuntimeError("No audio data was returned by Qwen TTS.")
                        return raw_bytes

                    body = await resp.text()
                    retryable = resp.status == 429 or resp.status >= 500
                    err = RuntimeError(
                        f"Qwen TTS failed with HTTP {resp.status}: {body.strip()}"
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

    async def _extract_audio_from_json(
        self,
        session: aiohttp.ClientSession,
        data_json: dict[str, Any],
    ) -> bytes:
        audio_obj = data_json.get("output", {}).get("audio", {})
        if isinstance(audio_obj, dict):
            b64_data = audio_obj.get("data")
            if isinstance(b64_data, str) and b64_data:
                return base64.b64decode(b64_data)

            audio_url = audio_obj.get("url")
            if isinstance(audio_url, str) and audio_url:
                async with session.get(audio_url) as dl_resp:
                    if dl_resp.status != 200:
                        raise RuntimeError(
                            f"Failed to download Qwen TTS audio from URL (HTTP {dl_resp.status})."
                        )
                    downloaded = await dl_resp.read()
                    if not downloaded:
                        raise RuntimeError("Downloaded Qwen TTS audio was empty.")
                    return downloaded

        raise RuntimeError(f"Unexpected Qwen TTS response format: {data_json}")

    async def list_voices(
        self,
        *,
        locale: str | None = None,
        gender: str | None = None,
        query: str | None = None,
    ) -> list[VoiceInfo]:
        voices = list(_PRESET_VOICES)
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
