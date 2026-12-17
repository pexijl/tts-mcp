"""Configuration for tts-mcp with built-in defaults and env overrides."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PROVIDER = "edge"
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"


def default_output_dir() -> Path:
    return Path(tempfile.gettempdir()) / "tts-mcp"


_TRUTHY_VALUES = {"1", "true", "yes", "on"}


def _parse_bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUTHY_VALUES


@dataclass(frozen=True, slots=True)
class TTSConfig:
    provider: str = DEFAULT_PROVIDER
    default_voice: str | None = None
    output_dir: Path = default_output_dir()
    generate_subtitles: bool = True

    @classmethod
    def from_env(cls) -> TTSConfig:
        provider = os.getenv("TTS_PROVIDER", DEFAULT_PROVIDER).strip().lower() or DEFAULT_PROVIDER
        raw_voice = os.getenv("TTS_DEFAULT_VOICE", "").strip()
        default_voice = raw_voice or None
        raw_dir = os.getenv("TTS_OUTPUT_DIR", "").strip()
        output_dir = Path(raw_dir).expanduser().resolve() if raw_dir else default_output_dir()
        generate_subtitles = _parse_bool_env("TTS_GENERATE_SUBTITLES", default=True)
        return cls(
            provider=provider,
            default_voice=default_voice,
            output_dir=output_dir,
            generate_subtitles=generate_subtitles,
        )
