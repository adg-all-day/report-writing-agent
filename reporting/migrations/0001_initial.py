from __future__ import annotations

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="ReportSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("topic", models.CharField(max_length=255)),
                ("description", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("outline_pending", "Outline Pending"), ("outline_review", "Outline Review"), ("drafting", "Drafting"), ("complete", "Complete")], default="outline_pending", max_length=32)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="Chapter",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("order", models.PositiveIntegerField(default=0)),
                ("summary", models.TextField(blank=True)),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="chapters", to="reporting.reportsession")),
            ],
            options={
                "ordering": ("order", "id"),
            },
        ),
        migrations.CreateModel(
            name="Section",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("order", models.PositiveIntegerField(default=0)),
                ("goals", models.TextField(blank=True)),
                ("instructions", models.TextField(blank=True)),
                ("data_sources", models.JSONField(blank=True, default=list)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("waiting_input", "Waiting Input"), ("drafting", "Drafting"), ("complete", "Complete")], default="pending", max_length=32)),
                ("content", models.TextField(blank=True)),
                ("chapter", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sections", to="reporting.chapter")),
            ],
            options={
                "ordering": ("order", "id"),
            },
        ),
    ]
