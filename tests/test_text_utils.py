"""Unit tests for text splitting and prosody parameter validation."""

from __future__ import annotations

import pytest

from tts_mcp.text_utils import (
    split_text_into_chunks,
    strip_markdown_for_speech,
    validate_prosody,
)


def test_validate_prosody_accepts_valid_values() -> None:
    validate_prosody(rate="+0%", pitch="+0Hz", volume="+0%")
    validate_prosody(rate="+25%", pitch="-10Hz", volume="-5%")


@pytest.mark.parametrize(
    ("rate", "pitch", "volume", "match"),
    [
        ("20%", "+0Hz", "+0%", "Invalid rate"),
        ("+20", "+0Hz", "+0%", "Invalid rate"),
        ("+0%", "5Hz", "+0%", "Invalid pitch"),
        ("+0%", "+5%", "+0%", "Invalid pitch"),
        ("+0%", "+0Hz", "10%", "Invalid volume"),
    ],
)
def test_validate_prosody_rejects_invalid_values(
    rate: str, pitch: str, volume: str, match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        validate_prosody(rate=rate, pitch=pitch, volume=volume)


def test_split_text_short_returns_single_chunk() -> None:
    assert split_text_into_chunks("你好世界。", max_chars=50) == ["你好世界。"]
    assert split_text_into_chunks("   ", max_chars=50) == []


def test_split_text_splits_along_chinese_and_english_sentences() -> None:
    text = "第一句话很短。第二句话也不长！第三句话在这里？Hello world. Another sentence."
    chunks = split_text_into_chunks(text, max_chars=20)
    assert len(chunks) >= 3
    assert all(len(c) <= 20 for c in chunks)
    assert "".join(c.replace(" ", "") for c in chunks) == text.replace(" ", "")


def test_split_text_handles_overlong_unbroken_sentence() -> None:
    text = "甲" * 25
    chunks = split_text_into_chunks(text, max_chars=10)
    assert chunks == ["甲" * 10, "甲" * 10, "甲" * 5]


def test_strip_markdown_for_speech() -> None:
    md = """---
title: Demo
---
# 标题

这是一段**加粗**文本，带一个[链接](https://example.com)和 `code`。

```python
print("ignore me")
```

- 列表项一
"""
    cleaned = strip_markdown_for_speech(md)
    assert "title: Demo" not in cleaned
    assert "print(" not in cleaned
    assert "https://example.com" not in cleaned
    assert "标题" in cleaned
    assert "这是一段加粗文本，带一个链接和 code。" in cleaned
    assert "列表项一" in cleaned

