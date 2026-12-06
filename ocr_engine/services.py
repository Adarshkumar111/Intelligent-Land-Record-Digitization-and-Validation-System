import os
import re
from dataclasses import dataclass
from typing import Dict, Set

import pytesseract
import pymupdf as fitz
from django.conf import settings
from PIL import Image, UnidentifiedImageError

from .image_processing import preprocess_image_for_ocr


REQUIRED_REVIEW_FIELDS = (
    'owner_name',
    'khasra_number',
    'khata_number',
    'village',
    'district',
    'state',
    'area',
    'area_unit',
    'record_date',
)

DEFAULT_FIELD_PATTERNS = {
    'owner_name': r'(?:Owner\s*Name|Name\s*of\s*Owner|Bhumiswami|Khatedar|मालिक\s*का\s*नाम|नाम)\s*[:\-]\s*(.+)',
    'khasra_number': r'(?:Khasra\s*(?:No\.?|Number)?|खसरा\s*(?:संख्या|नंबर)?)\s*[:\-]\s*([A-Za-z0-9\u0966-\u096F/\-]+)',
    'khata_number': r'(?:Khata\s*(?:No\.?|Number)?|खाता\s*(?:संख्या|नंबर)?)\s*[:\-]\s*([A-Za-z0-9\u0966-\u096F/\-]+)',
    'village': r'(?:Village|Gram|Mauza|ग्राम|गाँव)\s*[:\-]\s*(.+)',
    'district': r'(?:District|Jila|Zila|जिला)\s*[:\-]\s*(.+)',
    'state': r'(?:State|Rajya|राज्य)\s*[:\-]\s*(.+)',
    'area': r'(?:Land\s*Area|Area|क्षेत्रफल|रकबा)\s*[:\-]\s*([\d]+(?:[.,][\d]+)?)',
    'area_unit': r'(?:(?:Area\s*Unit|Unit|क्षेत्रफल\s*इकाई|इकाई)\s*[:\-]\s*|(?:Land\s*Area|Area|क्षेत्रफल|रकबा)\s*[:\-]\s*[\d]+(?:[.,][\d]+)?\s*)(Hectares?|Acres?|Bigha|बीघा|हेक्टेयर|एकड़|Sq\.?\s*Ft\.?|Sq\.?\s*M\.?)',
    'record_date': r'(?:Record\s*Date|Date|दिनांक)\s*[:\-]\s*([0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4})',
    'mobile_number': r'(?:Mobile(?:\s*No\.?|\s*Number)?|Contact\s*Number|Phone|मोबाइल)\s*[:\-]\s*([+\d\-\s]{10,16})',
}

DEFAULT_FIELD_LABELS = {
    'owner_name': r'(?:Owner\s*Name|Name\s*of\s*Owner|Bhumiswami|Khatedar|मालिक\s*का\s*नाम|नाम)',
    'khasra_number': r'(?:Khasra\s*(?:No\.?|Number)?|खसरा\s*(?:संख्या|नंबर)?)',
    'khata_number': r'(?:Khata\s*(?:No\.?|Number)?|खाता\s*(?:संख्या|नंबर)?)',
    'village': r'(?:Village|Gram|Mauza|ग्राम|गाँव)',
    'district': r'(?:District|Jila|Zila|जिला)',
    'state': r'(?:State|Rajya|राज्य)',
    'area': r'(?:Total\s*Land\s*Area|Land\s*Area|Area|क्षेत्रफल|रकबा)',
    'area_unit': r'(?:Area\s*Unit|Unit|क्षेत्रफल\s*इकाई|इकाई)',
    'record_date': r'(?:Record\s*Date|Date|दिनांक)',
    'mobile_number': r'(?:Mobile(?:\s*No\.?|\s*Number)?|Contact\s*Number|Phone|मोबाइल)',
}

DEFAULT_AREA_UNIT_VALUES = (
    r'(?:Hectares?|Acres?|Bigha|बीघा|हेक्टेयर|एकड़|Sq\.?\s*Ft\.?|Sq\.?\s*M\.?)'
)


class OcrConfigurationError(Exception):
    """Raised when Tesseract or the requested traineddata is unavailable."""


class OcrProcessingError(Exception):
    """Raised when an uploaded document cannot be processed."""


@dataclass
class OcrExtractionResult:
    success: bool
    raw_text: str
    parsed_fields: Dict[str, str]
    error_message: str = ''


def _configure_tesseract():
    """Configure pytesseract to use the executable path supplied by Django."""
    pytesseract.pytesseract.tesseract_cmd = (
        getattr(settings, 'TESSERACT_CMD', '').strip() or 'tesseract'
    )


def get_available_ocr_languages() -> Set[str]:
    """Return installed Tesseract language codes or raise a useful setup error."""
    _configure_tesseract()
    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError as exc:
        configured_path = getattr(settings, 'TESSERACT_CMD', '').strip()
        hint = f' (configured path: {configured_path})' if configured_path else ''
        raise OcrConfigurationError(
            'Tesseract OCR is not installed or could not be found in PATH'
            f'{hint}. Install Tesseract or configure TESSERACT_CMD.'
        ) from exc
    except pytesseract.TesseractError as exc:
        raise OcrConfigurationError(
            f'Tesseract could not start correctly: {exc}'
        ) from exc

    try:
        return set(pytesseract.get_languages(config=''))
    except pytesseract.TesseractNotFoundError as exc:
        raise OcrConfigurationError(
            'Tesseract OCR is not installed or could not be found. '
            'Install Tesseract or configure TESSERACT_CMD.'
        ) from exc
    except pytesseract.TesseractError as exc:
        raise OcrConfigurationError(
            'Tesseract is installed, but its language data could not be read. '
            'Check TESSDATA_PREFIX and the Tesseract installation.'
        ) from exc


def get_ocr_language_choices():
    """Return English plus Hindi only when its Tesseract traineddata is installed."""
    try:
        languages = get_available_ocr_languages()
    except OcrConfigurationError:
        languages = set()

    choices = [('eng', 'English (eng)')]
    if 'hin' in languages:
        choices.append(('hin', 'Hindi (hin)'))
    return choices


def _validate_language(language: str, available_languages: Set[str]):
    if language not in ('eng', 'hin'):
        raise OcrConfigurationError(
            'Unsupported OCR language. Select English (eng) or Hindi (hin).'
        )
    if language not in available_languages:
        if language == 'hin':
            raise OcrConfigurationError(
                'Hindi OCR is unavailable because hin.traineddata is not installed. '
                'Install the Hindi Tesseract language data and try again.'
            )
        raise OcrConfigurationError(
            'English OCR is unavailable because eng.traineddata is not installed. '
            'Install the English Tesseract language data and try again.'
        )


def _configured_field_patterns(setting_name, defaults, document_category):
    patterns = defaults.copy()
    configured = getattr(settings, setting_name, {})
    field_names = set(defaults)
    patterns.update({
        key: value for key, value in configured.items() if key in field_names
    })
    template_patterns = configured.get('default', {})
    if document_category:
        template_patterns = {
            **template_patterns,
            **configured.get(document_category.upper(), {}),
        }
    patterns.update(template_patterns)
    return patterns


def _matches_field_label(line, label_pattern):
    return bool(re.fullmatch(
        rf'(?:{label_pattern})\s*[:\-]?\s*',
        line,
        re.IGNORECASE,
    ))


def _matches_any_field_label(line, label_patterns):
    return any(
        _matches_field_label(line, pattern)
        for pattern in label_patterns.values()
    )


def _parse_area_value(value):
    match = re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*(.*?)\s*', value)
    if not match:
        return '', ''

    unit = match.group(2).strip(' .,:;')
    if unit and not re.fullmatch(DEFAULT_AREA_UNIT_VALUES, unit, re.IGNORECASE):
        return '', ''
    return match.group(1), unit


def _store_parsed_value(fields, field_name, value):
    value = value.strip()
    if not value:
        return

    if field_name == 'area':
        area, unit = _parse_area_value(value)
        if area:
            fields['area'] = area
            if unit and not fields['area_unit']:
                fields['area_unit'] = unit
    elif field_name == 'area_unit':
        area, unit = _parse_area_value(value)
        unit = unit or value.strip(' .,:;')
        if re.fullmatch(DEFAULT_AREA_UNIT_VALUES, unit, re.IGNORECASE):
            fields['area_unit'] = unit
    elif field_name == 'mobile_number':
        match = re.search(r'\+?\d[\d\s-]{8,14}', value)
        if match:
            fields[field_name] = match.group(0).strip()
    else:
        fields[field_name] = value


def _parse_aligned_label_values(line, fields, label_patterns):
    if re.search(r'\bSr\.?\s*No\.?\b', line, re.IGNORECASE):
        return

    segments = [
        segment.strip()
        for segment in re.split(r'\s{2,}', line.strip())
        if segment.strip()
    ]
    index = 0
    while index + 1 < len(segments):
        label = segments[index]
        field_name = next(
            (
                name for name, pattern in label_patterns.items()
                if _matches_field_label(label, pattern)
            ),
            None,
        )
        if field_name:
            value = segments[index + 1]
            if not _matches_any_field_label(value, label_patterns):
                if not fields[field_name]:
                    _store_parsed_value(fields, field_name, value)
                index += 2
                continue
        index += 1


def _extract_table_khasra_values(lines, label_pattern):
    values = []
    table_header = re.compile(
        r'(?:Land\s*Area|Area|Area\s*Unit|Unit|Land\s*Use|'
        r'Serial\s*No\.?|Sr\.?\s*No\.?)',
        re.IGNORECASE,
    )
    khasra_value = re.compile(r'[A-Za-z0-9\u0966-\u096F-]+(?:/+[A-Za-z0-9\u0966-\u096F-]+)+')

    for index, line in enumerate(lines):
        segments = [
            segment.strip()
            for segment in re.split(r'\s{2,}', line.strip())
            if segment.strip()
        ]
        khasra_column = next(
            (
                column for column, segment in enumerate(segments)
                if _matches_field_label(segment, label_pattern)
            ),
            None,
        )
        if khasra_column is None and not _matches_field_label(line, label_pattern):
            continue

        if khasra_column is not None:
            for candidate in lines[index + 1:]:
                if re.fullmatch(r'Total\s+Land\s+Area', candidate, re.IGNORECASE):
                    break
                if re.match(r'\d+\.\s*(?:Summary|Validation)', candidate, re.IGNORECASE):
                    break
                row = [
                    segment.strip()
                    for segment in re.split(r'\s{2,}', candidate.strip())
                    if segment.strip()
                ]
                if len(row) > khasra_column and khasra_value.fullmatch(row[khasra_column]):
                    values.append(row[khasra_column])
            continue

        value_index = index + 1
        while value_index < len(lines) and table_header.fullmatch(lines[value_index]):
            value_index += 1

        for candidate in lines[value_index:]:
            if re.fullmatch(r'Total\s+Land\s+Area', candidate, re.IGNORECASE):
                break
            if re.match(r'\d+\.\s*(?:Summary|Validation)', candidate, re.IGNORECASE):
                break
            if khasra_value.fullmatch(candidate):
                values.append(candidate)

    return values


def parse_land_record_fields(
    raw_text: str,
    document_category: str = '',
) -> Dict[str, str]:
    """Extract labeled values from same-line or adjacent-line document layouts."""
    fields = {
        'owner_name': '',
        'khasra_number': '',
        'khata_number': '',
        'village': '',
        'district': '',
        'state': '',
        'area': '',
        'area_unit': '',
        'record_date': '',
        'mobile_number': '',
    }

    if not raw_text:
        return fields

    patterns = _configured_field_patterns(
        'LAND_RECORD_FIELD_PATTERNS',
        DEFAULT_FIELD_PATTERNS,
        document_category,
    )
    label_patterns = _configured_field_patterns(
        'LAND_RECORD_FIELD_LABELS',
        DEFAULT_FIELD_LABELS,
        document_category,
    )
    lines = [line.strip() for line in raw_text.splitlines()]

    for line in lines:
        _parse_aligned_label_values(line, fields, label_patterns)
        for field_name, pattern in patterns.items():
            if fields[field_name]:
                continue
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                fields[field_name] = match.group(1).strip()

    for index, line in enumerate(lines):
        for field_name, label_pattern in label_patterns.items():
            if fields[field_name] or not _matches_field_label(line, label_pattern):
                continue

            for candidate in lines[index + 1:]:
                if not candidate:
                    continue
                if _matches_any_field_label(candidate, label_patterns):
                    break
                if re.match(r'^.+:\s*', candidate):
                    break

                if field_name == 'area':
                    area, unit = _parse_area_value(candidate)
                    if area:
                        fields['area'] = area
                        if unit and not fields['area_unit']:
                            fields['area_unit'] = unit
                        break
                elif field_name == 'area_unit':
                    unit = candidate.strip(' .,:;')
                    if re.fullmatch(DEFAULT_AREA_UNIT_VALUES, unit, re.IGNORECASE):
                        fields['area_unit'] = unit
                        break
                elif field_name == 'mobile_number':
                    match = re.search(r'\+?\d[\d\s-]{8,14}', candidate)
                    if match:
                        fields[field_name] = match.group(0).strip()
                        break
                else:
                    fields[field_name] = candidate.strip()
                    break

    table_values = _extract_table_khasra_values(
        lines,
        label_patterns['khasra_number'],
    )
    if len(table_values) > 1:
        fields['khasra_number'] = ', '.join(table_values)
    elif not fields['khasra_number'] and table_values:
        fields['khasra_number'] = table_values[0]

    return fields


def get_fields_requiring_manual_review(fields: Dict[str, str]):
    """Return required structured fields with no extracted value; mobile is optional."""
    return [
        field_name
        for field_name in REQUIRED_REVIEW_FIELDS
        if not str(fields.get(field_name, '') or '').strip()
    ]


def _extract_image_text(image: Image.Image, language: str) -> str:
    processed_image = preprocess_image_for_ocr(image)
    return pytesseract.image_to_string(processed_image, lang=language)


def _extract_pdf_text(file_path: str, language: str) -> str:
    try:
        pdf = fitz.open(file_path)
    except (fitz.FileDataError, RuntimeError, ValueError, OSError) as exc:
        raise OcrProcessingError(
            'The uploaded PDF is corrupt or could not be opened.'
        ) from exc

    languages_checked = False
    with pdf:
        if pdf.needs_pass:
            raise OcrProcessingError(
                'This PDF is password-protected. Upload an unlocked copy to run OCR.'
            )

        page_limit = getattr(settings, 'MAX_OCR_PDF_PAGES', 50)
        if pdf.page_count > page_limit:
            raise OcrProcessingError(
                f'This PDF has {pdf.page_count} pages; the OCR limit is {page_limit} pages.'
            )
        if pdf.page_count == 0:
            raise OcrProcessingError('The PDF contains no pages to process.')

        page_texts = []
        for page_number in range(pdf.page_count):
            try:
                page = pdf.load_page(page_number)
                embedded_text = page.get_text('text', sort=True).strip()
                if embedded_text:
                    page_texts.append(embedded_text)
                    continue

                if not languages_checked:
                    _validate_language(language, get_available_ocr_languages())
                    languages_checked = True

                page_rect = page.rect
                page_dimension = max(page_rect.width, page_rect.height)
                max_image_dimension = max(
                    1,
                    getattr(settings, 'OCR_MAX_IMAGE_DIMENSION', 3000),
                )
                scale = 300 / 72
                if page_dimension > 0:
                    scale = min(scale, max_image_dimension / page_dimension)
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(scale, scale),
                    colorspace=fitz.csRGB,
                    alpha=False,
                )
                page_image = Image.frombytes(
                    'RGB',
                    (pixmap.width, pixmap.height),
                    pixmap.samples,
                )
                page_texts.append(_extract_image_text(page_image, language).strip())
            except (RuntimeError, ValueError, OSError) as exc:
                raise OcrProcessingError(
                    f'PDF page {page_number + 1} could not be rendered or read.'
                ) from exc

    return '\n\n'.join(
        f'--- Page {page_number} ---\n{text}'
        for page_number, text in enumerate(page_texts, start=1)
    )


def run_ocr_on_document(file_path: str, language: str = 'eng') -> OcrExtractionResult:
    """Run configured Tesseract OCR against an uploaded image or bounded PDF."""
    if not file_path or not os.path.exists(file_path):
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='Uploaded file could not be found on disk.',
        )

    try:
        extension = os.path.splitext(file_path)[1].lower()

        if extension == '.pdf':
            raw_text = _extract_pdf_text(file_path, language)
        elif extension in ('.jpg', '.jpeg', '.png'):
            _validate_language(language, get_available_ocr_languages())
            with Image.open(file_path) as image:
                raw_text = _extract_image_text(image, language)
        else:
            raise OcrProcessingError(
                'Unsupported document type. OCR supports PDF, JPG, JPEG, and PNG.'
            )
    except OcrConfigurationError as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=str(exc),
        )
    except pytesseract.TesseractNotFoundError:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=(
                'Tesseract OCR is not installed or not configured in PATH / TESSERACT_CMD.'
            ),
        )
    except pytesseract.TesseractError as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=(
                'Tesseract OCR failed. Check that the selected language data is installed. '
                f'Details: {exc}'
            ),
        )
    except OcrProcessingError as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=str(exc),
        )
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, RuntimeError, ValueError) as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=f'The uploaded image or PDF could not be read: {exc}',
        )

    cleaned_text = (raw_text or '').strip()
    if not cleaned_text:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='No readable text was detected in the document (blank or unreadable scan).',
        )

    return OcrExtractionResult(
        success=True,
        raw_text=cleaned_text,
        parsed_fields=parse_land_record_fields(cleaned_text),
    )
