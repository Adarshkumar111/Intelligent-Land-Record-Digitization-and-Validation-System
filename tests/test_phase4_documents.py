import io
import os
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
    Image.new('RGB', (40, 40), color='white').save(buf, format='PNG')
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class Phase4DocumentManagementTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user1 = User.objects.create_user(
            username='owner1', email='o1@example.com', password='Password123!', role=User.Role.USER
        )
        self.user2 = User.objects.create_user(
            username='other2', email='o2@example.com', password='Password123!', role=User.Role.USER
        )
        self.admin = User.objects.create_user(
            username='admin4', email='a4@example.com', password='Password123!', role=User.Role.ADMIN
        )

    def test_upload_with_title_description_and_safe_filename(self):
        self.client.force_login(self.user1)
        upload = SimpleUploadedFile('../../evil_name.png', _make_png_bytes(), content_type='image/png')
        resp = self.client.post(
            reverse('documents:upload'),
            {
                'title': 'Khasra 101 Record',
                'category': 'KHASRA',
                'original_file': upload,
                'description': 'Sample scanned Khasra document',
            },
        )
        self.assertEqual(resp.status_code, 302)
        doc = LandDocument.objects.first()
        self.assertEqual(doc.title, 'Khasra 101 Record')
        self.assertEqual(doc.description, 'Sample scanned Khasra document')
        # Stored filename must not use user-supplied path traversal
        self.assertNotIn('evil_name', os.path.basename(doc.original_file.name))

    def test_reject_executable_and_oversized_file(self):
        self.client.force_login(self.user1)
        exe_file = SimpleUploadedFile('script.bat', b'@echo off', content_type='text/plain')
        resp_exe = self.client.post(
            reverse('documents:upload'),
            {'title': 'Bad', 'category': 'OTHER', 'original_file': exe_file},
        )
        self.assertEqual(resp_exe.status_code, 200)
        self.assertEqual(LandDocument.objects.count(), 0)

        with override_settings(MAX_UPLOAD_SIZE_BYTES=10, MAX_UPLOAD_SIZE_MB=1):
            big_file = SimpleUploadedFile('big.png', _make_png_bytes(), content_type='image/png')
            resp_big = self.client.post(
                reverse('documents:upload'),
                {'title': 'TooBig', 'category': 'OTHER', 'original_file': big_file},
            )
            self.assertEqual(resp_big.status_code, 200)
            self.assertEqual(LandDocument.objects.count(), 0)

    def test_private_file_and_detail_permissions(self):
        doc = LandDocument.objects.create(
            uploaded_by=self.user1,
            title='Private Doc',
            original_file=SimpleUploadedFile('priv.png', _make_png_bytes(), content_type='image/png'),
            original_filename='priv.png',
            file_type='PNG',
        )

        # Other normal user gets 403 on detail, file, and delete
        self.client.force_login(self.user2)
        self.assertEqual(self.client.get(reverse('documents:detail', args=[doc.document_code])).status_code, 403)
        self.assertEqual(self.client.get(reverse('documents:file', args=[doc.document_code])).status_code, 403)
        self.assertEqual(self.client.post(reverse('documents:delete', args=[doc.document_code])).status_code, 403)

        # Owner can access file & detail
        self.client.force_login(self.user1)
        self.assertEqual(self.client.get(reverse('documents:detail', args=[doc.document_code])).status_code, 200)
        file_resp = self.client.get(reverse('documents:file', args=[doc.document_code]))
        self.assertEqual(file_resp.status_code, 200)
        file_resp.close()

        # Admin can access all
        self.client.force_login(self.admin)
        admin_file_resp = self.client.get(reverse('documents:file', args=[doc.document_code]))
        self.assertEqual(admin_file_resp.status_code, 200)
        admin_file_resp.close()

    def test_delete_document_permission_and_cleanup(self):
        doc = LandDocument.objects.create(
            uploaded_by=self.user1,
            title='Deletable',
            original_file=SimpleUploadedFile('del.png', _make_png_bytes(), content_type='image/png'),
            original_filename='del.png',
            file_type='PNG',
            status=LandDocument.Status.PENDING_REVIEW,
        )
        self.client.force_login(self.user1)
        resp = self.client.post(reverse('documents:delete', args=[doc.document_code]))
        self.assertRedirects(resp, reverse('documents:list'))
        self.assertEqual(LandDocument.objects.count(), 0)
