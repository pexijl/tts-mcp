# tts-mcp

Local-first Text-to-Speech MCP Server in Python (MIT License).

Uses Microsoft Edge online voices (`edge-tts`) as the zero-cost, no-API-key default engine with solid Chinese and multilingual quality, and a clean provider abstraction ready for future backends such as **Azure Speech TTS**.

## Features

- **Zero-cost default engine**: Powered by `edge-tts`, no API key required.
- **Local-first**: Runs locally over `stdio` and writes audio directly to local files.
- **Optional `.srt` subtitles**: Generates synchronized `.srt` subtitle files alongside audio on demand.
- **Voice discovery**: Filter available voices by locale, gender, or keyword with in-memory caching.
- **Extensible provider architecture**: `TTSProvider` protocol ready for Azure Speech TTS and other backends.

## Installation & Usage

```bash
uv sync
uv run tts-mcp
```

### MCP Client Configuration (Claude Desktop / Cursor / etc.)

```json
{
  "mcpServers": {
    "tts-mcp": {
      "command": "uv",
      "args": ["--directory", "/path/to/tts-mcp", "run", "tts-mcp"],
      "env": {
        "TTS_DEFAULT_VOICE": "zh-CN-XiaoxiaoNeural",
        "TTS_OUTPUT_DIR": "/path/to/tts-output"
      }
    }
  }
}
```

## Tools

### `text_to_speech`

Convert text into a local MP3 audio file (and optional `.srt` subtitle file).

- `text` *(required)*: Text to synthesize.
- `voice`: Voice short name (default: `TTS_DEFAULT_VOICE` or `zh-CN-XiaoxiaoNeural`).
- `output_path`: Target `.mp3` path (auto-generated inside `TTS_OUTPUT_DIR` if omitted).
- `rate`: Speech rate adjustment, e.g. `"+10%"`, `"-15%"` (default: `"+0%"`).
- `pitch`: Pitch adjustment, e.g. `"+5Hz"`, `"-5Hz"` (default: `"+0Hz"`).
- `volume`: Volume adjustment, e.g. `"+10%"`, `"-10%"` (default: `"+0%"`).
- `generate_subtitles`: Set `true` to also generate an `.srt` file (default: `false`).
- `subtitle_path`: Optional custom `.srt` path.
- `provider`: Engine name (default: `"edge"`).

Returns local file path and metadata:

```json
{
  "audio_path": "/path/to/tts-output/tts_20261217_163500_a1b2c3.mp3",
  "provider": "edge",
  "voice": "zh-CN-XiaoxiaoNeural",
  "bytes_written": 24576,
  "subtitle_path": "/path/to/tts-output/tts_20261217_163500_a1b2c3.srt"
}
```

### `list_voices`

List available voices with optional filtering:

- `locale`: Prefix filter such as `"zh-CN"`, `"zh"`, `"en-US"`.
- `gender`: `"Female"` or `"Male"`.
- `query`: Substring match on `short_name` or `friendly_name`.
- `limit`: Max results returned (default: `50`).
- `provider`: Engine name (default: `"edge"`).

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `TTS_PROVIDER` | `edge` | Default TTS provider |
| `TTS_DEFAULT_VOICE` | `zh-CN-XiaoxiaoNeural` | Default voice short name |
| `TTS_OUTPUT_DIR` | `<tempdir>/tts-mcp` | Default directory for generated files |

## Roadmap

- [x] `edge-tts` default provider (audio + optional `.srt` subtitles)
- [ ] Azure Speech TTS provider (`AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION`)

## License

MIT
