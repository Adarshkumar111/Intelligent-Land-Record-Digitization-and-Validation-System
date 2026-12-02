from typing import Dict

from documents.models import ExtractedRecord
from validation.models import ValidationResult
from validation.rules import evaluate_record_rules


def run_validation_for_record(record: ExtractedRecord) -> Dict[str, int]:
    """
    Execute rule-based validation for an ExtractedRecord, persist ValidationResult rows,
    and return a summary dictionary.
    """
    existing_qs = ExtractedRecord.objects.select_related('document').all()
    evaluated = evaluate_record_rules(record, existing_qs)

    record.validation_results.all().delete()
    created_objs = [
        ValidationResult(
            record=record,
            field_name=field_name,
            rule_code=rule_code,
            result_status=result_status,
            message=message,
        )
        for field_name, rule_code, result_status, message in evaluated
    ]
    ValidationResult.objects.bulk_create(created_objs)

    summary = {
        'total': len(created_objs),
        'valid': 0,
        'missing': 0,
        'invalid': 0,
        'review_required': 0,
        'possible_duplicate': 0,
    }
    for obj in created_objs:
        if obj.result_status == ValidationResult.ResultStatus.VALID:
            summary['valid'] += 1
        elif obj.result_status == ValidationResult.ResultStatus.MISSING:
            summary['missing'] += 1
        elif obj.result_status == ValidationResult.ResultStatus.INVALID:
            summary['invalid'] += 1
        elif obj.result_status == ValidationResult.ResultStatus.REVIEW_REQUIRED:
            summary['review_required'] += 1
        elif obj.result_status == ValidationResult.ResultStatus.POSSIBLE_DUPLICATE:
            summary['possible_duplicate'] += 1

    return summary
