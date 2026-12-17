# tts-mcp

[English](README.md) | 简体中文

本地优先（Local-first）的 Python 文本转语音（TTS）MCP Server（MIT License）。

默认内置微软 Edge 在线语音（`edge-tts`），**零成本、免 API Key、中文效果开箱即用**；同时内置轻量级 **Azure AI Speech TTS（REST API）** 引擎与统一 Provider 抽象，按需平滑切换。

## 核心特性

- **零成本默认引擎**：基于 `edge-tts`，无需申请 API Key 即可使用。
- **本地优先且省 Token**：通过 `stdio` 运行于本地，音频直接落盘到本地文件；支持通过 `input_file` 直接读取本地 `.txt` / `.md` 文件（自动清洗 Markdown 语法），避免 AI 传递长文消耗大量输出 Token。
- **长文本自动分段**：按中英文句末标点智能分段、逐段重试，并自动修正多段 `.srt` 字幕时间轴，保持连续不归零。
- **可选 `.srt` 字幕**：使用 `edge` 引擎时可同步生成带时间戳的 `.srt` 字幕文件。
- **多引擎支持**：支持 `edge`（默认免费）、`azure`（Azure Speech REST API，零额外依赖）以及 `auto`（检测到 Azure 凭证自动启用，否则回退 `edge`）。
- **音色检索与缓存**：支持按语言区域、性别、关键词筛选可用音色，并带内存缓存。

## 安装与 MCP 客户端配置

### 从 GitHub 直接运行（推荐，通过 `uvx`，无需 clone）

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

### 从 PyPI 运行（发布后可用）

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

### 本地开发运行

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

## MCP 工具说明

### `text_to_speech`

将文本或本地文本 / Markdown 文件合成为本地 MP3 音频（及可选 `.srt` 字幕）。`text` 与 `input_file` **二选一**。

- `text`：要合成的短文本（与 `input_file` 互斥）。
- `input_file`：本地 UTF-8 `.txt` 或 `.md` 文件路径（长文档强烈推荐使用，大幅节省 Token）。
- `strip_markdown`：读取 `.md` / `.markdown` 时是否自动清洗 Markdown 语法（frontmatter、代码块、链接 URL、标题/加粗标记等，默认 `true`）。
- `voice`：音色短名称（默认取 `TTS_DEFAULT_VOICE` 或 `zh-CN-XiaoxiaoNeural`）。
- `output_path`：输出 `.mp3` 路径（不传则自动生成到 `TTS_OUTPUT_DIR` 下）。
- `rate`：语速调节，例如 `"+10%"`、`"-15%"`（默认 `"+0%"`）。
- `pitch`：音调调节，例如 `"+5Hz"`、`"-5Hz"`（默认 `"+0Hz"`）。
- `volume`：音量调节，例如 `"+10%"`、`"-10%"`（默认 `"+0%"`）。
- `generate_subtitles`：是否同步生成 `.srt` 字幕文件（默认 `false`，仅 `edge` 引擎支持）。
- `subtitle_path`：自定义 `.srt` 输出路径（默认与音频同目录同名）。
- `instruction`：可选，自然语言风格/方言指令（由 `qwen` 引擎支持，例如 `"用温柔治愈的语气朗读"`、`"请讲上海话"`）。
- `provider`：TTS 引擎名称，可选 `"edge"`（免费默认）、`"azure"`（Azure Speech REST API）、`"qwen"`（阿里云百炼 `qwen-audio-3.1-tts-flash`/`next`）或 `"auto"`。默认取 `TTS_PROVIDER`。

返回本地文件路径与元数据：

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

列出可用音色并支持条件筛选：

- `locale`：语言区域前缀过滤，例如 `"zh-CN"`、`"zh"`、`"en-US"`。
- `gender`：性别过滤，`"Female"` 或 `"Male"`。
- `query`：对 `short_name` 或 `friendly_name` 进行不区分大小写的关键词匹配。
- `limit`：最多返回条数（默认 `50`）。
- `provider`：引擎名称（`"edge"`、`"azure"` 或 `"auto"`）。

## 环境变量

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `TTS_PROVIDER` | `edge` | 默认 TTS 引擎（`edge`、`azure` 或 `auto`） |
| `TTS_DEFAULT_VOICE` | `zh-CN-XiaoxiaoNeural` | 默认音色短名称 |
| `TTS_OUTPUT_DIR` | `<tempdir>/tts-mcp` | 未指定 `output_path` 时的默认输出目录 |
| `AZURE_SPEECH_KEY` | *(未设置)* | Azure AI Speech 订阅密钥（使用 `azure` 时必填） |
| `AZURE_SPEECH_REGION` | *(未设置)* | Azure 区域，如 `eastasia`、`eastus`（未设自定义端点时必填） |
| `AZURE_SPEECH_ENDPOINT` | *(未设置)* | 可选，自定义 Azure Speech 端点 URL |
| `AZURE_OUTPUT_FORMAT` | `audio-24khz-96kbitrate-mono-mp3` | 可选，Azure `X-Microsoft-OutputFormat` 输出格式 |
| `DASHSCOPE_API_KEY` | *(未设置)* | 阿里云百炼 API Key（使用 `qwen` 时必填） |
| `QWEN_TTS_MODEL` | `qwen-audio-3.1-tts-flash` | Qwen 模型（`qwen-audio-3.1-tts-flash` 或 `qwen-audio-3.1-tts-next`） |
| `QWEN_TTS_BASE_URL` | `https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer` | 可选，海外新加坡或自定义端点 |
| `QWEN_TTS_DEFAULT_VOICE` | `longanqian_v3.1` | 使用 `qwen` 时的默认音色 ID |

## 路线图

- [x] `edge-tts` 零成本默认引擎（MP3 合成 + 可选 `.srt` 字幕）
- [x] 长文本自动分段、连续 `.srt` 时间轴与 prosody 参数校验
- [x] 直接读取本地 `.txt` / `.md` 文件（`input_file`）与 Markdown 语音清洗
- [x] Azure Speech TTS 轻量级 REST API 引擎（`AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION`）
- [x] 阿里云百炼 `qwen-audio-3.1-tts-flash` / `qwen-audio-3.1-tts-next` REST API 引擎（`DASHSCOPE_API_KEY`）

## 开源协议

MIT
