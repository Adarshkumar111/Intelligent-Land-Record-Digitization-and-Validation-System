import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from documents.models import ExtractedRecord, LandDocument

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def _make_png_bytes():
    buffer = io.BytesIO()
    Image.new('RGB', (40, 40), color='white').save(buffer, format='PNG')
    return buffer.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class StructuredRecordReviewTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(
            username='record-editor',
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
        )
        self.record = ExtractedRecord.objects.create(
            document=self.document,
            raw_ocr_text='Owner Name:\nUnrecognized line',
            fields_requiring_review=['owner_name', 'area_unit'],
        )
        self.client.force_login(self.user)

    def test_review_page_shows_document_text_and_manual_review_fields(self):
        response = self.client.get(
            reverse('documents:detail', args=[self.document.document_code])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Original Document')
        self.assertContains(response, 'Raw OCR Output')
        self.assertContains(response, 'Manual review')
        self.assertContains(response, 'Owner Name')
        self.assertContains(response, 'record-editor')

    def test_manual_correction_records_editor_and_clears_review_flags(self):
        response = self.client.post(
            reverse('documents:detail', args=[self.document.document_code]),
            {
                'owner_name': 'Sita Devi',
                'khasra_number': '42/1',
                'khata_number': '15',
                'village': 'Rampur',
                'district': 'Varanasi',
                'state': 'Uttar Pradesh',
                'area': '2.5',
                'area_unit': 'Hectare',
                'record_date': '2026-03-15',
                'mobile_number': '',
            },
        )

        self.assertRedirects(
            response,
            reverse('documents:detail', args=[self.document.document_code]),
        )
        self.record.refresh_from_db()
        self.assertEqual(self.record.owner_name, 'Sita Devi')
        self.assertEqual(self.record.last_edited_by, self.user)
        self.assertEqual(self.record.fields_requiring_review, [])
        self.assertIsNotNone(self.record.updated_at)

    def test_admin_correction_records_admin_as_last_editor(self):
        admin = User.objects.create_user(
            username='record-admin',
            password='Password123!',
            role=User.Role.ADMIN,
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse('verification:review', args=[self.document.document_code]),
            {
                'action': 'save_fields',
                'owner_name': 'Corrected Owner',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.record.refresh_from_db()
        self.assertEqual(self.record.owner_name, 'Corrected Owner')
        self.assertEqual(self.record.last_edited_by, admin)
