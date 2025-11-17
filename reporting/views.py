from __future__ import annotations

import json
from io import BytesIO
from collections.abc import Iterable
from typing import Any, Dict, List, Optional

from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from docx import Document

from . import llm
from .models import Chapter, ReportSession, Section
from .services import compose_report_markdown, gather_data_sources, is_final_section


@ensure_csrf_cookie
def index(request: HttpRequest) -> HttpResponse:
    """Serve the single-page application shell."""
    return render(request, "reporting/index.html")


def _json_error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def _parse_json(request: HttpRequest) -> Dict[str, Any]:
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Request body must be valid JSON") from exc


def _serialize_section(section: Section) -> Dict[str, Any]:
    return {
        "id": section.id,
        "chapter_id": section.chapter_id,
        "chapter_title": section.chapter.title,
        "chapter_summary": section.chapter.summary,
        "title": section.title,
        "order": section.order,
        "goals": section.goals,
        "instructions": section.instructions,
        "data_sources": section.data_sources,
        "status": section.status,
        "content": section.content,
    }


def _serialize_chapter(chapter: Chapter) -> Dict[str, Any]:
    return {
        "id": chapter.id,
        "title": chapter.title,
        "order": chapter.order,
        "summary": chapter.summary,
        "sections": [_serialize_section(section) for section in chapter.sections.all()],
    }


def _serialize_session(session: ReportSession) -> Dict[str, Any]:
    session.refresh_from_db()
    chapters = session.chapters.prefetch_related("sections__chapter").all()
    serialized_chapters = [_serialize_chapter(chapter) for chapter in chapters]
    next_section = _next_pending_section(session)
    return {
        "id": session.id,
        "topic": session.topic,
        "description": session.description,
        "status": session.status,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "chapters": serialized_chapters,
        "next_section": _serialize_section(next_section) if next_section else None,
        "is_complete": session.status == ReportSession.Status.COMPLETE,
    }


def _next_pending_section(session: ReportSession) -> Optional[Section]:
    return (
        Section.objects.filter(chapter__session=session)
        .filter(status__in=[Section.Status.PENDING, Section.Status.WAITING_INPUT])
        .select_related("chapter")
        .order_by("chapter__order", "order")
        .first()
    )


def _replace_outline(session: ReportSession, outline: Dict[str, Any]) -> None:
    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        raise ValueError("Outline must include a non-empty 'chapters' list")

    with transaction.atomic():
        session.chapters.all().delete()

        for chapter_index, chapter_payload in enumerate(chapters, start=1):
            chapter_title = chapter_payload.get("title")
            if not chapter_title:
                raise ValueError("Each chapter requires a title")
            chapter_summary = chapter_payload.get("summary", "")

            chapter = Chapter.objects.create(
                session=session,
                title=str(chapter_title),
                order=chapter_index,
                summary=str(chapter_summary or ""),
            )

            sections_payload = chapter_payload.get("sections") or []
            if not sections_payload:
                raise ValueError(f"Chapter '{chapter_title}' must have at least one section")

            for section_index, section_payload in enumerate(sections_payload, start=1):
                section_title = section_payload.get("title")
                if not section_title:
                    raise ValueError("Each section requires a title")
                goals = section_payload.get("goals", "")

                Section.objects.create(
                    chapter=chapter,
                    title=str(section_title),
                    order=section_index,
                    goals=str(goals or ""),
                )

    session.status = ReportSession.Status.OUTLINE_REVIEW
    session.save(update_fields=["status", "updated_at"])


@require_POST
def create_session(request: HttpRequest) -> JsonResponse:
    try:
        payload = _parse_json(request)
    except ValueError as err:
        return _json_error(str(err), status=400)

    topic = (payload.get("topic") or "").strip()
    description = (payload.get("description") or "").strip()
    if not topic:
        return _json_error("Topic is required", status=400)

    session = ReportSession.objects.create(
        topic=topic,
        description=description,
        status=ReportSession.Status.OUTLINE_PENDING,
    )

    try:
        outline = llm.generate_outline(topic=topic, description=description)
    except llm.LLMConfigurationError as err:
        session.delete()
        return _json_error(str(err), status=500)
    except Exception as err:  # pragma: no cover - depends on external service
        session.delete()
        return _json_error(f"Outline generation failed: {err}", status=502)

    try:
        _replace_outline(session, outline)
    except ValueError as err:
        session.delete()
        return _json_error(str(err), status=400)

    return JsonResponse(_serialize_session(session), status=201)


@require_GET
def get_session(request: HttpRequest, session_id: int) -> JsonResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    return JsonResponse(_serialize_session(session))


@require_http_methods(["PUT"])
def update_outline(request: HttpRequest, session_id: int) -> JsonResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    try:
        payload = _parse_json(request)
    except ValueError as err:
        return _json_error(str(err), status=400)

    try:
        _replace_outline(session, payload)
    except ValueError as err:
        return _json_error(str(err), status=400)

    return JsonResponse(_serialize_session(session))


@require_POST
def start_drafting(request: HttpRequest, session_id: int) -> JsonResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    if session.status not in {
        ReportSession.Status.OUTLINE_REVIEW,
        ReportSession.Status.OUTLINE_PENDING,
    }:
        return _json_error("Drafting can only begin after outline approval", status=400)

    session.status = ReportSession.Status.DRAFTING
    session.save(update_fields=["status", "updated_at"])

    next_section = _next_pending_section(session)
    if next_section:
        next_section.status = Section.Status.WAITING_INPUT
        next_section.save(update_fields=["status"])

    return JsonResponse(_serialize_session(session))


def _find_section(session: ReportSession, section_id: int) -> Section:
    section = get_object_or_404(Section, id=section_id, chapter__session=session)
    return section


def _advance_to_next_section(session: ReportSession) -> None:
    next_section = (
        Section.objects.filter(chapter__session=session, status=Section.Status.PENDING)
        .select_related("chapter")
        .order_by("chapter__order", "order")
        .first()
    )
    if next_section:
        next_section.status = Section.Status.WAITING_INPUT
        next_section.save(update_fields=["status"])
    else:
        session.status = ReportSession.Status.COMPLETE
        session.save(update_fields=["status", "updated_at"])


@require_POST
def draft_section(request: HttpRequest, session_id: int, section_id: int) -> JsonResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    section = _find_section(session, section_id)

    if session.status not in {
        ReportSession.Status.DRAFTING,
        ReportSession.Status.COMPLETE,
    }:
        return _json_error("Drafting has not started for this session", status=400)

    try:
        payload = _parse_json(request)
    except ValueError as err:
        return _json_error(str(err), status=400)

    instructions = (payload.get("instructions") or "").strip()
    data_sources_raw = payload.get("data_sources") or []
    if isinstance(data_sources_raw, str):
        data_sources: List[str] = [
            item.strip() for item in data_sources_raw.split(",") if item.strip()
        ]
    elif isinstance(data_sources_raw, Iterable):
        data_sources = [str(item).strip() for item in data_sources_raw if str(item).strip()]
    else:
        return _json_error("data_sources must be a list or comma separated string", status=400)

    section.instructions = instructions
    section.data_sources = data_sources
    section.status = Section.Status.DRAFTING
    section.save(update_fields=["instructions", "data_sources", "status"])

    report_snapshot = compose_report_markdown(session)
    fetched_sources = gather_data_sources(data_sources)
    final_section_flag = is_final_section(section)

    try:
        content = llm.draft_section(
            topic=session.topic,
            chapter_title=section.chapter.title,
            section_title=section.title,
            outline_summary=section.chapter.summary,
            section_goals=section.goals,
            instructions=instructions,
            data_sources=data_sources,
            report_so_far=report_snapshot,
            fetched_sources=fetched_sources,
            is_final_section=final_section_flag,
        )
    except llm.LLMConfigurationError as err:
        section.status = Section.Status.WAITING_INPUT
        section.save(update_fields=["status"])
        return _json_error(str(err), status=500)
    except Exception as err:  # pragma: no cover - depends on external service
        section.status = Section.Status.WAITING_INPUT
        section.save(update_fields=["status"])
        return _json_error(f"Section drafting failed: {err}", status=502)

    section.content = content.strip()
    section.status = Section.Status.COMPLETE
    section.save(update_fields=["content", "status"])

    _advance_to_next_section(session)

    payload = _serialize_session(session)
    if fetched_sources:
        payload["source_feedback"] = fetched_sources
    return JsonResponse(payload)


@require_http_methods(["PATCH"])
def update_section(request: HttpRequest, session_id: int, section_id: int) -> JsonResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    section = _find_section(session, section_id)

    try:
        payload = _parse_json(request)
    except ValueError as err:
        return _json_error(str(err), status=400)

    content = payload.get("content")
    if content is None:
        return _json_error("content is required to update a section", status=400)

    section.content = str(content).strip()
    section.status = Section.Status.COMPLETE
    section.save(update_fields=["content", "status"])

    return JsonResponse(_serialize_session(session))


@require_GET
def export_docx(request: HttpRequest, session_id: int) -> HttpResponse:
    session = get_object_or_404(ReportSession, id=session_id)
    document = Document()

    document.add_heading(session.topic, level=1)
    if session.description:
        for block in session.description.strip().split("\n\n"):
            if block.strip():
                document.add_paragraph(block.strip())

    chapters = (
        session.chapters.prefetch_related("sections")
        .order_by("order", "id")
    )
    for chapter in chapters:
        document.add_heading(chapter.title, level=2)
        if chapter.summary:
            document.add_paragraph(chapter.summary.strip())
        for section in chapter.sections.all():
            document.add_heading(section.title, level=3)
            content = (section.content or "").strip()
            if content:
                for block in content.split("\n\n"):
                    if block.strip():
                        document.add_paragraph(block.strip())
            else:
                document.add_paragraph("[Pending draft]")

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    filename = slugify(session.topic) or f"report-{session.id}"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename=\"{filename}.docx\"'
    return response
