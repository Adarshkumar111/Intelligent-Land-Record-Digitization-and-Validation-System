import os
import tempfile
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from PIL import Image
import pymupdf
import pytesseract

from ocr_engine.image_processing import preprocess_image_for_ocr
from ocr_engine.services import (
    get_fields_requiring_manual_review,
    get_ocr_language_choices,
    parse_land_record_fields,
    run_ocr_on_document,
)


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

    def test_hindi_sample_labels_extract_values_without_inventing_units(self):
        parsed = parse_land_record_fields(
            'मालिक का नाम: सीता देवी\n'
            'खसरा संख्या: १२/४\n'
            'खाता संख्या: ८\n'
            'ग्राम: रामपुर\n'
            'जिला: वाराणसी\n'
            'राज्य: उत्तर प्रदेश\n'
            'क्षेत्रफल: २.५\n'
            'दिनांक: 2026-03-15\n'
        )

        self.assertEqual(parsed['owner_name'], 'सीता देवी')
        self.assertEqual(parsed['khasra_number'], '१२/४')
        self.assertEqual(parsed['khata_number'], '८')
        self.assertEqual(parsed['village'], 'रामपुर')
        self.assertEqual(parsed['district'], 'वाराणसी')
        self.assertEqual(parsed['state'], 'उत्तर प्रदेश')
        self.assertEqual(parsed['area'], '२.५')
        self.assertEqual(parsed['area_unit'], '')
        self.assertEqual(parsed['record_date'], '2026-03-15')
        self.assertEqual(
            get_fields_requiring_manual_review(parsed),
            ['area_unit'],
        )

    @override_settings(
        LAND_RECORD_FIELD_PATTERNS={
            'owner_name': r'Landholder\s*:\s*(.+)',
        }
    )
    def test_document_specific_pattern_overrides_default_label(self):
        parsed = parse_land_record_fields('Landholder: Reena Devi')

        self.assertEqual(parsed['owner_name'], 'Reena Devi')

    @override_settings(
        LAND_RECORD_FIELD_PATTERNS={
            'KHASRA': {
                'owner_name': r'Bhumiswami\s*:\s*(.+)',
            },
        }
    )
    def test_category_template_uses_its_configured_label_pattern(self):
        parsed = parse_land_record_fields(
            'Bhumiswami: Meera Devi',
            document_category='KHASRA',
        )

        self.assertEqual(parsed['owner_name'], 'Meera Devi')

    def test_parser_matches_each_line_independently(self):
        parsed = parse_land_record_fields('Owner Name:\nSita Devi')

        self.assertEqual(parsed['owner_name'], 'Sita Devi')
        self.assertNotIn('owner_name', get_fields_requiring_manual_review(parsed))

    def test_parser_extracts_aligned_fields_and_multiple_khasra_values(self):
        sample_text = (
            'Record Date         15/09/2026                      Period           2021-2022\n'
            'State           Punjab                             District             Ludhiana\n'
            'Village              Rattanpur (Demo)\n'
            'Owner Name                 Ravi Kumar (Fictional)\n'
            'Khata Number              KH-2048\n'
            'Contact Number             9876543210 (Demo Number)\n'
            'Sr. No.     Khasra Number           Land Area          Area Unit         Land Use\n'
            '1             145//12/2              2.500             Acre                   Agricultural\n'
            '2             145//13/1              1.250             Acre                   Agricultural\n'
            'Total Land Area      3.750 Acre                   Number of Parcels    2\n'
        )

        parsed = parse_land_record_fields(sample_text, document_category='JAMABANDI')

        self.assertEqual(parsed['owner_name'], 'Ravi Kumar (Fictional)')
        self.assertEqual(parsed['khasra_number'], '145//12/2, 145//13/1')
        self.assertEqual(parsed['khata_number'], 'KH-2048')
        self.assertEqual(parsed['village'], 'Rattanpur (Demo)')
        self.assertEqual(parsed['district'], 'Ludhiana')
        self.assertEqual(parsed['state'], 'Punjab')
        self.assertEqual(parsed['area'], '3.750')
        self.assertEqual(parsed['area_unit'], 'Acre')
        self.assertEqual(parsed['record_date'], '15/09/2026')
        self.assertEqual(parsed['mobile_number'], '9876543210')
        self.assertEqual(get_fields_requiring_manual_review(parsed), [])

    def test_parser_reads_area_unit_from_a_separate_label(self):
        parsed = parse_land_record_fields('Area Unit: Acre')

        self.assertEqual(parsed['area_unit'], 'Acre')

    @patch('ocr_engine.services.pytesseract.image_to_string', return_value='   ')
    @patch('ocr_engine.services.Image.open')
    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_blank_ocr_output_returns_failure(self, _mock_exists, mock_open, _mock_ocr):
        """TC-06: Blank or unreadable image returns failure without crashing."""
        mock_open.return_value.__enter__.return_value = Image.new('RGB', (50, 50), 'white')
        with patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}):
            result = run_ocr_on_document('dummy.png', language='eng')
        self.assertFalse(result.success)
        self.assertIn('No readable text', result.error_message)

    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_hindi_requires_installed_language_data(self, _mock_exists):
        with patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}):
            result = run_ocr_on_document('record.png', language='hin')

        self.assertFalse(result.success)
        self.assertIn('hin.traineddata is not installed', result.error_message)

    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_missing_tesseract_returns_configuration_error(self, _mock_exists):
        with patch(
            'ocr_engine.services.pytesseract.get_tesseract_version',
            side_effect=pytesseract.TesseractNotFoundError(),
        ):
            result = run_ocr_on_document('record.png', language='eng')

        self.assertFalse(result.success)
        self.assertIn('Install Tesseract or configure TESSERACT_CMD', result.error_message)

    def test_corrupt_pdf_returns_readable_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            sample_path = os.path.join(temp_dir, 'corrupt.pdf')
            with open(sample_path, 'wb') as pdf_file:
                pdf_file.write(b'not a PDF')
            with patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}):
                result = run_ocr_on_document(sample_path, language='eng')

        self.assertFalse(result.success)
        self.assertIn('corrupt or could not be opened', result.error_message)

    @patch('ocr_engine.services.pytesseract.image_to_string', side_effect=['First page', 'Second page'])
    def test_pdf_pages_are_processed_in_order_with_separators(self, mock_ocr):
        with tempfile.TemporaryDirectory() as temp_dir:
            sample_path = os.path.join(temp_dir, 'record.pdf')
            pdf = pymupdf.open()
            pdf.new_page(width=144, height=72)
            pdf.new_page(width=144, height=72)
            pdf.save(sample_path)
            pdf.close()

            with patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}):
                result = run_ocr_on_document(sample_path, language='eng')

        self.assertTrue(result.success)
        self.assertEqual(
            result.raw_text,
            '--- Page 1 ---\nFirst page\n\n--- Page 2 ---\nSecond page',
        )
        self.assertEqual(mock_ocr.call_count, 2)

    def test_searchable_pdf_uses_embedded_text_without_tesseract(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            sample_path = os.path.join(temp_dir, 'searchable.pdf')
            pdf = pymupdf.open()
            page = pdf.new_page()
            page.insert_text((72, 72), 'Owner Name: Sita Devi')
            pdf.save(sample_path)
            pdf.close()

            with (
                patch(
                    'ocr_engine.services.get_available_ocr_languages',
                    side_effect=AssertionError('Tesseract should not be required'),
                ),
                patch(
                    'ocr_engine.services.pytesseract.image_to_string',
                    side_effect=AssertionError('Tesseract should not be used'),
                ),
            ):
                result = run_ocr_on_document(sample_path, language='eng')

        self.assertTrue(result.success)
        self.assertIn('Owner Name: Sita Devi', result.raw_text)

    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_password_protected_pdf_returns_actionable_error(self, _mock_exists):
        pdf = MagicMock()
        pdf.__enter__.return_value = pdf
        pdf.needs_pass = True
        with (
            patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}),
            patch('ocr_engine.services.fitz.open', return_value=pdf),
        ):
            result = run_ocr_on_document('locked.pdf', language='eng')

        self.assertFalse(result.success)
        self.assertIn('password-protected', result.error_message)
        pdf.__exit__.assert_called_once()

    @override_settings(MAX_OCR_PDF_PAGES=1)
    @patch('ocr_engine.services.os.path.exists', return_value=True)
    def test_pdf_page_limit_prevents_rendering(self, _mock_exists):
        pdf = MagicMock()
        pdf.__enter__.return_value = pdf
        pdf.needs_pass = False
        pdf.page_count = 2
        with (
            patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'}),
            patch('ocr_engine.services.fitz.open', return_value=pdf),
        ):
            result = run_ocr_on_document('large.pdf', language='eng')

        self.assertFalse(result.success)
        self.assertIn('limit is 1 pages', result.error_message)
        pdf.load_page.assert_not_called()

    def test_preprocessing_resizes_copy_and_leaves_original_unchanged(self):
        original = Image.new('RGB', (3200, 100), color=(200, 200, 200))
        processed = preprocess_image_for_ocr(original)

        self.assertEqual(original.size, (3200, 100))
        self.assertEqual(processed.mode, 'L')
        self.assertEqual(processed.size, (3000, 94))
        self.assertTrue(set(processed.getdata()).issubset({0, 255}))

    def test_english_and_hindi_sample_image_ocr_use_selected_language(self):
        sample_texts = ['Owner Name: Sita Devi', 'मालिक का नाम: सीता देवी']
        with tempfile.TemporaryDirectory() as temp_dir:
            sample_path = os.path.join(temp_dir, 'sample.png')
            Image.new('RGB', (120, 80), color='white').save(sample_path)
            with (
                patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng', 'hin'}),
                patch(
                    'ocr_engine.services.pytesseract.image_to_string',
                    side_effect=sample_texts,
                ) as mock_ocr,
            ):
                english_result = run_ocr_on_document(sample_path, language='eng')
                hindi_result = run_ocr_on_document(sample_path, language='hin')

        self.assertTrue(english_result.success)
        self.assertEqual(english_result.raw_text, sample_texts[0])
        self.assertTrue(hindi_result.success)
        self.assertEqual(hindi_result.raw_text, sample_texts[1])
        self.assertEqual(
            [call.kwargs['lang'] for call in mock_ocr.call_args_list],
            ['eng', 'hin'],
        )

    @patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng', 'hin'})
    def test_language_choices_include_hindi_only_when_installed(self, _mock_languages):
        self.assertEqual(
            get_ocr_language_choices(),
            [('eng', 'English (eng)'), ('hin', 'Hindi (hin)')],
        )

    @patch('ocr_engine.services.get_available_ocr_languages', return_value={'eng'})
    def test_language_choices_omit_hindi_when_traineddata_is_missing(self, _mock_languages):
        self.assertEqual(get_ocr_language_choices(), [('eng', 'English (eng)')])
