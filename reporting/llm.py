from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Sequence

import requests

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
USE_FAKE_LLM = os.environ.get("USE_FAKE_LLM", "").lower() in {"1", "true", "yes"}
DEFAULT_OUTLINE_MODEL = os.environ.get("OUTLINE_MODEL", "gpt-4o-mini")
DEFAULT_SECTION_MODEL = os.environ.get("SECTION_MODEL", "gpt-4o-mini")
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")


class LLMConfigurationError(RuntimeError):
    """Raised when an LLM call cannot be executed because of configuration issues."""


def _call_openai_chat(
    *,
    messages: Sequence[Dict[str, str]],
    model: str,
    temperature: float = 0.3,
    response_format: Dict[str, Any] | None = None,
) -> str:
    if not OPENAI_API_KEY:
        raise LLMConfigurationError(
            "OPENAI_API_KEY environment variable is required to generate content."
        )

    payload: Dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "temperature": temperature,
    }
    if response_format:
        payload["response_format"] = response_format

    response = requests.post(
        f"{OPENAI_BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        timeout=60,
        data=json.dumps(payload),
    )
    response.raise_for_status()
    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:  # pragma: no cover - defensive
        raise RuntimeError("Unexpected response from language model") from exc


def generate_outline(topic: str, description: str) -> Dict[str, Any]:
    """Produce a structured outline for the report."""
    if USE_FAKE_LLM or not OPENAI_API_KEY:
        return _fallback_outline(topic, description)

    system_prompt = (
        "You are a meticulous report planning assistant. Generate concise, logical "
        "chapters with clearly scoped sections. Return valid JSON in the expected schema."
    )
    user_prompt = (
        "Create a hierarchical outline for a long-form report. "
        "Respond as strict JSON using this schema:\n"
        "{\n"
        '  "chapters": [\n'
        "    {\n"
        '      "title": "Chapter title",\n'
        '      "summary": "Optional overview sentence",\n'
        '      "sections": [\n'
        "        {\n"
        '          "title": "Section title",\n'
        '          "goals": "Bulleted description of what the section should cover"\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Topic: {topic}\n\n"
        f"Description: {description}\n"
        "Ensure the JSON is parsable and double-quoted."
    )

    response = _call_openai_chat(
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        model=DEFAULT_OUTLINE_MODEL,
        response_format={"type": "json_object"},
    )
    try:
        payload = json.loads(response)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Could not parse outline JSON from model") from exc

    if "chapters" not in payload or not isinstance(payload["chapters"], list):
        raise RuntimeError("Model response missing 'chapters' key")

    return payload


def draft_section(
    *,
    topic: str,
    chapter_title: str,
    section_title: str,
    outline_summary: str,
    section_goals: str,
    instructions: str,
    data_sources: List[str] | None = None,
    report_so_far: str = "",
    fetched_sources: List[Dict[str, str]] | None = None,
    is_final_section: bool = False,
) -> str:
    """Generate prose for a single section."""
    if USE_FAKE_LLM or not OPENAI_API_KEY:
        return _fallback_section(
            topic=topic,
            chapter_title=chapter_title,
            section_title=section_title,
            outline_summary=outline_summary,
            section_goals=section_goals,
            instructions=instructions,
            data_sources=data_sources or [],
            report_so_far=report_so_far,
            fetched_sources=fetched_sources or [],
            is_final_section=is_final_section,
        )

    system_prompt = (
        "You are an expert report writing assistant. Compose well-structured, "
        "fact-based sections that read cohesively with the provided outline. "
        "Use the full report context and supplied research snippets to maintain continuity. "
        "Do not generate standalone section summaries or conclusions unless specifically asked for a final wrap-up."
    )
    formatted_sources = _format_sources_for_prompt(fetched_sources or [])
    report_context = report_so_far or "No previous sections drafted yet."
    if is_final_section:
        closing_instruction = (
            "This is the concluding section of the final chapter. Provide a succinct synthesis of the overall report and leave the reader with a decisive takeaway."
        )
    else:
        closing_instruction = (
            "Do not include a section-level summary paragraph or closing sentence. End once the section goals are fully developed."
        )
    user_prompt = (
        f"Topic: {topic}\n"
        f"Chapter: {chapter_title}\n"
        f"Chapter overview: {outline_summary or 'N/A'}\n"
        f"Section: {section_title}\n"
        f"Section goals: {section_goals or 'N/A'}\n"
        f"Client instructions: {instructions or 'No additional instructions provided.'}\n\n"
        "Report so far (use this to reference earlier sections and maintain consistency):\n"
        f"{report_context}\n\n"
        "Research gathered from provided sources:\n"
        f"{formatted_sources}\n\n"
        "Write 3-6 paragraphs. Integrate relevant sources naturally, weaving in citations from the reference list where appropriate (use clear textual attributions like 'According to …'). "
        "Maintain continuity with prior sections and explicitly reference earlier chapters or sections when instructions ask for it, naming the chapter/section titles so the reader can follow. "
        "Preserve markdown headings that fit inside this section but do not introduce new chapters. "
        f"{closing_instruction}"
    )

    return _call_openai_chat(
        messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        model=DEFAULT_SECTION_MODEL,
        temperature=0.5,
    )


def _truncate_for_prompt(text: str, max_chars: int = 1800) -> str:
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}… (truncated)"


def _format_sources_for_prompt(fetched_sources: List[Dict[str, str]]) -> str:
    if not fetched_sources:
        return "No external sources supplied."
    lines: List[str] = []
    for index, item in enumerate(fetched_sources, start=1):
        source = item.get("source", f"source {index}")
        status = item.get("status", "ok")
        if status == "ok" and item.get("content"):
            excerpt = _truncate_for_prompt(item["content"])
            lines.append(f"{index}. {source}\n   Excerpt: {excerpt}")
        else:
            error = item.get("error", "Unavailable")
            lines.append(f"{index}. {source}\n   Error: {error}")
    return "\n".join(lines)


def _fallback_outline(topic: str, description: str) -> Dict[str, Any]:
    """Generate a simple deterministic outline when LLM credentials are unavailable."""
    description_snippet = description[:120] + ("..." if len(description) > 120 else "")
    return {
        "chapters": [
            {
                "title": "Introduction",
                "summary": "Frame the report goals and summarize the current landscape.",
                "sections": [
                    {
                        "title": "Background and Context",
                        "goals": f"Summarize why {topic.lower()} matters and key background themes. {description_snippet}",
                    },
                    {
                        "title": "Scope of the Report",
                        "goals": "Clarify objectives, stakeholders, and deliverables.",
                    },
                ],
            },
            {
                "title": "Core Analysis",
                "summary": "Provide data-driven insights tied to the central topic.",
                "sections": [
                    {
                        "title": "Key Drivers and Trends",
                        "goals": "Highlight quantitative and qualitative signals shaping the topic.",
                    },
                    {
                        "title": "Opportunities and Risks",
                        "goals": "Assess upside, downside, and mitigation recommendations.",
                    },
                ],
            },
            {
                "title": "Recommendations",
                "summary": "Translate findings into actionable guidance.",
                "sections": [
                    {
                        "title": "Strategic Recommendations",
                        "goals": "Deliver prioritized actions for stakeholders.",
                    },
                    {
                        "title": "Implementation Roadmap",
                        "goals": "Lay out timelines, ownership, and success metrics.",
                    },
                ],
            },
        ]
    }


def _fallback_section(
    *,
    topic: str,
    chapter_title: str,
    section_title: str,
    outline_summary: str,
    section_goals: str,
    instructions: str,
    data_sources: List[str],
    report_so_far: str,
    fetched_sources: List[Dict[str, str]],
    is_final_section: bool,
) -> str:
    """Produce a templated section when an LLM is not available."""
    intro = (
        f"### {section_title}\n\n"
        f"This section of the {chapter_title.lower()} chapter explores key themes within {topic.lower()}. "
        f"{outline_summary or ''}".strip()
    )
    goals_text = section_goals or "The outline did not specify explicit goals, so this draft covers the fundamentals."
    instruction_text = instructions or "No additional client instructions were provided."
    if fetched_sources:
        source_lines = []
        for item in fetched_sources:
            if item.get("status") == "ok" and item.get("content"):
                source_lines.append(f"- {item['source']}: {item['content'][:200]}…")
            else:
                source_lines.append(
                    f"- {item.get('source', 'source')}: unavailable ({item.get('error', 'unknown issue')})"
                )
        sources_text = "\n".join(source_lines)
    else:
        sources_text = "No external data sources were supplied."

    continuity_note = (
        "Summary of report so far:\n"
        f"{_truncate_for_prompt(report_so_far, 700)}\n"
        if report_so_far
        else "No prior sections drafted yet."
    )

    if is_final_section:
        closing = (
            "This concluding section synthesizes the report's findings and leaves the reader with a decisive perspective on the topic."
        )
    else:
        closing = (
            "Avoid wrapping with a summary paragraph; end after satisfying the outlined goals so the narrative can continue in later sections."
        )

    body = (
        f"{intro}\n\n"
        f"{continuity_note}\n\n"
        "When referencing earlier material, mention the specific chapter or section title so the reader can follow the thread.\n\n"
        f"**Section goals**\n\n{goals_text}\n\n"
        f"**Guidance from user**\n\n{instruction_text}\n\n"
        f"**Referenced material**\n\n{sources_text}\n\n"
        "#### Narrative\n\n"
        "1. Present relevant context that grounds the reader.\n"
        "2. Highlight pivotal insights, weaving in provided sources where possible.\n"
        "3. Close with a succinct takeaway that tees up the next section.\n\n"
        f"{closing}\n\n"
        "_This draft was generated in fallback mode. Provide an API key for richer, model-written prose._"
    )
    return body
