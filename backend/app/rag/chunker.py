from __future__ import annotations

import re
from typing import Any


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def chunk_sections(
    sections: list[dict[str, Any]],
    chunk_size: int = 900,
    overlap: int = 140,
) -> list[dict[str, Any]]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if overlap < 0:
        raise ValueError("overlap cannot be negative")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    chunks: list[dict[str, Any]] = []

    for section_index, section in enumerate(sections):
        text = clean_text(str(section.get("text", "")))

        if not text:
            continue

        start = 0
        chunk_index = 0

        while start < len(text):
            end = min(len(text), start + chunk_size)

            if end < len(text):
                sentence_boundary = max(
                    text.rfind(". ", start, end),
                    text.rfind("; ", start, end),
                    text.rfind("? ", start, end),
                    text.rfind("! ", start, end),
                )

                if sentence_boundary > start + (chunk_size // 2):
                    end = sentence_boundary + 1

            content = text[start:end].strip()

            if content:
                chunks.append(
                    {
                        **section,
                        "content": content,
                        "section_index": section_index,
                        "chunk_index": chunk_index,
                        "char_start": start,
                        "char_end": end,
                    }
                )

            if end >= len(text):
                break

            start = end - overlap
            chunk_index += 1

    return chunks