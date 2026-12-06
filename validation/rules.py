import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import List, Tuple

from validation.models import ValidationResult

Status = ValidationResult.ResultStatus

IDENTIFIER_RE = re.compile(r'^[A-Za-z0-9/\-]+(?:\s*,\s*[A-Za-z0-9/\-]+)*$')
DATE_FORMATS = ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d')


def validate_required_text(value: str, label: str, rule_code: str) -> Tuple[str, str, str]:
    cleaned = (value or '').strip()
    if not cleaned:
        return rule_code, Status.MISSING, f'{label} is required and cannot be blank.'
    return rule_code, Status.VALID, f'{label} is present.'


def validate_identifier(value: str, label: str, rule_code: str) -> Tuple[str, str, str]:
    cleaned = (value or '').strip()
    if not cleaned:
        return rule_code, Status.MISSING, f'{label} is required and cannot be blank.'
    if not IDENTIFIER_RE.match(cleaned):
        return (
            rule_code,
            Status.INVALID,
            f'{label} "{cleaned}" must contain letters, digits, "/" or "-", '
            'with comma-separated values allowed.',
        )
    return rule_code, Status.VALID, f'{label} format is valid.'


def validate_land_area(value: str) -> Tuple[str, str, str]:
    cleaned = (value or '').strip()
    if not cleaned:
        return 'AREA_POSITIVE', Status.MISSING, 'Land Area is required and cannot be blank.'
    try:
        numeric_area = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return 'AREA_POSITIVE', Status.INVALID, f'Land Area "{cleaned}" must be a valid number.'
    if numeric_area <= 0:
        return 'AREA_POSITIVE', Status.INVALID, f'Land Area "{cleaned}" must be greater than zero.'
    return 'AREA_POSITIVE', Status.VALID, 'Land Area is a valid positive number.'


def validate_record_date(value: str) -> Tuple[str, str, str]:
    cleaned = (value or '').strip()
    if not cleaned:
        return 'DATE_VALID', Status.MISSING, 'Record Date is required and cannot be blank.'
    for fmt in DATE_FORMATS:
        try:
            datetime.strptime(cleaned, fmt)
            return 'DATE_VALID', Status.VALID, 'Record Date is a valid calendar date.'
        except ValueError:
            continue
    return (
        'DATE_VALID',
        Status.INVALID,
        f'Record Date "{cleaned}" is not a valid date (use YYYY-MM-DD or DD/MM/YYYY).',
    )


def validate_mobile_number(value: str) -> Tuple[str, str, str]:
    cleaned = (value or '').strip()
    if not cleaned:
        return 'MOBILE_FORMAT', Status.VALID, 'Mobile Number not provided (optional).'

    normalized = re.sub(r'[\s\-]', '', cleaned)
    if normalized.startswith('+91'):
        normalized = normalized[3:]
    elif normalized.startswith('91') and len(normalized) == 12:
        normalized = normalized[2:]
    elif normalized.startswith('0') and len(normalized) == 11:
        normalized = normalized[1:]

    if not re.match(r'^[6-9]\d{9}$', normalized):
        return (
            'MOBILE_FORMAT',
            Status.INVALID,
            f'Mobile Number "{cleaned}" is not a valid 10-digit Indian mobile number.',
        )
    return 'MOBILE_FORMAT', Status.VALID, 'Mobile Number is valid.'


def evaluate_record_rules(record, existing_duplicates_qs) -> List[Tuple[str, str, str, str]]:
    """
    Evaluate all configured rule-based checks on an ExtractedRecord.
    Returns a list of (field_name, rule_code, result_status, message).
    """
    results: List[Tuple[str, str, str, str]] = []

    checks = [
        ('owner_name', *validate_required_text(record.owner_name, 'Owner Name', 'OWNER_REQUIRED')),
        ('khasra_number', *validate_identifier(record.khasra_number, 'Khasra Number', 'KHASRA_FORMAT')),
        ('khata_number', *validate_identifier(record.khata_number, 'Khata Number', 'KHATA_FORMAT')),
        ('village', *validate_required_text(record.village, 'Village', 'VILLAGE_REQUIRED')),
        ('district', *validate_required_text(record.district, 'District', 'DISTRICT_REQUIRED')),
        ('state', *validate_required_text(record.state, 'State', 'STATE_REQUIRED')),
        ('area', *validate_land_area(record.area)),
        ('record_date', *validate_record_date(record.record_date)),
        ('mobile_number', *validate_mobile_number(record.mobile_number)),
    ]
    results.extend(checks)

    village_clean = (record.village or '').strip()
    khasra_clean = (record.khasra_number or '').strip()
    if village_clean and khasra_clean:
        dup_matches = existing_duplicates_qs.filter(
            village__iexact=village_clean,
            khasra_number__iexact=khasra_clean,
        ).exclude(pk=record.pk)
        if dup_matches.exists():
            codes = ', '.join(
                dup_matches.values_list('document__document_code', flat=True)[:5]
            )
            results.append((
                'duplicate_check',
                'DUPLICATE_VILLAGE_KHASRA',
                Status.POSSIBLE_DUPLICATE,
                f'Possible duplicate found for Village "{village_clean}" and Khasra "{khasra_clean}" (matches: {codes}).',
            ))
        else:
            results.append((
                'duplicate_check',
                'DUPLICATE_VILLAGE_KHASRA',
                Status.VALID,
                'No duplicate record found for Village and Khasra Number.',
            ))

    return results
