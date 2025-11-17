from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List

import requests
from django.conf import settings

from .models import Chapter, ReportSession, Section

MAX_SOURCE_CHARS = 6000
MAX_REPORT_CHARS = 8000

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\\1>", re.IGNORECASE | re.DOTALL)


def _clean_text(raw: str) -> str:
    """Strip HTML and collapse whitespace for model-ready snippets."""
    text = _SCRIPT_STYLE_RE.sub(" ", raw)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text)
    return text.strip()


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}… (truncated)"


def _read_local_file(path_str: str) -> Dict[str, str]:
    candidate = Path(path_str).expanduser()
    if not candidate.is_absolute():
        candidate = Path(settings.BASE_DIR) / candidate
    try:
        candidate = candidate.resolve(strict=True)
    except OSError as exc:
        return {"status": "error", "error": f"File not found: {exc}", "content": ""}

    if not candidate.is_file():
        return {"status": "error", "error": f"Not a file: {candidate}", "content": ""}

    try:
        raw = candidate.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return {"status": "error", "error": "File is not UTF-8 text.", "content": ""}
    except OSError as exc:
        return {"status": "error", "error": f"Could not read file: {exc}", "content": ""}

    cleaned = _clean_text(raw)
    return {
        "status": "ok",
        "content": _truncate(cleaned, MAX_SOURCE_CHARS),
    }


def _fetch_http_resource(url: str) -> Dict[str, str]:
    try:
        response = requests.get(
            url,
            timeout=15,
            headers={
                "User-Agent": "dganjo-report-agent/1.0 (+https://example.com)",
            },
        )
        response.raise_for_status()
    except Exception as exc:
        return {"status": "error", "error": f"Request failed: {exc}", "content": ""}

    content_type = response.headers.get("Content-Type", "")
    if "text" not in content_type:
        return {
            "status": "error",
            "error": f"Unsupported content type: {content_type}",
            "content": "",
        }

    cleaned = _clean_text(response.text)
    return {
        "status": "ok",
        "content": _truncate(cleaned, MAX_SOURCE_CHARS),
    }


def gather_data_sources(sources: List[str]) -> List[Dict[str, str]]:
    """Retrieve snippets from links or files provided by the user."""
    results: List[Dict[str, str]] = []
    for source in sources:
        source = source.strip()
        if not source:
            continue
        if source.lower().startswith(("http://", "https://")):
            payload = _fetch_http_resource(source)
        else:
            payload = _read_local_file(source)
        payload.update({"source": source})
        results.append(payload)
    return results


def compose_report_markdown(session: ReportSession) -> str:
    """Return a markdown snapshot of the report so far."""
    chapters = (
        Chapter.objects.filter(session=session)
        .prefetch_related("sections")
        .order_by("order", "id")
    )
    lines: List[str] = [f"# {session.topic}", session.description.strip()]
    for chapter in chapters:
        lines.append(f"## {chapter.title}")
        if chapter.summary:
            lines.append(chapter.summary.strip())
        for section in chapter.sections.all():
            lines.append(f"### {section.title}")
            if section.content:
                lines.append(section.content.strip())
            else:
                lines.append("_Pending draft_")
    text = "\n\n".join(filter(None, lines)).strip()
    return _truncate(text, MAX_REPORT_CHARS)


def is_final_section(section: Section) -> bool:
    session = section.chapter.session
    last_chapter = (
        Chapter.objects.filter(session=session)
        .order_by("-order", "-id")
        .first()
    )
    if not last_chapter:
        return False
    last_section = (
        Section.objects.filter(chapter=last_chapter)
        .order_by("-order", "-id")
        .first()
    )
    if not last_section:
        return False
    return section.id == last_section.id
