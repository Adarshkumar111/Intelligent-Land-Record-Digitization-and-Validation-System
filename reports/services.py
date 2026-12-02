import csv
import io
from typing import Iterable

from django.http import HttpResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from documents.models import LandDocument


def build_csv_response(documents: Iterable[LandDocument], filename: str = 'land_records_report.csv') -> HttpResponse:
    """Generate a CSV HttpResponse containing structured land-record fields and validation summary."""
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        'Document Code',
        'Category',
        'Status',
        'Uploaded By',
        'Upload Date',
        'Owner Name',
        'Khasra Number',
        'Khata Number',
        'Village',
        'District',
        'State',
        'Area',
        'Area Unit',
        'Record Date',
        'Mobile Number',
        'Validation Summary',
    ])

    for doc in documents:
        rec = getattr(doc, 'extracted_record', None)
        if rec:
            results = list(rec.validation_results.all())
            valid_count = sum(1 for r in results if r.result_status == 'VALID')
            issue_count = len(results) - valid_count
            val_summary = f'{valid_count} Valid / {issue_count} Issues'
        else:
            val_summary = 'Not Processed'

        writer.writerow([
            doc.document_code,
            doc.get_category_display(),
            doc.get_status_display(),
            doc.uploaded_by.username,
            doc.upload_date.strftime('%Y-%m-%d %H:%M'),
            rec.owner_name if rec else '',
            rec.khasra_number if rec else '',
            rec.khata_number if rec else '',
            rec.village if rec else '',
            rec.district if rec else '',
            rec.state if rec else '',
            rec.area if rec else '',
            rec.area_unit if rec else '',
            rec.record_date if rec else '',
            rec.mobile_number if rec else '',
            val_summary,
        ])

    return response


def build_document_pdf_response(document: LandDocument) -> HttpResponse:
    """Generate a PDF validation report for a single LandDocument using ReportLab."""
    buffer = io.BytesIO()
    pdf = SimpleDocTemplate(buffer, pagesize=A4, title=f'Report - {document.document_code}')
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph('Intelligent Land Record Digitization & Validation Report', styles['Title']))
    elements.append(Spacer(1, 12))

    meta_data = [
        ['Document Reference', document.document_code],
        ['Category', document.get_category_display()],
        ['Current Status', document.get_status_display()],
        ['Uploaded By', document.uploaded_by.username],
        ['Upload Date', document.upload_date.strftime('%Y-%m-%d %H:%M')],
        ['Original File', document.original_filename or '-'],
    ]
    meta_table = Table(meta_data, colWidths=[150, 340])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#eef2f6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 16))

    rec = getattr(document, 'extracted_record', None)
    elements.append(Paragraph('Extracted Structured Fields', styles['Heading2']))
    elements.append(Spacer(1, 6))

    if rec:
        field_rows = [
            ['Owner Name', rec.owner_name or '-'],
            ['Khasra Number', rec.khasra_number or '-'],
            ['Khata Number', rec.khata_number or '-'],
            ['Village', rec.village or '-'],
            ['District', rec.district or '-'],
            ['State', rec.state or '-'],
            ['Land Area', f'{rec.area} {rec.area_unit}'.strip() if rec.area else '-'],
            ['Record Date', rec.record_date or '-'],
            ['Mobile Number', rec.mobile_number or '-'],
        ]
        field_table = Table(field_rows, colWidths=[150, 340])
        field_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(field_table)
        elements.append(Spacer(1, 16))

        elements.append(Paragraph('Field-Wise Validation Results', styles['Heading2']))
        elements.append(Spacer(1, 6))
        val_rows = [['Field', 'Status', 'Message']]
        for res in rec.validation_results.all():
            val_rows.append([
                res.field_name.replace('_', ' ').title(),
                res.get_result_status_display(),
                Paragraph(res.message, styles['Normal']),
            ])
        val_table = Table(val_rows, colWidths=[110, 110, 270])
        val_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f3a5f')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(val_table)

    elements.append(Spacer(1, 18))
    elements.append(Paragraph(
        'Disclaimer: Academic prototype report. "Verified" indicates internal workflow review only, not legal authentication.',
        styles['Italic'],
    ))

    pdf.build(elements)
    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{document.document_code}_report.pdf"'
    return response
