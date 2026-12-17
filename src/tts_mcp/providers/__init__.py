"""TTS provider registry and factory."""

from __future__ import annotations

from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, TTSProvider, VoiceInfo
from tts_mcp.providers.edge import EdgeTTSProvider

_PROVIDERS: dict[str, TTSProvider] = {}


def get_provider(name: str = "edge") -> TTSProvider:
    key = name.strip().lower()
    if key in _PROVIDERS:
        return _PROVIDERS[key]

    if key == "edge":
        provider: TTSProvider = EdgeTTSProvider()
        _PROVIDERS[key] = provider
        return provider

    supported = ", ".join(["edge"])
    raise ValueError(f"Unsupported TTS provider '{name}'. Supported providers: {supported}")


__all__ = [
    "EdgeTTSProvider",
    "SynthesisRequest",
    "SynthesisResult",
    "TTSProvider",
    "VoiceInfo",
    "get_provider",
]
