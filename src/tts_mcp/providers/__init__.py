"""TTS provider registry and factory."""

from __future__ import annotations

import os

from tts_mcp.providers.azure import AzureTTSProvider
from tts_mcp.providers.base import SynthesisRequest, SynthesisResult, TTSProvider, VoiceInfo
from tts_mcp.providers.edge import EdgeTTSProvider

_PROVIDERS: dict[str, TTSProvider] = {}


def _has_azure_credentials() -> bool:
    has_key = bool(os.getenv("AZURE_SPEECH_KEY", "").strip())
    has_target = bool(
        os.getenv("AZURE_SPEECH_REGION", "").strip()
        or os.getenv("AZURE_SPEECH_ENDPOINT", "").strip()
    )
    return has_key and has_target


def get_provider(name: str = "edge") -> TTSProvider:
    key = name.strip().lower()
    if key == "auto":
        key = "azure" if _has_azure_credentials() else "edge"

    if key in _PROVIDERS:
        return _PROVIDERS[key]

    if key == "edge":
        provider: TTSProvider = EdgeTTSProvider()
        _PROVIDERS[key] = provider
        return provider

    if key == "azure":
        # Create fresh instance if env credentials changed, or cache once created
        provider = AzureTTSProvider()
        _PROVIDERS[key] = provider
        return provider

    supported = ", ".join(["edge", "azure", "auto"])
    raise ValueError(f"Unsupported TTS provider '{name}'. Supported providers: {supported}")


__all__ = [
    "AzureTTSProvider",
    "EdgeTTSProvider",
    "SynthesisRequest",
    "SynthesisResult",
    "TTSProvider",
    "VoiceInfo",
    "get_provider",
]
