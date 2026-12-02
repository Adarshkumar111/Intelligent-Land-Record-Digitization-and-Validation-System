import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from documents.models import LandDocument

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def _make_png_bytes():
    buf = io.BytesIO()
    img = Image.new('RGB', (100, 50), color='white')
    img.save(buf, format='PNG')
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DocumentWorkflowTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.normal_user = User.objects.create_user(
            username='normaluser', password='Password123!', role=User.Role.USER
        )
        self.admin_user = User.objects.create_user(
            username='verifier', password='Password123!', role=User.Role.ADMIN
        )

    def test_upload_valid_png_creates_document(self):
        """TC-01: Upload a valid image file -> document reference created."""
        self.client.force_login(self.normal_user)
        upload = SimpleUploadedFile('record.png', _make_png_bytes(), content_type='image/png')
        response = self.client.post(
            reverse('documents:upload'),
            {'original_file': upload, 'category': 'KHASRA', 'ocr_language': 'eng'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(LandDocument.objects.count(), 1)
        doc = LandDocument.objects.first()
        self.assertTrue(doc.document_code.startswith('LRD-'))

    def test_upload_unsupported_file_rejected(self):
        """TC-02: Unsupported file type is rejected."""
        self.client.force_login(self.normal_user)
        bad_file = SimpleUploadedFile('malware.exe', b'MZ...', content_type='application/octet-stream')
        response = self.client.post(
            reverse('documents:upload'),
            {'original_file': bad_file, 'category': 'KHASRA', 'ocr_language': 'eng'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(LandDocument.objects.count(), 0)

    def test_normal_user_denied_admin_queue(self):
        """TC-11: Normal user attempting to open Admin-only page gets 403."""
        self.client.force_login(self.normal_user)
        response = self.client.get(reverse('verification:queue'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_verify_document_and_export_csv(self):
        """TC-12 & TC-13: Admin verifies a record and exports filtered CSV."""
        doc = LandDocument.objects.create(
            uploaded_by=self.normal_user,
            original_file=SimpleUploadedFile('r.png', _make_png_bytes(), content_type='image/png'),
            original_filename='r.png',
            file_type='PNG',
        )
        self.client.force_login(self.admin_user)
        response = self.client.post(
            reverse('verification:review', args=[doc.document_code]),
            {
                'action': 'submit_decision',
                'owner_name': 'Mohan Lal',
                'khasra_number': '12',
                'khata_number': '3',
                'village': 'Bela',
                'district': 'Patna',
                'state': 'Bihar',
                'area': '1.2',
                'area_unit': 'Acre',
                'record_date': '2026-02-01',
                'decision': 'VERIFIED',
                'comments': 'Verified against scan',
            },
        )
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.status, LandDocument.Status.VERIFIED)

        csv_resp = self.client.get(reverse('reports:export_csv') + '?status=VERIFIED')
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(doc.document_code.encode(), csv_resp.content)
