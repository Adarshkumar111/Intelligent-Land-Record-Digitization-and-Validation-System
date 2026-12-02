from django.conf import settings
from django.db import models

from documents.models import ExtractedRecord


class Verification(models.Model):
    """Internal admin/verifier review decision for an extracted record."""

    class Decision(models.TextChoices):
        VERIFIED = 'VERIFIED', 'Verified'
        REJECTED = 'REJECTED', 'Rejected'
        NEEDS_REVIEW = 'NEEDS_REVIEW', 'Needs Review'

    record = models.ForeignKey(
        ExtractedRecord,
        on_delete=models.CASCADE,
        related_name='verifications',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='verifications',
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    comments = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-reviewed_at']

    def __str__(self) -> str:
        return f'{self.record.document.document_code} - {self.decision}'


class ActivityLog(models.Model):
    """Audit log of important user and administrative actions."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs',
    )
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=64)
    entity_id = models.CharField(max_length=64)
    timestamp = models.DateTimeField(auto_now_add=True)
    details = models.TextField(blank=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self) -> str:
        return f'{self.timestamp:%Y-%m-%d %H:%M} | {self.action} ({self.entity_type} #{self.entity_id})'
