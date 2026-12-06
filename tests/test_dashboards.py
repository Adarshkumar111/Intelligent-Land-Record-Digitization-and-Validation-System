import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from documents.models import ExtractedRecord, LandDocument
from validation.models import ValidationResult

User = get_user_model()


def _img_file(name='doc.png'):
    buf = io.BytesIO()
    Image.new('RGB', (20, 20), 'white').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class DashboardScopingAndStatsTest(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username='user_a', email='a@example.com', password='Password123!', role=User.Role.USER
        )
        self.user_b = User.objects.create_user(
            username='user_b', email='b@example.com', password='Password123!', role=User.Role.USER
        )
        self.admin = User.objects.create_user(
            username='admin_d', email='ad@example.com', password='Password123!', role=User.Role.ADMIN
        )

        # User A: 1 Verified, 1 Pending
        self.doc_a1 = LandDocument.objects.create(
            uploaded_by=self.user_a, original_file=_img_file('a1.png'),
            original_filename='a1.png', file_type='PNG', status=LandDocument.Status.VERIFIED,
        )
        self.doc_a2 = LandDocument.objects.create(
            uploaded_by=self.user_a, original_file=_img_file('a2.png'),
            original_filename='a2.png', file_type='PNG', status=LandDocument.Status.PENDING_REVIEW,
        )

        # User B: 1 Rejected with validation error
        self.doc_b1 = LandDocument.objects.create(
            uploaded_by=self.user_b, original_file=_img_file('b1.png'),
            original_filename='b1.png', file_type='PNG', status=LandDocument.Status.REJECTED,
        )
        rec_b1 = ExtractedRecord.objects.create(document=self.doc_b1, owner_name='')
        ValidationResult.objects.create(
            record=rec_b1,
            field_name='owner_name',
            rule_code='OWNER_REQUIRED',
            result_status=ValidationResult.ResultStatus.MISSING,
            message='Owner Name is required.',
        )

    def test_user_dashboard_shows_only_own_stats_and_records(self):
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse('dashboard:user_dashboard'))
        self.assertEqual(resp.status_code, 200)
        stats = resp.context['stats']
        self.assertEqual(stats['total_uploaded'], 2)
        self.assertEqual(stats['ocr_completed'], 2)
        self.assertEqual(stats['pending'], 1)
        self.assertEqual(stats['verified'], 1)
        self.assertEqual(stats['rejected'], 0)
        chart_counts = dict(zip(
            resp.context['status_chart']['labels'],
            resp.context['status_chart']['data'],
        ))
        self.assertEqual(chart_counts['Verified'], 1)
        self.assertEqual(chart_counts['Pending Review'], 1)
        self.assertEqual(sum(resp.context['uploads_chart']['data']), 2)
        self.assertContains(resp, self.doc_a1.document_code)
        self.assertContains(resp, 'Upload Document')
        self.assertNotContains(resp, 'Admin Dashboard')
        self.assertNotContains(resp, self.doc_b1.document_code)

    def test_admin_dashboard_shows_system_wide_stats(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(resp.status_code, 200)
        stats = resp.context['stats']
        self.assertEqual(stats['total_users'], 3)
        self.assertEqual(stats['total_documents'], 3)
        self.assertEqual(stats['ocr_processed'], 3)
        self.assertEqual(stats['pending_verification'], 1)
        self.assertEqual(stats['verified'], 1)
        self.assertEqual(stats['rejected'], 1)
        self.assertEqual(stats['validation_error_records'], 1)
        self.assertEqual(sum(resp.context['status_chart']['data']), 3)
        self.assertEqual(sum(resp.context['category_chart']['data']), 3)
        self.assertEqual(sum(resp.context['uploads_chart']['data']), 3)
        self.assertContains(resp, 'Admin Dashboard')
        self.assertContains(resp, 'User Management')

    def test_normal_user_cannot_open_admin_dashboard(self):
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(resp.status_code, 403)
