from __future__ import annotations

from django.urls import path

from . import views

app_name = "reporting"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/sessions/", views.create_session, name="create_session"),
    path("api/sessions/<int:session_id>/", views.get_session, name="get_session"),
    path("api/sessions/<int:session_id>/outline/", views.update_outline, name="update_outline"),
    path("api/sessions/<int:session_id>/start/", views.start_drafting, name="start_drafting"),
    path(
        "api/sessions/<int:session_id>/sections/<int:section_id>/draft/",
        views.draft_section,
        name="draft_section",
    ),
    path(
        "api/sessions/<int:session_id>/sections/<int:section_id>/",
        views.update_section,
        name="update_section",
    ),
    path(
        "api/sessions/<int:session_id>/export/docx/",
        views.export_docx,
        name="export_docx",
    ),
]
