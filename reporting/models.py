from __future__ import annotations

from django.db import models


class ReportSession(models.Model):
    """Top-level container for a report being authored."""

    class Status(models.TextChoices):
        OUTLINE_PENDING = "outline_pending", "Outline Pending"
        OUTLINE_REVIEW = "outline_review", "Outline Review"
        DRAFTING = "drafting", "Drafting"
        COMPLETE = "complete", "Complete"

    topic = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.OUTLINE_PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:  # pragma: no cover - admin display helper
        return f"{self.topic} ({self.get_status_display()})"


class Chapter(models.Model):
    """A chapter within a report."""

    session = models.ForeignKey(
        ReportSession,
        related_name="chapters",
        on_delete=models.CASCADE,
    )
    title = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)
    summary = models.TextField(blank=True)

    class Meta:
        ordering = ("order", "id")

    def __str__(self) -> str:  # pragma: no cover - admin display helper
        return f"{self.order}. {self.title}"


class Section(models.Model):
    """A section that belongs to a chapter."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        WAITING_INPUT = "waiting_input", "Waiting Input"
        DRAFTING = "drafting", "Drafting"
        COMPLETE = "complete", "Complete"

    chapter = models.ForeignKey(
        Chapter,
        related_name="sections",
        on_delete=models.CASCADE,
    )
    title = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)
    goals = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    data_sources = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.PENDING,
    )
    content = models.TextField(blank=True)

    class Meta:
        ordering = ("order", "id")

    def __str__(self) -> str:  # pragma: no cover - admin display helper
        return f"{self.order}. {self.title}"
