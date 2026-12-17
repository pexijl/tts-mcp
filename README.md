# tts-mcp

English | [简体中文](README.zh-CN.md)

Local-first Text-to-Speech MCP Server in Python (MIT License).

Uses Microsoft Edge online voices (`edge-tts`) as the zero-cost, no-API-key default engine with solid Chinese and multilingual quality, and a clean provider abstraction ready for future backends such as **Azure Speech TTS**.

## Features

- **Zero-cost default engine**: Powered by `edge-tts`, no API key required.
- **Local-first & token-efficient**: Runs locally over `stdio`, writes audio directly to local files, and supports reading local `.txt` / `.md` files via `input_file` so AI agents don't burn output tokens passing long articles.
- **Long-text chunking**: Automatically splits long text along sentence boundaries with per-chunk retry and continuous `.srt` subtitle timelines.
- **Optional `.srt` subtitles**: Generates synchronized `.srt` subtitle files alongside audio on demand.
- **Voice discovery**: Filter available voices by locale, gender, or keyword with in-memory caching.
- **Extensible provider architecture**: `TTSProvider` protocol ready for Azure Speech TTS and other backends.

## Installation & MCP Client Configuration

### Run from GitHub (via `uvx`, no clone required)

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

### Run from PyPI (once published)

```json
{
  "mcpServers": {
    "tts-mcp": {
      "command": "uvx",
      "args": ["tts-mcp"]
    }
  }
}
```

### Local Development

```bash
uv sync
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

## Tools

### `text_to_speech`

Convert text or a local text/Markdown file into a local MP3 audio file (and optional `.srt` subtitle file). Provide **exactly one** of `text` or `input_file`.

- `text`: Text to synthesize (mutually exclusive with `input_file`).
- `input_file`: Path to a local UTF-8 `.txt` or `.md` file (recommended for long documents to save tokens).
- `strip_markdown`: Strip Markdown syntax (frontmatter, code blocks, links, headings, etc.) when reading `.md`/`.markdown` files (default: `true`).
- `voice`: Voice short name (default: `TTS_DEFAULT_VOICE` or `zh-CN-XiaoxiaoNeural`).
- `output_path`: Target `.mp3` path (auto-generated inside `TTS_OUTPUT_DIR` if omitted).
- `rate`: Speech rate adjustment, e.g. `"+10%"`, `"-15%"` (default: `"+0%"`).
- `pitch`: Pitch adjustment, e.g. `"+5Hz"`, `"-5Hz"` (default: `"+0Hz"`).
- `volume`: Volume adjustment, e.g. `"+10%"`, `"-10%"` (default: `"+0%"`).
- `generate_subtitles`: Set `true` to also generate an `.srt` file (default: `false`).
- `subtitle_path`: Optional custom `.srt` path.
- `instruction`: Optional natural-language style/dialect instruction supported by Qwen TTS (e.g. `"用温柔治愈的语气朗读"`).
- `provider`: Engine name: `"edge"` (free default), `"azure"` (Azure Speech REST API), `"qwen"` (DashScope `qwen-audio-3.1-tts-flash`/`next`), or `"auto"`. Defaults to `TTS_PROVIDER`.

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
- `instruction`: Optional natural-language style/dialect instruction supported by Qwen TTS (e.g. `"用温柔治愈的语气朗读"`).
- `provider`: Engine name: `"edge"` (free default), `"azure"` (Azure Speech REST API), `"qwen"` (DashScope `qwen-audio-3.1-tts-flash`/`next`), or `"auto"`. Defaults to `TTS_PROVIDER`.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `TTS_PROVIDER` | `edge` | Default TTS provider (`edge`, `azure`, or `auto`) |
| `TTS_DEFAULT_VOICE` | `zh-CN-XiaoxiaoNeural` | Default voice short name |
| `TTS_OUTPUT_DIR` | `<tempdir>/tts-mcp` | Default directory for generated files |
| `AZURE_SPEECH_KEY` | *(unset)* | Azure AI Speech subscription key (required for `azure`) |
| `AZURE_SPEECH_REGION` | *(unset)* | Azure region, e.g. `eastasia`, `eastus` (required for `azure` unless endpoint is set) |
| `AZURE_SPEECH_ENDPOINT` | *(unset)* | Optional custom Azure Speech endpoint URL |
| `AZURE_OUTPUT_FORMAT` | `audio-24khz-96kbitrate-mono-mp3` | Optional Azure `X-Microsoft-OutputFormat` header |
| `DASHSCOPE_API_KEY` | *(unset)* | Alibaba Cloud DashScope API key (required for `qwen`) |
| `QWEN_TTS_MODEL` | `qwen-audio-3.1-tts-flash` | Qwen TTS model (`qwen-audio-3.1-tts-flash` or `qwen-audio-3.1-tts-next`) |
| `QWEN_TTS_BASE_URL` | `https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer` | Optional custom/international DashScope endpoint |
| `QWEN_TTS_DEFAULT_VOICE` | `longanqian_v3.1` | Default voice ID when using `qwen` |

## Roadmap

- [x] `edge-tts` default provider (audio + optional `.srt` subtitles)
- [x] Long-text chunking with continuous `.srt` timelines & prosody validation
- [x] Direct local `.txt` / `.md` file input (`input_file`) with Markdown cleanup
- [x] Azure Speech TTS provider via lightweight REST API (`AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION`)
- [x] DashScope `qwen-audio-3.1-tts-flash` / `qwen-audio-3.1-tts-next` provider via REST API (`DASHSCOPE_API_KEY`)

## License

MIT
