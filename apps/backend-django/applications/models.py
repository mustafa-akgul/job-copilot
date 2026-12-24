"""Same table as `ApplicationRow` in the FastAPI backend, column for column."""

from __future__ import annotations

import uuid

from django.db import models
from django.utils import timezone


def new_id() -> str:
    return str(uuid.uuid4())


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = "applied"
        SCREENING = "screening"
        INTERVIEW = "interview"
        OFFER = "offer"
        REJECTED = "rejected"
        WITHDRAWN = "withdrawn"

    id = models.CharField(primary_key=True, max_length=36, default=new_id, editable=False)
    user_id = models.CharField(max_length=64, db_index=True)
    company = models.CharField(max_length=200)
    role = models.CharField(max_length=200)
    url = models.CharField(max_length=2000, null=True)
    status = models.CharField(max_length=32, choices=Status, default=Status.APPLIED)
    filled_at = models.DateTimeField(default=timezone.now)
    notes = models.CharField(max_length=2000, null=True)

    class Meta:
        db_table = "applications"
        ordering = ["-filled_at"]

    def __str__(self) -> str:
        return f"{self.company}: {self.role} ({self.status})"
