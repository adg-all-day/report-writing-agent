# Report Writing Agent (Django)

An end-to-end web application that guides users through generating a professional report using an outline-first workflow and AI-assisted drafting. Built with Django on the backend and vanilla HTML/JS on the frontend.

## Features

- **Outline generation** – create a structured chapter/section outline from a topic + description via OpenAI (or deterministic fallback).
- **Interactive outline editing** – tweak chapters and sections through a friendly form-driven interface (no JSON editing required).
- **Context-aware drafting** – every section draft reads the full report to date, folds in user instructions, references earlier chapters when asked, and pulls snippets from any links/files you provide.
- **Guided drafting loop** – walk section-by-section, capture user instructions and data sources, then draft the prose with an LLM.
- **Progress tracking** – see which sections are pending, in progress, or complete.
- **Compiled report view** – review the generated markdown as it’s created and copy the full report to the clipboard.
- **Iterative edits** – open any section to manually tweak the prose or ask the AI to regenerate with refined directions and fresh sources.
- **Docx export** – download the report as a Word document once you’re satisfied.

## Getting Started

1. **Create and activate a virtual environment**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**

   Create a `.env` file (or export variables) with:

   ```bash
   export OPENAI_API_KEY=sk-...
   # Optional overrides:
   # export OUTLINE_MODEL=gpt-4o-mini
   # export SECTION_MODEL=gpt-4o-mini
   # Demo mode without an LLM (deterministic placeholder output)
   # export USE_FAKE_LLM=1
   ```

   When `OPENAI_API_KEY` is not provided, the app automatically falls back to a deterministic outline + draft generator so you can test the full workflow offline.

4. **Apply migrations**

   ```bash
   python manage.py migrate
   ```

5. **Run the development server**

   ```bash
   python manage.py runserver
   ```

6. **Open the UI**

   Visit <http://127.0.0.1:8000/>. Provide a topic/description, iterate on the outline, and walk through the drafting prompts.

## Key Files

- `manage.py` – Django management entrypoint.
- `dganjo_reporter/settings.py` – project configuration, installed apps, middleware.
- `reporting/models.py` – persistent schema for sessions, chapters, and sections.
- `reporting/services.py` – helpers for composing report context and retrieving linked/source material.
- `reporting/views.py` – JSON API for outline creation, editing, drafting, exporting, and reporting.
- `reporting/llm.py` – OpenAI integration + deterministic fallback generator with report memory.
- `templates/reporting/index.html` – single-page HTML shell.
- `static/reporting/js/app.js` – client-side workflow logic.
- `static/reporting/css/styles.css` – UI styling.

## API Overview

Endpoints are namespaced under `/api` and expect/return JSON.

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/sessions/` | Create a new report session and auto-generate an outline. |
| `GET` | `/api/sessions/<id>/` | Fetch session status, outline, and progress. |
| `PUT` | `/api/sessions/<id>/outline/` | Replace the outline with edits captured in the UI. |
| `POST` | `/api/sessions/<id>/start/` | Approve the outline and move into drafting. |
| `POST` | `/api/sessions/<id>/sections/<section_id>/draft/` | Provide instructions/sources and draft a section. |
| `PATCH` | `/api/sessions/<id>/sections/<section_id>/` | Save manual edits to a section’s content. |
| `GET` | `/api/sessions/<id>/export/docx/` | Download the compiled report as a Word document. |

## Development Notes

- CSRF tokens are handled automatically via cookies when using Django’s dev server.
- Generated section content is rendered safely with basic HTML escaping; plug in your preferred markdown renderer if richer formatting is needed.
- Link fetching relies on simple HTTP GETs; environments without outbound network will log errors and continue drafting with whatever content is available.
- Extend `reporting/llm.py` to plug in alternative providers (Anthropic, Azure OpenAI, etc.) by swapping `_call_openai_chat`.

## Next Ideas

- Upload and embed local documents as data sources (chunking + retrieval).
- Add authentication and a dashboard of prior reports.
- Persist draft history and allow regenerating specific sections.
- Export to PDF/Docx with a templating engine.
