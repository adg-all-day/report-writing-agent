from __future__ import annotations

from django.contrib import admin

from .models import Chapter, ReportSession, Section


@admin.register(ReportSession)
class ReportSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "topic", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at")
    search_fields = ("topic", "description")


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "title", "order")
    list_filter = ("session",)
    ordering = ("session", "order")


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("id", "chapter", "title", "order", "status")
    list_filter = ("chapter", "status")
    search_fields = ("title",)
    ordering = ("chapter", "order")
