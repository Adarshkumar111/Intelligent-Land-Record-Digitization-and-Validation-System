import os
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def safe_document_upload_path(instance, filename):
    """Generate a safe UUID-based storage path for uploaded documents."""
    ext = os.path.splitext(filename)[1].lower()
    date_prefix = timezone.now().strftime('%Y/%m/%d')
    return f'documents/{date_prefix}/{uuid.uuid4().hex}{ext}'


def generate_document_code():
    """Generate a unique human-readable document reference code."""
    date_str = timezone.now().strftime('%Y%m%d')
    short_uid = uuid.uuid4().hex[:6].upper()
    return f'LRD-{date_str}-{short_uid}'


class LandDocument(models.Model):
    """Uploaded sample land-record document and its processing lifecycle."""

    class Category(models.TextChoices):
        JAMABANDI = 'JAMABANDI', 'Jamabandi'
        KHASRA = 'KHASRA', 'Khasra'
        KHATAUNI = 'KHATAUNI', 'Khatauni'
        OTHER = 'OTHER', 'Other Land Records'

    class Status(models.TextChoices):
        UPLOADED = 'UPLOADED', 'Uploaded'
        PROCESSING = 'PROCESSING', 'Processing'
        EXTRACTED = 'EXTRACTED', 'Extracted'
        VALIDATION_COMPLETED = 'VALIDATION_COMPLETED', 'Validation Completed'
        PENDING_REVIEW = 'PENDING_REVIEW', 'Pending Review'
        VERIFIED = 'VERIFIED', 'Verified'
        REJECTED = 'REJECTED', 'Rejected'
        OCR_FAILED = 'OCR_FAILED', 'OCR Failed'
        NEEDS_REVIEW = 'NEEDS_REVIEW', 'Needs Review'

    class OcrLanguage(models.TextChoices):
        ENG = 'eng', 'English (eng)'
        HIN = 'hin', 'Hindi (hin)'
        ENG_HIN = 'eng+hin', 'English + Hindi (eng+hin)'

    document_code = models.CharField(
        max_length=32,
        unique=True,
        default=generate_document_code,
        editable=False,
    )
    title = models.CharField(max_length=200, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='land_documents',
    )
    original_file = models.FileField(upload_to=safe_document_upload_path)
    original_filename = models.CharField(max_length=255, blank=True)
    file_type = models.CharField(max_length=16, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.KHASRA,
    )
    description = models.TextField(blank=True)
    ocr_language = models.CharField(
        max_length=20,
        choices=OcrLanguage.choices,
        default=OcrLanguage.ENG,
        blank=True,
    )
    upload_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    ocr_processed_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.UPLOADED,
    )
    ocr_error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-upload_date']
        indexes = [
            models.Index(fields=['document_code']),
            models.Index(fields=['status']),
            models.Index(fields=['upload_date']),
        ]

    def __str__(self) -> str:
        return f'{self.document_code} ({self.get_category_display()})'

    @property
    def is_image(self) -> bool:
        return self.file_type.upper() in ('JPG', 'JPEG', 'PNG')

    @property
    def is_pdf(self) -> bool:
        return self.file_type.upper() == 'PDF'

    @property
    def display_name(self) -> str:
        return self.title or self.original_filename or self.document_code

    @property
    def document_type(self) -> str:
        return self.file_type

    @property
    def processing_status(self) -> str:
        return self.status

    @property
    def created_at(self):
        return self.upload_date


class ExtractedRecord(models.Model):
    """Structured land-record fields and raw OCR text extracted from a document."""

    document = models.OneToOneField(
        LandDocument,
        on_delete=models.CASCADE,
        related_name='extracted_record',
    )
    owner_name = models.CharField(max_length=255, blank=True)
    khasra_number = models.CharField(max_length=100, blank=True)
    khata_number = models.CharField(max_length=100, blank=True)
    village = models.CharField(max_length=150, blank=True)
    district = models.CharField(max_length=150, blank=True)
    state = models.CharField(max_length=150, blank=True)
    area = models.CharField(max_length=50, blank=True)
    area_unit = models.CharField(max_length=50, blank=True, default='')
    record_date = models.CharField(max_length=50, blank=True)
    mobile_number = models.CharField(max_length=20, blank=True)
    raw_ocr_text = models.TextField(blank=True)
    fields_requiring_review = models.JSONField(default=list, blank=True)
    last_edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='edited_extracted_records',
        blank=True,
        null=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['village', 'khasra_number']),
        ]

    def __str__(self) -> str:
        return f'Record for {self.document.document_code}'
