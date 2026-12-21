# tts-mcp

[![CI](https://github.com/pexijl/tts-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/pexijl/tts-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![M8ven Score](https://m8ven.ai/badge/mcp/pexijl-tts-mcp-d7qmdf?v=530db76de2a14102464a8a26db1bd8c1)](https://m8ven.ai/mcp/pexijl-tts-mcp-d7qmdf?s=readme)

[English](README.md) | 简体中文

本地优先（Local-first）的 Python 文本转语音（TTS）MCP Server。

默认内置微软 Edge 在线语音（`edge-tts`），**零成本、免 API Key、中文效果开箱即用**；同时内置轻量级 REST API 支持 **Azure AI Speech TTS** 与 **阿里云百炼 Qwen-Audio-3.1-TTS**，按需平滑切换。

## 支持引擎对比

| 引擎 (`provider`) | 成本 / 鉴权 | `.srt` 字幕 | 特点 |
| --- | --- | --- | --- |
| `edge` *（默认）* | 免费、免 Key | 支持 | 零门槛开箱即用，中文及多语种自然，支持长文本连续 `.srt` |
| `azure` | 按量 / F0 免费额度（`AZURE_SPEECH_KEY`） | 不支持 | 官方 REST API，零额外依赖，适合企业级稳定调用 |
| `qwen` | 按量计费（`DASHSCOPE_API_KEY`） | 不支持 | `qwen-audio-3.1-tts-flash` / `next`，支持自然语言 `instruction` 控制风格与方言 |
| `auto` | 自动检测 | 视引擎而定 | 按环境变量自动选择：`azure` → `qwen` → `edge` |

## 核心特性

- **零成本默认引擎**：基于 `edge-tts`，无需申请 API Key 即可使用。
- **本地优先且省 Token**：通过 `stdio` 运行于本地，音频直接落盘到本地文件；支持通过 `input_file` 直接读取本地 `.txt` / `.md` 文件（自动清洗 Markdown 语法），避免 AI 传递长文消耗大量输出 Token。
- **长文本自动分段**：按中英文句末标点智能分段、逐段重试，并自动修正多段 `.srt` 字幕时间轴，保持连续不归零。
- **安全路径解析**：传入相对路径 `output_path` 时统一解析到 `TTS_OUTPUT_DIR`，不会污染 MCP Server 自身目录。
- **音色检索与缓存**：支持按语言区域、性别、关键词筛选可用音色，并带内存缓存。

## 快速开始

### Claude Code（命令行一行安装）

```bash
claude mcp add tts-mcp -- uvx --from git+https://github.com/pexijl/tts-mcp tts-mcp
```

### MCP 客户端配置（Claude Desktop / Cursor / Windsurf 等）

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

### 本地开发运行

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

## 使用示例

接入后，可以直接对 AI 这样说：

- *“把 `/path/to/article.md` 转成中文语音，并同步生成 `.srt` 字幕文件。”*
- *“列出 `tts-mcp` 里所有中文女声音色。”*
- *“用 `qwen` 引擎、温柔治愈的语气（`instruction: 用温柔治愈的语气朗读`）把这段话合成语音。”*

## MCP 工具说明

### `text_to_speech`

将文本或本地文本 / Markdown 文件合成为本地 MP3 音频（及可选 `.srt` 字幕）。`text` 与 `input_file` **二选一**。

- `text`：要合成的短文本（与 `input_file` 互斥）。
- `input_file`：本地 UTF-8 `.txt` 或 `.md` 文件路径（长文档强烈推荐使用，大幅节省 Token）。
- `strip_markdown`：读取 `.md` / `.markdown` 时是否自动清洗 Markdown 语法（frontmatter、代码块、链接 URL、标题/加粗标记等，默认 `true`）。
- `voice`：音色短名称（默认取 `TTS_DEFAULT_VOICE` 或当前引擎自带默认音色）。
- `output_path`：输出 `.mp3` 路径。传绝对路径可保存到指定工作区目录；相对路径会解析到 `TTS_OUTPUT_DIR` 下；不传则自动生成文件名。
- `rate`：语速调节，例如 `"+10%"`、`"-15%"`（默认 `"+0%"`）。
- `pitch`：音调调节，例如 `"+5Hz"`、`"-5Hz"`（默认 `"+0Hz"`）。
- `volume`：音量调节，例如 `"+10%"`、`"-10%"`（默认 `"+0%"`）。
- `generate_subtitles`：是否同步生成 `.srt` 字幕文件（默认读取 `TTS_GENERATE_SUBTITLES`，`edge` 引擎缺省为 `true`；不支持字幕的引擎在未显式传 `true` 时自动跳过）。
- `subtitle_path`：自定义 `.srt` 输出路径（默认与音频同目录同名）。
- `instruction`：可选，自然语言风格/方言指令（由 `qwen` 引擎支持，例如 `"用温柔治愈的语气朗读"`、`"请讲上海话"`）。
- `provider`：TTS 引擎名称，可选 `"edge"`、`"azure"`、`"qwen"` 或 `"auto"`。默认取 `TTS_PROVIDER`。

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
- `provider`：引擎名称（`"edge"`、`"azure"`、`"qwen"` 或 `"auto"`）。

## 环境变量

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `TTS_PROVIDER` | `edge` | 默认 TTS 引擎（`edge`、`azure`、`qwen` 或 `auto`） |
| `TTS_DEFAULT_VOICE` | *(各引擎默认)* | 全局覆盖默认音色短名称 |
| `TTS_OUTPUT_DIR` | `<tempdir>/tts-mcp` | 未指定 `output_path` 或传入相对路径时的默认输出目录 |
| `TTS_GENERATE_SUBTITLES` | `true` | `generate_subtitles` 的默认值（设为 `false`/`0`/`no` 可默认关闭 `.srt` 字幕，仅 `edge` 生效） |
| `AZURE_SPEECH_KEY` | *(未设置)* | Azure AI Speech 订阅密钥（使用 `azure` 时必填） |
| `AZURE_SPEECH_REGION` | *(未设置)* | Azure 区域，如 `eastasia`、`eastus` |
| `AZURE_SPEECH_ENDPOINT` | *(未设置)* | 可选，自定义 Azure Speech 端点 URL |
| `AZURE_OUTPUT_FORMAT` | `audio-24khz-96kbitrate-mono-mp3` | 可选，Azure `X-Microsoft-OutputFormat` 输出格式 |
| `DASHSCOPE_API_KEY` | *(未设置)* | 阿里云百炼 API Key（使用 `qwen` 时必填） |
| `QWEN_TTS_MODEL` | `qwen-audio-3.1-tts-flash` | Qwen 模型（`qwen-audio-3.1-tts-flash` 或 `qwen-audio-3.1-tts-next`） |
| `QWEN_TTS_BASE_URL` | `https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer` | 可选，海外新加坡或自定义端点 |
| `QWEN_TTS_DEFAULT_VOICE` | `longanqian_v3.1` | 使用 `qwen` 时的默认音色 ID |

## 开源协议

MIT
