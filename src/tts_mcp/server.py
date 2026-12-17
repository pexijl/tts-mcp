"""FastMCP server exposing Text-to-Speech tools."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from tts_mcp.config import TTSConfig
from tts_mcp.providers import SynthesisRequest, get_provider
from tts_mcp.text_utils import strip_markdown_for_speech

mcp = MCPServer("tts-mcp")

_MARKDOWN_SUFFIXES = {".md", ".markdown"}


def _resolve_relative_to_output_dir(raw_path: str, config: TTSConfig) -> Path:
    candidate = Path(raw_path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    base_dir = config.output_dir.resolve()
    resolved = (base_dir / candidate).resolve()
    if not resolved.is_relative_to(base_dir):
        raise ValueError(
            f"Relative path '{raw_path}' escapes TTS_OUTPUT_DIR ({base_dir}). "
            "Pass an absolute path to write outside TTS_OUTPUT_DIR."
        )
    return resolved


def _resolve_output_path(
    output_path: str | None,
    config: TTSConfig,
    *,
    stem_prefix: str = "tts",
) -> Path:
    if output_path and output_path.strip():
        return _resolve_relative_to_output_dir(output_path.strip(), config)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{stem_prefix}_{timestamp}_{uuid4().hex[:6]}.mp3"
    return (config.output_dir / filename).resolve()


@mcp.tool()
async def text_to_speech(
    text: Annotated[
        str | None,
        Field(
            description=(
                "Short text to synthesize (mutually exclusive with input_file). "
                "For local files or long documents, pass input_file instead to save tokens."
            )
        ),
    ] = None,
    input_file: Annotated[
        str | None,
        Field(
            description=(
                "Path to a local UTF-8 .txt or .md file to read and synthesize directly "
                "(mutually exclusive with text; preferred for local files and long articles)."
            )
        ),
    ] = None,
    voice: Annotated[
        str | None,
        Field(description="Voice short name, e.g. 'zh-CN-XiaoxiaoNeural'. Defaults to TTS_DEFAULT_VOICE."),
    ] = None,
    output_path: Annotated[
        str | None,
        Field(
            description=(
                "Target .mp3 file path. Pass an absolute path to save to a specific workspace "
                "directory; relative paths are resolved inside TTS_OUTPUT_DIR. Auto-generated if omitted."
            )
        ),
    ] = None,
    rate: Annotated[
        str,
        Field(description="Speech rate adjustment, e.g. '+10%', '-15%', '+0%'."),
    ] = "+0%",
    pitch: Annotated[
        str,
        Field(description="Pitch adjustment, e.g. '+5Hz', '-5Hz', '+0Hz'."),
    ] = "+0Hz",
    volume: Annotated[
        str,
        Field(description="Volume adjustment, e.g. '+10%', '-10%', '+0%'."),
    ] = "+0%",
    generate_subtitles: Annotated[
        bool | None,
        Field(
            description=(
                "Whether to also generate a synchronized .srt subtitle file. "
                "Defaults to TTS_GENERATE_SUBTITLES (true for 'edge'; ignored by providers without SRT support unless explicitly set true)."
            )
        ),
    ] = None,
    subtitle_path: Annotated[
        str | None,
        Field(description="Custom .srt output path (defaults to same stem as output_path)."),
    ] = None,
    strip_markdown: Annotated[
        bool,
        Field(description="Strip Markdown syntax when reading .md/.markdown input_file."),
    ] = True,
    instruction: Annotated[
        str | None,
        Field(
            description=(
                "Optional natural-language style/dialect instruction supported by Qwen TTS "
                "(e.g. '用温柔治愈的语气朗读' or '请讲上海话'). Ignored by other providers."
            )
        ),
    ] = None,
    provider: Annotated[
        str | None,
        Field(
            description=(
                "TTS engine name: 'edge' (free default), 'azure' (Azure Speech REST API), "
                "'qwen' (DashScope qwen-audio-3.1-tts-flash/next), or 'auto'. "
                "Defaults to TTS_PROVIDER."
            )
        ),
    ] = None,
) -> dict[str, Any]:
    """Convert text or a local text/Markdown file to a speech audio file (MP3) with optional SRT subtitles.

    Provide exactly one of `text` or `input_file`. For long articles or documents, prefer
    `input_file` to avoid passing large text through tool arguments.

    Args:
        text: The text content to synthesize into speech (mutually exclusive with input_file).
        input_file: Path to a local UTF-8 text or Markdown file to read and synthesize.
        voice: Voice short name (e.g. 'zh-CN-XiaoxiaoNeural'). Defaults to TTS_DEFAULT_VOICE.
        output_path: Target path for the generated audio file. Auto-generated in TTS_OUTPUT_DIR if omitted.
        rate: Speech rate adjustment, e.g. '+10%', '-15%', '+0%'.
        pitch: Pitch adjustment, e.g. '+5Hz', '-5Hz', '+0Hz'.
        volume: Volume adjustment, e.g. '+10%', '-10%', '+0%'.
        generate_subtitles: Whether to also generate an .srt subtitle file. Defaults to TTS_GENERATE_SUBTITLES (true for 'edge').
        subtitle_path: Custom path for the .srt file (defaults to same stem as output_path).
        strip_markdown: When reading a .md/.markdown input_file, strip Markdown syntax before synthesis.
        provider: TTS engine name. Defaults to TTS_PROVIDER ('edge').
    """
    has_text = bool(text and text.strip())
    has_file = bool(input_file and input_file.strip())
    if has_text == has_file:
        raise ValueError("Provide exactly one of 'text' or 'input_file'.")

    stem_prefix = "tts"
    if has_file:
        assert input_file is not None
        source_path = Path(input_file).expanduser().resolve()
        if not source_path.is_file():
            raise FileNotFoundError(f"input_file not found: {source_path}")
        content = source_path.read_text(encoding="utf-8")
        if strip_markdown and source_path.suffix.lower() in _MARKDOWN_SUFFIXES:
            content = strip_markdown_for_speech(content)
        stem_prefix = source_path.stem or "tts"
    else:
        assert text is not None
        content = text

    config = TTSConfig.from_env()
    tts_provider = get_provider(provider or config.provider)

    resolved_audio_path = _resolve_output_path(output_path, config, stem_prefix=stem_prefix)
    resolved_subtitle_path = (
        _resolve_relative_to_output_dir(subtitle_path.strip(), config)
        if subtitle_path and subtitle_path.strip()
        else None
    )

    resolved_voice = (voice or config.default_voice or tts_provider.default_voice).strip()
    if generate_subtitles is not None:
        effective_subtitles = generate_subtitles
    else:
        effective_subtitles = config.generate_subtitles and tts_provider.name == "edge"
    request = SynthesisRequest(
        text=content,
        output_path=resolved_audio_path,
        voice=resolved_voice,
        rate=rate,
        pitch=pitch,
        volume=volume,
        generate_subtitles=effective_subtitles,
        subtitle_path=resolved_subtitle_path,
        instruction=instruction,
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
