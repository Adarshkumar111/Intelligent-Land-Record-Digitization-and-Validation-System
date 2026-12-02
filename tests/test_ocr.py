from unittest.mock import patch

from django.test import TestCase

from ocr_engine.services import parse_land_record_fields, run_ocr_on_document


class OcrEngineTest(TestCase):
    def test_parse_land_record_fields_extracts_known_labels(self):
        sample_text = (
            "Owner Name: Sita Devi\n"
            "Khasra No: 120/4\n"
            "Khata Number: 19\n"
            "Village: Madhavpur\n"
            "District: Varanasi\n"
            "State: Uttar Pradesh\n"
            "Land Area: 1.75 Hectares\n"
            "Record Date: 2026-05-10\n"
            "Mobile: 9812345678\n"
        )
        parsed = parse_land_record_fields(sample_text)
        self.assertEqual(parsed['owner_name'], 'Sita Devi')
        self.assertEqual(parsed['khasra_number'], '120/4')
        self.assertEqual(parsed['khata_number'], '19')
        self.assertEqual(parsed['village'], 'Madhavpur')
        self.assertEqual(parsed['district'], 'Varanasi')
        self.assertEqual(parsed['state'], 'Uttar Pradesh')
        self.assertEqual(parsed['area'], '1.75')
        self.assertEqual(parsed['area_unit'], 'Hectares')
        self.assertEqual(parsed['record_date'], '2026-05-10')
        self.assertEqual(parsed['mobile_number'], '9812345678')

    @patch('ocr_engine.services.pytesseract.image_to_string', return_value='   ')
    @patch('ocr_engine.services.Image.open')
    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_blank_ocr_output_returns_failure(self, _mock_exists, mock_open, _mock_ocr):
        """TC-06: Blank or unreadable image returns failure without crashing."""
        from PIL import Image
        mock_open.return_value.__enter__.return_value = Image.new('RGB', (50, 50), 'white')
        result = run_ocr_on_document('dummy.png', language='eng')
        self.assertFalse(result.success)
        self.assertIn('No readable text', result.error_message)
