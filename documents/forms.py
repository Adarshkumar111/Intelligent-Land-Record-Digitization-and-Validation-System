import os

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from documents.models import ExtractedRecord, LandDocument
from ocr_engine.services import (
    get_fields_requiring_manual_review,
    get_ocr_language_choices,
)

FORBIDDEN_EXECUTABLE_EXTENSIONS = {
    '.exe', '.bat', '.cmd', '.sh', '.ps1', '.msi', '.dll', '.com',
    '.scr', '.vbs', '.js', '.jar', '.py', '.php', '.pl', '.rb',
}


class LandDocumentUploadForm(forms.ModelForm):
    """Upload form with title, category, file, description, and strict file validation."""

    class Meta:
        model = LandDocument
        fields = ('title', 'category', 'original_file', 'ocr_language', 'description')
        labels = {
            'title': 'Document Title',
            'category': 'Document Category',
            'original_file': 'Select File',
            'ocr_language': 'OCR Language',
            'description': 'Description',
        }
        widgets = {
            'title': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'e.g. Khasra Record 2026 - Rampur'}
            ),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'original_file': forms.ClearableFileInput(
                attrs={'class': 'form-control', 'accept': '.pdf,.jpg,.jpeg,.png'}
            ),
            'ocr_language': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Optional notes about this land record...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['ocr_language'].choices = get_ocr_language_choices()

    def clean_ocr_language(self):
        return self.cleaned_data.get('ocr_language') or LandDocument.OcrLanguage.ENG

    def clean_original_file(self):
        uploaded_file = self.cleaned_data.get('original_file')
        if not uploaded_file:
            raise ValidationError('Please select a document file to upload.')

        ext = os.path.splitext(uploaded_file.name)[1].lower()
        if ext in FORBIDDEN_EXECUTABLE_EXTENSIONS:
            raise ValidationError(
                f'Executable or script files ("{ext}") are strictly prohibited.'
            )

        allowed = getattr(
            settings, 'ALLOWED_DOCUMENT_EXTENSIONS', ['.pdf', '.jpg', '.jpeg', '.png']
        )
        if ext not in allowed:
            raise ValidationError(
                f'Unsupported file type "{ext}". Allowed types: {", ".join(allowed)}.'
            )

        max_bytes = getattr(settings, 'MAX_UPLOAD_SIZE_BYTES', 10 * 1024 * 1024)
        max_mb = getattr(settings, 'MAX_UPLOAD_SIZE_MB', 10)
        if uploaded_file.size > max_bytes:
            raise ValidationError(
                f'File size exceeds the maximum limit of {max_mb} MB.'
            )

        # Basic readability check without consuming the stream permanently
        pos = uploaded_file.tell()
        try:
            if ext == '.pdf':
                header = uploaded_file.read(5)
                if header != b'%PDF-':
                    raise ValidationError('The uploaded PDF file appears to be invalid or corrupted.')
            else:
                img = Image.open(uploaded_file)
                img.verify()
        except ValidationError:
            raise
        except (UnidentifiedImageError, Exception):
            raise ValidationError('The uploaded image file could not be read or is corrupted.')
        finally:
            uploaded_file.seek(pos)

        return uploaded_file


class ExtractedRecordForm(forms.ModelForm):
    """Form for reviewing and editing structured land-record fields."""

    def __init__(self, *args, editor=None, **kwargs):
        self.editor = editor
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        record = super().save(commit=False)
        if self.editor is not None:
            record.last_edited_by = self.editor
        record.fields_requiring_review = get_fields_requiring_manual_review(
            {field_name: getattr(record, field_name) for field_name in self.Meta.fields}
        )
        if commit:
            record.save()
            self.save_m2m()
        return record

    class Meta:
        model = ExtractedRecord
        fields = (
            'owner_name',
            'khasra_number',
            'khata_number',
            'village',
            'district',
            'state',
            'area',
            'area_unit',
            'record_date',
            'mobile_number',
        )
        widgets = {
            'owner_name': forms.TextInput(attrs={'class': 'form-control'}),
            'khasra_number': forms.TextInput(attrs={'class': 'form-control'}),
            'khata_number': forms.TextInput(attrs={'class': 'form-control'}),
            'village': forms.TextInput(attrs={'class': 'form-control'}),
            'district': forms.TextInput(attrs={'class': 'form-control'}),
            'state': forms.TextInput(attrs={'class': 'form-control'}),
            'area': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 2.50'}),
            'area_unit': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Hectare, Acre, Bigha'}),
            'record_date': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'YYYY-MM-DD or DD/MM/YYYY'}),
            'mobile_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional 10-digit mobile'}),
        }
