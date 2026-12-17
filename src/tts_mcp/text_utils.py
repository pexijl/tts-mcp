"""Text splitting and parameter validation utilities for TTS synthesis."""

from __future__ import annotations

import re

_RATE_VOLUME_RE = re.compile(r"^[+-]\d+%$")
_PITCH_RE = re.compile(r"^[+-]\d+Hz$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；.!?;])\s*|\n+")
_CLAUSE_SPLIT_RE = re.compile(r"(?<=[，、,:：])\s*")

DEFAULT_MAX_CHUNK_CHARS = 1500


def validate_prosody(*, rate: str, pitch: str, volume: str) -> None:
    """Validate rate, pitch, and volume strings with clear error messages."""
    if not _RATE_VOLUME_RE.match(rate):
        raise ValueError(
            f"Invalid rate '{rate}'. Expected format like '+0%', '+20%', or '-15%'."
        )
    if not _PITCH_RE.match(pitch):
        raise ValueError(
            f"Invalid pitch '{pitch}'. Expected format like '+0Hz', '+5Hz', or '-5Hz'."
        )
    if not _RATE_VOLUME_RE.match(volume):
        raise ValueError(
            f"Invalid volume '{volume}'. Expected format like '+0%', '+10%', or '-10%'."
        )


def _split_long_piece(piece: str, max_chars: int) -> list[str]:
    """Split a single over-long sentence at clause punctuation, whitespace, or hard limit."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(piece) if c.strip()]
    chunks: list[str] = []
    buf = ""

    for clause in clauses:
        if len(clause) > max_chars:
            if buf:
                chunks.append(buf)
                buf = ""
            # Hard-split fallback on very long unbroken text
            for start in range(0, len(clause), max_chars):
                chunks.append(clause[start : start + max_chars])
            continue

        if not buf:
            buf = clause
        elif len(buf) + len(clause) <= max_chars:
            buf += clause
        else:
            chunks.append(buf)
            buf = clause

    if buf:
        chunks.append(buf)
    return chunks


def split_text_into_chunks(text: str, *, max_chars: int = DEFAULT_MAX_CHUNK_CHARS) -> list[str]:
    """Split text into synthesis-friendly chunks along sentence boundaries."""
    if max_chars < 1:
        raise ValueError("max_chars must be >= 1")

    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    raw_sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(cleaned) if s.strip()]
    chunks: list[str] = []
    current = ""

    for sentence in raw_sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_piece(sentence, max_chars))
            continue

        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            sep = "" if current[-1] in "。！？；，、：" else " "
            current = f"{current}{sep}{sentence}"
        else:
            chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return chunks
