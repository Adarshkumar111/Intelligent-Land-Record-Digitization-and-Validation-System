import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
import pymupdf

from documents.models import ExtractedRecord, LandDocument

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


def _make_png_bytes():
    buffer = io.BytesIO()
    Image.new('RGB', (40, 40), color='white').save(buffer, format='PNG')
    return buffer.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ReportOcrGuardTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(
            username='report-owner',
            password='Password123!',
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
        self.client.force_login(self.user)

    def test_report_requires_ocr_or_structured_data(self):
        response = self.client.get(
            reverse('reports:document_pdf', args=[self.document.document_code]),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'has not been processed yet')
        self.assertEqual(response.redirect_chain[0][0], reverse(
            'documents:detail',
            args=[self.document.document_code],
        ))

    def test_unprocessed_document_links_to_ocr_instead_of_blank_report(self):
        response = self.client.get(reverse('reports:index'))

        self.assertContains(response, 'Process OCR')
        self.assertNotContains(response, 'PDF Report')

    def test_verified_record_without_ocr_does_not_offer_a_blank_report(self):
        self.document.status = LandDocument.Status.VERIFIED
        self.document.save(update_fields=['status'])

        response = self.client.get(reverse('reports:index'))

        self.assertContains(response, 'No OCR data')
        self.assertNotContains(response, 'PDF Report')

    def test_processed_record_pdf_contains_extracted_values(self):
        self.document.status = LandDocument.Status.EXTRACTED
        self.document.save(update_fields=['status'])
        ExtractedRecord.objects.create(
            document=self.document,
            owner_name='Ravi Kumar (Fictional)',
            khasra_number='145//12/2, 145//13/1',
            khata_number='KH-2048',
            village='Rattanpur (Demo)',
            district='Ludhiana',
            state='Punjab',
            area='3.750',
            area_unit='Acre',
            record_date='15/09/2026',
            mobile_number='9876543210',
            raw_ocr_text='Demo OCR text',
        )

        response = self.client.get(
            reverse('reports:document_pdf', args=[self.document.document_code])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        with pymupdf.open(stream=response.content, filetype='pdf') as report:
            report_text = '\n'.join(page.get_text() for page in report)
        self.assertIn('Ravi Kumar (Fictional)', report_text)
        self.assertIn('145//12/2, 145//13/1', report_text)
        self.assertIn('3.750 Acre', report_text)
