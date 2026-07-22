from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader


SUPPORTED = {
    ".pdf",
    ".docx",
    ".txt",
    ".csv",
    ".md",
}


def extract_document(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    if not path.is_file():
        raise ValueError(f"Path is not a file: {path}")

    suffix = path.suffix.lower()

    if suffix not in SUPPORTED:
        raise ValueError(
            f"Unsupported file type: {suffix}. "
            f"Supported types: {', '.join(sorted(SUPPORTED))}"
        )

    if suffix == ".pdf":
        return _extract_pdf(path)

    if suffix == ".docx":
        return _extract_docx(path)

    if suffix == ".csv":
        return _extract_csv(path)

    return _extract_text_file(path)


def _extract_pdf(path: Path) -> list[dict[str, Any]]:
    reader = PdfReader(str(path))
    sections: list[dict[str, Any]] = []

    for page_index, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""

        text = text.strip()

        if not text:
            continue

        sections.append(
            {
                "text": text,
                "page_number": page_index + 1,
                "section": f"Page {page_index + 1}",
                "source_type": "pdf",
            }
        )

    return sections


def _extract_docx(path: Path) -> list[dict[str, Any]]:
    document = DocxDocument(str(path))

    sections: list[dict[str, Any]] = []
    current_section = "Document"

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()

        if not text:
            continue

        style_name = (
            paragraph.style.name
            if paragraph.style is not None
            else ""
        )

        if style_name.startswith("Heading"):
            current_section = text
            continue

        sections.append(
            {
                "text": text,
                "page_number": None,
                "section": current_section,
                "source_type": "docx",
            }
        )

    return sections


def _extract_csv(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(
        encoding="utf-8-sig",
        errors="ignore",
    )

    reader = csv.DictReader(io.StringIO(text))
    sections: list[dict[str, Any]] = []

    for row_index, row in enumerate(reader, start=1):
        values = []

        for key, value in row.items():
            if key is None:
                continue

            clean_key = str(key).strip()
            clean_value = (
                str(value).strip()
                if value is not None
                else ""
            )

            values.append(
                f"{clean_key}: {clean_value}"
            )

        if not values:
            continue

        sections.append(
            {
                "text": "; ".join(values),
                "page_number": None,
                "section": f"Row {row_index}",
                "source_type": "csv",
            }
        )

    return sections


def _extract_text_file(
    path: Path,
) -> list[dict[str, Any]]:
    text = path.read_text(
        encoding="utf-8",
        errors="ignore",
    ).strip()

    if not text:
        return []

    return [
        {
            "text": text,
            "page_number": None,
            "section": "Document",
            "source_type": path.suffix.lower().lstrip("."),
        }
    ]