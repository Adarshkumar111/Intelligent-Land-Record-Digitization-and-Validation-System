import io
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from documents.models import ExtractedRecord, LandDocument
from ocr_engine.services import OcrExtractionResult
from verification.models import Verification

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def _make_png_bytes():
    buffer = io.BytesIO()
    Image.new('RGB', (40, 40), color='white').save(buffer, format='PNG')
    return buffer.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class Phase5OcrWorkflowTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(
            username='ocr-user',
            password='Password123!',
            role=User.Role.USER,
        )
        self.document = LandDocument.objects.create(
            uploaded_by=self.user,
            original_file=SimpleUploadedFile(
                'sample.png',
                _make_png_bytes(),
                content_type='image/png',
            ),
            original_filename='sample.png',
            file_type='PNG',
            ocr_language=LandDocument.OcrLanguage.HIN,
        )
        self.client.force_login(self.user)

    @patch(
        'documents.views.run_ocr_on_document',
        return_value=OcrExtractionResult(
            success=True,
            raw_text='Owner Name: Sita Devi',
            parsed_fields={'owner_name': 'Sita Devi'},
        ),
    )
    def test_process_ocr_saves_text_language_timestamp_and_success_status(self, mock_ocr):
        response = self.client.post(
            reverse('documents:retry_ocr', args=[self.document.document_code])
        )

        self.assertRedirects(
            response,
            reverse('documents:detail', args=[self.document.document_code]),
        )
        self.document.refresh_from_db()
        record = ExtractedRecord.objects.get(document=self.document)
        self.assertEqual(self.document.status, LandDocument.Status.EXTRACTED)
        self.assertEqual(self.document.ocr_language, LandDocument.OcrLanguage.HIN)
        self.assertIsNotNone(self.document.ocr_processed_at)
        self.assertEqual(record.raw_ocr_text, 'Owner Name: Sita Devi')
        self.assertEqual(record.owner_name, 'Sita Devi')
        mock_ocr.assert_called_once_with(self.document.original_file.path, language='hin')

    @patch(
        'documents.views.run_ocr_on_document',
        return_value=OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='Hindi traineddata is unavailable.',
        ),
    )
    def test_failed_ocr_saves_attempt_time_and_can_be_retried(self, mock_ocr):
        self.client.post(reverse('documents:retry_ocr', args=[self.document.document_code]))

        self.document.refresh_from_db()
        self.assertEqual(self.document.status, LandDocument.Status.OCR_FAILED)
        self.assertIsNotNone(self.document.ocr_processed_at)
        self.assertEqual(self.document.ocr_error_message, 'Hindi traineddata is unavailable.')

        self.client.post(reverse('documents:retry_ocr', args=[self.document.document_code]))
        self.assertEqual(mock_ocr.call_count, 2)

    @patch('documents.views.run_ocr_on_document')
    def test_upload_processes_ocr_automatically(self, mock_ocr):
        mock_ocr.return_value = OcrExtractionResult(
            success=True,
            raw_text='Owner Name: Sita Devi',
            parsed_fields={},
        )
        response = self.client.post(
            reverse('documents:upload'),
            {
                'title': 'OCR Sample',
                'category': LandDocument.Category.KHASRA,
                'ocr_language': LandDocument.OcrLanguage.ENG,
                'original_file': SimpleUploadedFile(
                    'upload.png',
                    _make_png_bytes(),
                    content_type='image/png',
                ),
            },
        )

        self.assertEqual(response.status_code, 302)
        uploaded = LandDocument.objects.get(title='OCR Sample')
        self.assertEqual(uploaded.status, LandDocument.Status.EXTRACTED)
        self.assertIsNotNone(uploaded.ocr_processed_at)
        self.assertEqual(uploaded.extracted_record.owner_name, 'Sita Devi')
        mock_ocr.assert_called_once_with(uploaded.original_file.path, language='eng')

    @patch('documents.views.run_ocr_on_document')
    def test_successful_document_cannot_be_processed_again(self, mock_ocr):
        self.document.status = LandDocument.Status.EXTRACTED
        self.document.save(update_fields=['status'])

        self.client.post(reverse('documents:retry_ocr', args=[self.document.document_code]))

        mock_ocr.assert_not_called()

    @patch(
        'documents.views.run_ocr_on_document',
        return_value=OcrExtractionResult(
            success=True,
            raw_text='Owner Name: Sita Devi',
            parsed_fields={},
        ),
    )
    def test_only_verifier_can_reprocess_verified_document_and_history_is_kept(self, mock_ocr):
        self.document.status = LandDocument.Status.VERIFIED
        self.document.save(update_fields=['status'])
        record = ExtractedRecord.objects.create(document=self.document)
        verifier = User.objects.create_user(
            username='ocr-verifier',
            password='Password123!',
            role=User.Role.ADMIN,
        )
        Verification.objects.create(
            record=record,
            reviewed_by=verifier,
            decision=Verification.Decision.VERIFIED,
            comments='Previous internal review',
        )

        response = self.client.post(
            reverse('documents:retry_ocr', args=[self.document.document_code])
        )
        self.assertEqual(response.status_code, 403)
        mock_ocr.assert_not_called()

        self.client.force_login(verifier)
        response = self.client.post(
            reverse('documents:retry_ocr', args=[self.document.document_code])
        )

        self.assertRedirects(
            response,
            reverse('documents:detail', args=[self.document.document_code]),
        )
        self.document.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(self.document.status, LandDocument.Status.EXTRACTED)
        self.assertEqual(record.verifications.count(), 1)
        self.assertEqual(record.raw_ocr_text, 'Owner Name: Sita Devi')
