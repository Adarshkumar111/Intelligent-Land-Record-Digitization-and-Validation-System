from django.db import models

from documents.models import ExtractedRecord


class ValidationResult(models.Model):
    """Field-level rule-based validation result for an ExtractedRecord."""

    class ResultStatus(models.TextChoices):
        VALID = 'VALID', 'Valid'
        MISSING = 'MISSING', 'Missing'
        INVALID = 'INVALID', 'Invalid'
        REVIEW_REQUIRED = 'REVIEW_REQUIRED', 'Review Required'
        POSSIBLE_DUPLICATE = 'POSSIBLE_DUPLICATE', 'Possible Duplicate'

    record = models.ForeignKey(
        ExtractedRecord,
        on_delete=models.CASCADE,
        related_name='validation_results',
    )
    field_name = models.CharField(max_length=64)
    rule_code = models.CharField(max_length=64)
    result_status = models.CharField(
        max_length=24,
        choices=ResultStatus.choices,
    )
    message = models.TextField()
    checked_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        indexes = [
            models.Index(fields=['record', 'result_status']),
        ]

    def __str__(self) -> str:
        return f'{self.record.document.document_code} | {self.field_name}: {self.result_status}'
