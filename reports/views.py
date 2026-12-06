from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from documents.models import LandDocument
from reports.services import build_csv_response, build_document_pdf_response


def _scoped_documents(request):
    """Return LandDocument queryset scoped to user permissions and optional query filters."""
    qs = LandDocument.objects.select_related('uploaded_by', 'extracted_record').prefetch_related(
        'extracted_record__validation_results'
    )
    if not request.user.is_verifier:
        qs = qs.filter(uploaded_by=request.user)

    status_filter = request.GET.get('status', '').strip()
    category_filter = request.GET.get('category', '').strip()
    search_query = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if category_filter:
        qs = qs.filter(category=category_filter)
    if search_query:
        qs = qs.filter(
            Q(document_code__icontains=search_query)
            | Q(extracted_record__owner_name__icontains=search_query)
            | Q(extracted_record__khasra_number__icontains=search_query)
            | Q(extracted_record__village__icontains=search_query)
        )
    return qs


@login_required
def report_index_view(request):
    """Summary reports page with filters and CSV / PDF download links."""
    documents = _scoped_documents(request)
    return render(
        request,
        'reports/index.html',
        {
            'documents': documents,
            'status_choices': LandDocument.Status.choices,
            'category_choices': LandDocument.Category.choices,
            'status_filter': request.GET.get('status', '').strip(),
            'category_filter': request.GET.get('category', '').strip(),
            'search_query': request.GET.get('q', '').strip(),
        },
    )


@login_required
def export_csv_view(request):
    """Download filtered permitted records as CSV."""
    documents = _scoped_documents(request)
    return build_csv_response(documents)


@login_required
def document_pdf_view(request, document_code):
    """Download an individual document's PDF validation report."""
    document = get_object_or_404(
        LandDocument.objects.select_related('uploaded_by', 'extracted_record'),
        document_code=document_code,
    )
    if not request.user.is_verifier and document.uploaded_by_id != request.user.id:
        raise PermissionDenied('You do not have permission to download this report.')

    record = getattr(document, 'extracted_record', None)
    if not record or not (
        (record.raw_ocr_text or '').strip()
        or any(
            str(getattr(record, field_name) or '').strip()
            for field_name in (
                'owner_name',
                'khasra_number',
                'khata_number',
                'village',
                'district',
                'state',
                'area',
                'area_unit',
                'record_date',
                'mobile_number',
            )
        )
    ):
        messages.warning(
            request,
            'This document has not been processed yet. Run OCR before generating a report.',
        )
        return redirect('documents:detail', document_code=document.document_code)

    return build_document_pdf_response(document)
