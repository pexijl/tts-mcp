"""Provider protocol and shared data models for TTS backends."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class VoiceInfo:
    short_name: str
    locale: str
    gender: str
    friendly_name: str
    provider: str

    def to_dict(self) -> dict[str, str]:
        return {
            "short_name": self.short_name,
            "locale": self.locale,
            "gender": self.gender,
            "friendly_name": self.friendly_name,
            "provider": self.provider,
        }


@dataclass(frozen=True, slots=True)
class SynthesisRequest:
    text: str
    output_path: Path
    voice: str
    rate: str = "+0%"
    pitch: str = "+0Hz"
    volume: str = "+0%"
    generate_subtitles: bool = False
    subtitle_path: Path | None = None
    instruction: str | None = None


@dataclass(frozen=True, slots=True)
class SynthesisResult:
    audio_path: Path
    provider: str
    voice: str
    bytes_written: int
    subtitle_path: Path | None = None
    chunks_count: int = 1

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "audio_path": str(self.audio_path),
            "provider": self.provider,
            "voice": self.voice,
            "bytes_written": self.bytes_written,
            "subtitle_path": str(self.subtitle_path) if self.subtitle_path else None,
            "chunks_count": self.chunks_count,
        }


@runtime_checkable
class TTSProvider(Protocol):
    name: str
    default_voice: str

    async def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        """Synthesize speech to an audio file (and optional subtitle file)."""
        ...

    async def list_voices(
        self,
        *,
        locale: str | None = None,
        gender: str | None = None,
        query: str | None = None,
    ) -> list[VoiceInfo]:
        """List available voices with optional filtering."""
        ...
