"""FastMCP server exposing Text-to-Speech tools."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from mcp.server.mcpserver import MCPServer

from tts_mcp.config import TTSConfig
from tts_mcp.providers import SynthesisRequest, get_provider

mcp = MCPServer("tts-mcp")


def _resolve_output_path(output_path: str | None, config: TTSConfig) -> Path:
    if output_path and output_path.strip():
        return Path(output_path).expanduser().resolve()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"tts_{timestamp}_{uuid4().hex[:6]}.mp3"
    return (config.output_dir / filename).resolve()


@mcp.tool()
async def text_to_speech(
    text: str,
    voice: str | None = None,
    output_path: str | None = None,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    volume: str = "+0%",
    generate_subtitles: bool = False,
    subtitle_path: str | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Convert text to a local speech audio file (MP3) with optional SRT subtitles.

    Args:
        text: The text content to synthesize into speech.
        voice: Voice short name (e.g. 'zh-CN-XiaoxiaoNeural'). Defaults to TTS_DEFAULT_VOICE.
        output_path: Target path for the generated audio file. Auto-generated in TTS_OUTPUT_DIR if omitted.
        rate: Speech rate adjustment, e.g. '+10%', '-15%', '+0%'.
        pitch: Pitch adjustment, e.g. '+5Hz', '-5Hz', '+0Hz'.
        volume: Volume adjustment, e.g. '+10%', '-10%', '+0%'.
        generate_subtitles: Whether to also generate an .srt subtitle file.
        subtitle_path: Custom path for the .srt file (defaults to same stem as output_path).
        provider: TTS engine name. Defaults to TTS_PROVIDER ('edge').
    """
    config = TTSConfig.from_env()
    tts_provider = get_provider(provider or config.provider)

    resolved_audio_path = _resolve_output_path(output_path, config)
    resolved_subtitle_path = (
        Path(subtitle_path).expanduser().resolve()
        if subtitle_path and subtitle_path.strip()
        else None
    )

    request = SynthesisRequest(
        text=text,
        output_path=resolved_audio_path,
        voice=(voice or config.default_voice).strip(),
        rate=rate,
        pitch=pitch,
        volume=volume,
        generate_subtitles=generate_subtitles,
        subtitle_path=resolved_subtitle_path,
    )
    result = await tts_provider.synthesize(request)
    return result.to_dict()


@mcp.tool()
async def list_voices(
    locale: str | None = None,
    gender: str | None = None,
    query: str | None = None,
    limit: int = 50,
    provider: str | None = None,
) -> dict[str, Any]:
    """List available TTS voices with optional filtering.

    Args:
        locale: Locale prefix filter, e.g. 'zh-CN', 'zh', 'en-US'.
        gender: Gender filter, e.g. 'Female' or 'Male'.
        query: Case-insensitive substring match against voice short_name or friendly_name.
        limit: Maximum number of voices to return (default 50).
        provider: TTS engine name. Defaults to TTS_PROVIDER ('edge').
    """
    config = TTSConfig.from_env()
    tts_provider = get_provider(provider or config.provider)

    voices = await tts_provider.list_voices(locale=locale, gender=gender, query=query)
    safe_limit = max(1, limit)
    sliced = voices[:safe_limit]
    return {
        "provider": tts_provider.name,
        "total": len(voices),
        "returned": len(sliced),
        "voices": [v.to_dict() for v in sliced],
    }


def main() -> None:
    """Run the tts-mcp server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
