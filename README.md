# tts-mcp

[![CI](https://github.com/pexijl/tts-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/pexijl/tts-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![M8ven Score](https://m8ven.ai/badge/mcp/pexijl-tts-mcp-d7qmdf?v=530db76de2a14102464a8a26db1bd8c1)](https://m8ven.ai/mcp/pexijl-tts-mcp-d7qmdf?s=readme)

English | [简体中文](README.zh-CN.md)

Local-first Text-to-Speech MCP Server in Python.

Uses Microsoft Edge online voices (`edge-tts`) as the zero-cost, no-API-key default engine with solid Chinese and multilingual quality, plus built-in lightweight REST API support for **Azure AI Speech TTS** and **Alibaba Cloud DashScope Qwen-Audio-3.1-TTS**.

## Supported Engines

| Engine (`provider`) | Cost / Auth | `.srt` Subtitles | Highlights |
| --- | --- | --- | --- |
| `edge` *(default)* | Free, no API key | Yes | Zero setup, solid Chinese & multilingual quality, continuous multi-chunk `.srt` |
| `azure` | Pay-as-you-go / F0 free tier (`AZURE_SPEECH_KEY`) | No | Official Azure Speech REST API, zero extra dependencies, enterprise SLA |
| `qwen` | Pay-as-you-go (`DASHSCOPE_API_KEY`) | No | `qwen-audio-3.1-tts-flash` / `next`, natural-language `instruction` for style & dialect |
| `auto` | Auto-detect | Depends | Picks `azure` → `qwen` → `edge` based on configured environment variables |

## Features

- **Zero-cost out of the box**: Powered by `edge-tts` by default—no API key required.
- **Local-first & token-efficient**: Runs locally over `stdio`, writes audio directly to local files, and reads local `.txt` / `.md` files via `input_file` (with automatic Markdown cleanup) so AI agents don't burn output tokens on long articles.
- **Long-text chunking**: Automatically splits long text along sentence boundaries with per-chunk retry and continuous `.srt` subtitle timelines.
- **Safe path handling**: Relative `output_path` values resolve inside `TTS_OUTPUT_DIR` instead of polluting the MCP server directory.
- **Voice discovery**: Filter available voices by locale, gender, or keyword with in-memory caching.

## Quick Start

### Claude Code (CLI)

```bash
claude mcp add tts-mcp -- uvx --from git+https://github.com/pexijl/tts-mcp tts-mcp
```

### MCP Client Configuration (Claude Desktop / Cursor / Windsurf / etc.)

```json
{
  "mcpServers": {
    "tts-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/pexijl/tts-mcp", "tts-mcp"],
      "env": {
        "TTS_DEFAULT_VOICE": "zh-CN-XiaoxiaoNeural",
        "TTS_OUTPUT_DIR": "/path/to/tts-output"
      }
    }
  }
}
```

### Local Development

```bash
uv sync
uv run pytest
uv run tts-mcp
```

```json
{
  "mcpServers": {
    "tts-mcp": {
      "command": "uv",
      "args": ["--directory", "/path/to/tts-mcp", "run", "tts-mcp"]
    }
  }
}
```

## Example Prompts

Once connected, you can ask your AI assistant:

- *"Convert `/path/to/article.md` to Chinese speech with `zh-CN-XiaoxiaoNeural` and generate an `.srt` subtitle file."*
- *"List all Chinese female voices available in `tts-mcp`."*
- *"Use the `qwen` provider to read this paragraph in a gentle, warm tone (`instruction: 用温柔治愈的语气朗读`)."*

## Tools

### `text_to_speech`

Convert text or a local text/Markdown file into a local MP3 audio file (and optional `.srt` subtitle file). Provide **exactly one** of `text` or `input_file`.

- `text`: Short text to synthesize (mutually exclusive with `input_file`).
- `input_file`: Path to a local UTF-8 `.txt` or `.md` file (recommended for long documents to save tokens).
- `strip_markdown`: Strip Markdown syntax (frontmatter, code blocks, links, headings, etc.) when reading `.md`/`.markdown` files (default: `true`).
- `voice`: Voice short name (defaults to `TTS_DEFAULT_VOICE` or the selected provider's default voice).
- `output_path`: Target `.mp3` path. Pass an absolute path to save to a specific workspace directory; relative paths resolve inside `TTS_OUTPUT_DIR`. Auto-generated if omitted.
- `rate`: Speech rate adjustment, e.g. `"+10%"`, `"-15%"` (default: `"+0%"`).
- `pitch`: Pitch adjustment, e.g. `"+5Hz"`, `"-5Hz"` (default: `"+0Hz"`).
- `volume`: Volume adjustment, e.g. `"+10%"`, `"-10%"` (default: `"+0%"`).
- `generate_subtitles`: Whether to also generate an `.srt` file (defaults to `TTS_GENERATE_SUBTITLES`, which is `true` for `edge`; ignored by providers without SRT support unless explicitly set `true`).
- `subtitle_path`: Optional custom `.srt` path.
- `instruction`: Optional natural-language style/dialect instruction supported by `qwen` (e.g. `"用温柔治愈的语气朗读"`).
- `provider`: Engine name: `"edge"`, `"azure"`, `"qwen"`, or `"auto"`. Defaults to `TTS_PROVIDER`.

Returns local file path and metadata:

```json
{
  "audio_path": "/path/to/tts-output/article_20261217_163500_a1b2c3.mp3",
  "provider": "edge",
  "voice": "zh-CN-XiaoxiaoNeural",
  "bytes_written": 43488,
  "subtitle_path": "/path/to/tts-output/article_20261217_163500_a1b2c3.srt",
  "chunks_count": 1
}
```

### `list_voices`

List available voices with optional filtering:

- `locale`: Prefix filter such as `"zh-CN"`, `"zh"`, `"en-US"`.
- `gender`: `"Female"` or `"Male"`.
- `query`: Substring match on `short_name` or `friendly_name`.
- `limit`: Max results returned (default: `50`).
- `provider`: Engine name (`"edge"`, `"azure"`, `"qwen"`, or `"auto"`).

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `TTS_PROVIDER` | `edge` | Default TTS provider (`edge`, `azure`, `qwen`, or `auto`) |
| `TTS_DEFAULT_VOICE` | *(provider default)* | Override default voice across providers |
| `TTS_OUTPUT_DIR` | `<tempdir>/tts-mcp` | Default directory for generated files and relative paths |
| `TTS_GENERATE_SUBTITLES` | `true` | Default for `generate_subtitles` (`false`/`0`/`no` to disable `.srt` by default; `edge` only) |
| `AZURE_SPEECH_KEY` | *(unset)* | Azure AI Speech subscription key (required for `azure`) |
| `AZURE_SPEECH_REGION` | *(unset)* | Azure region, e.g. `eastasia`, `eastus` |
| `AZURE_SPEECH_ENDPOINT` | *(unset)* | Optional custom Azure Speech endpoint URL |
| `AZURE_OUTPUT_FORMAT` | `audio-24khz-96kbitrate-mono-mp3` | Optional Azure `X-Microsoft-OutputFormat` header |
| `DASHSCOPE_API_KEY` | *(unset)* | Alibaba Cloud DashScope API key (required for `qwen`) |
| `QWEN_TTS_MODEL` | `qwen-audio-3.1-tts-flash` | Qwen model (`qwen-audio-3.1-tts-flash` or `qwen-audio-3.1-tts-next`) |
| `QWEN_TTS_BASE_URL` | `https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer` | Optional custom/international DashScope endpoint |
| `QWEN_TTS_DEFAULT_VOICE` | `longanqian_v3.1` | Default voice ID when using `qwen` |

## License

MIT
