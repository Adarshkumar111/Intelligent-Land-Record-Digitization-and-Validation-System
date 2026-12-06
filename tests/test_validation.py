from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from documents.models import ExtractedRecord, LandDocument
from validation.models import ValidationResult
from validation.services import run_validation_for_record

User = get_user_model()


class ValidationRulesTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='tester', password='Password123!')

    def _create_record(self, **kwargs):
        doc = LandDocument.objects.create(
            uploaded_by=self.user,
            original_file=SimpleUploadedFile('sample.png', b'fake', content_type='image/png'),
            original_filename='sample.png',
            file_type='PNG',
        )
        defaults = {
            'document': doc,
            'owner_name': 'Ramesh Kumar',
            'khasra_number': '104/2',
            'khata_number': '45',
            'village': 'Rampur',
            'district': 'Lucknow',
            'state': 'Uttar Pradesh',
            'area': '2.50',
            'area_unit': 'Hectare',
            'record_date': '2026-01-15',
            'mobile_number': '9876543210',
        }
        defaults.update(kwargs)
        return ExtractedRecord.objects.create(**defaults)

    def test_valid_record_passes_all_rules(self):
        record = self._create_record()
        summary = run_validation_for_record(record)
        self.assertEqual(summary['missing'], 0)
        self.assertEqual(summary['invalid'], 0)
        self.assertEqual(summary['possible_duplicate'], 0)

    def test_comma_separated_khasra_parcels_are_valid(self):
        record = self._create_record(khasra_number='145//12/2, 145//13/1')

        run_validation_for_record(record)

        result = record.validation_results.get(field_name='khasra_number')
        self.assertEqual(result.result_status, ValidationResult.ResultStatus.VALID)

    def test_blank_required_field_marked_missing(self):
        """TC-07: Submit a record with a blank required field -> Missing."""
        record = self._create_record(owner_name='')
        run_validation_for_record(record)
        res = record.validation_results.get(field_name='owner_name')
        self.assertEqual(res.result_status, ValidationResult.ResultStatus.MISSING)

    def test_negative_land_area_marked_invalid(self):
        """TC-08: Submit a negative land-area value -> Invalid."""
        record = self._create_record(area='-3.5')
        run_validation_for_record(record)
        res = record.validation_results.get(field_name='area')
        self.assertEqual(res.result_status, ValidationResult.ResultStatus.INVALID)

    def test_invalid_date_fails_validation(self):
        """TC-09: Submit an invalid date -> Invalid."""
        record = self._create_record(record_date='2026-99-99')
        run_validation_for_record(record)
        res = record.validation_results.get(field_name='record_date')
        self.assertEqual(res.result_status, ValidationResult.ResultStatus.INVALID)

    def test_duplicate_village_and_khasra_flagged(self):
        """TC-10: Matching village and khasra number -> Possible Duplicate."""
        self._create_record(village='Sitapur', khasra_number='88/1')
        second = self._create_record(village='sitapur', khasra_number='88/1')
        run_validation_for_record(second)
        res = second.validation_results.get(field_name='duplicate_check')
        self.assertEqual(res.result_status, ValidationResult.ResultStatus.POSSIBLE_DUPLICATE)
