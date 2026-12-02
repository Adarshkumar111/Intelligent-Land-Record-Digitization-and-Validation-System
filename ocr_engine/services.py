import os
import re
from dataclasses import dataclass
from typing import Dict

import pytesseract
from django.conf import settings
from PIL import Image, UnidentifiedImageError

from .image_processing import preprocess_image_for_ocr


@dataclass
class OcrExtractionResult:
    success: bool
    raw_text: str
    parsed_fields: Dict[str, str]
    error_message: str = ''


def _configure_tesseract():
    """Configure pytesseract executable path if specified in Django settings."""
    cmd = getattr(settings, 'TESSERACT_CMD', '')
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd


def parse_land_record_fields(raw_text: str) -> Dict[str, str]:
    """
    Extract structured land-record fields from raw OCR text using deterministic regex patterns.
    Uncertain or missing values are left blank for manual review rather than guessed.
    """
    fields = {
        'owner_name': '',
        'khasra_number': '',
        'khata_number': '',
        'village': '',
        'district': '',
        'state': '',
        'area': '',
        'area_unit': 'Hectare',
        'record_date': '',
        'mobile_number': '',
    }

    if not raw_text:
        return fields

    patterns = {
        'owner_name': r'(?:Owner\s*Name|Name\s*of\s*Owner|Bhumiswami|Khatedar|मालिक\s*का\s*नाम|नाम)\s*[:\-]\s*(.+)',
        'khasra_number': r'(?:Khasra\s*(?:No\.?|Number)?|खसरा\s*(?:संख्या|नंबर)?)\s*[:\-]\s*([A-Za-z0-9/\-]+)',
        'khata_number': r'(?:Khata\s*(?:No\.?|Number)?|खाता\s*(?:संख्या|नंबर)?)\s*[:\-]\s*([A-Za-z0-9/\-]+)',
        'village': r'(?:Village|Gram|Mauza|ग्राम|गाँव)\s*[:\-]\s*(.+)',
        'district': r'(?:District|Jila|Zila|जिला)\s*[:\-]\s*(.+)',
        'state': r'(?:State|Rajya|राज्य)\s*[:\-]\s*(.+)',
        'record_date': r'(?:Record\s*Date|Date|दिनांक)\s*[:\-]\s*([0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4})',
        'mobile_number': r'(?:Mobile(?:\s*No\.?|\s*Number)?|Phone|मोबाइल)\s*[:\-]\s*([+\d\-\s]{10,16})',
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, raw_text, re.IGNORECASE | re.MULTILINE)
        if match:
            fields[key] = match.group(1).strip()

    area_match = re.search(
        r'(?:Land\s*Area|Area|क्षेत्रफल|रकबा)\s*[:\-]\s*([0-9]+(?:\.[0-9]+)?)\s*(Hectares?|Acres?|Bigha|Sq\.?\s*Ft\.?|Sq\.?\s*M\.?)?',
        raw_text,
        re.IGNORECASE | re.MULTILINE,
    )
    if area_match:
        fields['area'] = area_match.group(1).strip()
        if area_match.group(2):
            fields['area_unit'] = area_match.group(2).strip()

    return fields


def run_ocr_on_document(file_path: str, language: str = 'eng') -> OcrExtractionResult:
    """
    Run Tesseract OCR on an uploaded image document.
    For PDFs, attempts to open if image-backed or returns a clear message for manual review.
    Never deletes the original uploaded file on failure.
    """
    _configure_tesseract()

    if not file_path or not os.path.exists(file_path):
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='Uploaded file could not be found on disk.',
        )

    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.pdf':
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=(
                'Direct PDF rasterization requires PDF-to-image conversion. '
                'Please enter or review structured fields manually, or upload a PNG/JPG scan.'
            ),
        )

    try:
        with Image.open(file_path) as img:
            processed = preprocess_image_for_ocr(img)
            raw_text = pytesseract.image_to_string(processed, lang=language or 'eng')
    except UnidentifiedImageError:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='The uploaded file could not be read as a valid image.',
        )
    except pytesseract.TesseractNotFoundError:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=(
                'Tesseract OCR engine is not installed or not configured in PATH / TESSERACT_CMD.'
            ),
        )
    except pytesseract.TesseractError as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=f'Tesseract OCR failed: {exc}',
        )
    except Exception as exc:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message=f'Unexpected OCR error: {exc}',
        )

    cleaned_text = (raw_text or '').strip()
    if not cleaned_text:
        return OcrExtractionResult(
            success=False,
            raw_text='',
            parsed_fields={},
            error_message='No readable text was detected in the image (blank or unreadable scan).',
        )

    parsed_fields = parse_land_record_fields(cleaned_text)
    return OcrExtractionResult(
        success=True,
        raw_text=cleaned_text,
        parsed_fields=parsed_fields,
    )
