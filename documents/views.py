import mimetypes
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from documents.forms import ExtractedRecordForm, LandDocumentUploadForm
from documents.models import ExtractedRecord, LandDocument
from ocr_engine.services import (
    get_fields_requiring_manual_review,
    parse_land_record_fields,
    run_ocr_on_document,
)
from validation.services import run_validation_for_record
from verification.services import log_activity


def _get_accessible_document(user, document_code):
    """Return document if user is the uploader or an Admin/Verifier; else return None."""
    doc = get_object_or_404(
        LandDocument.objects.select_related('uploaded_by'),
        document_code=document_code,
    )
    if not user.is_verifier and doc.uploaded_by_id != user.id:
        return None
    return doc


def _can_delete_document(user, document: LandDocument) -> bool:
    """Admins can delete any document; owners can delete their own non-verified documents."""
    if user.is_verifier:
        return True
    return document.uploaded_by_id == user.id and document.status != LandDocument.Status.VERIFIED


def _process_ocr_and_validation(document: LandDocument, actor):
    """Run OCR extraction and rule-based validation for a LandDocument."""
    document.status = LandDocument.Status.PROCESSING
    document.ocr_error_message = ''
    document.ocr_processed_at = None
    document.save(update_fields=['status', 'ocr_error_message', 'ocr_processed_at'])

    record, _ = ExtractedRecord.objects.get_or_create(document=document)
    ocr_result = run_ocr_on_document(document.original_file.path, language=document.ocr_language)
    record.raw_ocr_text = ocr_result.raw_text
    record.save(update_fields=['raw_ocr_text', 'updated_at'])

    if ocr_result.success:
        extracted_fields = parse_land_record_fields(
            record.raw_ocr_text,
            document_category=document.category,
        )
        record.fields_requiring_review = get_fields_requiring_manual_review(
            extracted_fields
        )
        for field_name, value in extracted_fields.items():
            if value and hasattr(record, field_name):
                setattr(record, field_name, value)
        record.save()

        document.status = LandDocument.Status.EXTRACTED
        document.ocr_error_message = ''
        document.ocr_processed_at = timezone.now()
        document.save(update_fields=['status', 'ocr_error_message', 'ocr_processed_at'])
        run_validation_for_record(record)
    else:
        record.fields_requiring_review = get_fields_requiring_manual_review(
            {}
        )
        record.save(update_fields=['fields_requiring_review', 'updated_at'])
        document.status = LandDocument.Status.OCR_FAILED
        document.ocr_error_message = ocr_result.error_message
        document.ocr_processed_at = timezone.now()
        document.save(update_fields=['status', 'ocr_error_message', 'ocr_processed_at'])
        run_validation_for_record(record)

    log_activity(
        actor=actor,
        action='DOCUMENT_PROCESSED',
        entity_type='LandDocument',
        entity_id=document.document_code,
        details=f'Status after OCR & validation: {document.get_status_display()}',
    )


@login_required
def dashboard_view(request):
    """Render the User Dashboard at root URL."""
    from dashboard.views import user_dashboard_view
    return user_dashboard_view(request)


@login_required
def document_upload_view(request):
    """Upload a document and immediately extract its text and structured fields."""
    if request.method == 'POST':
        form = LandDocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            uploaded = request.FILES['original_file']
            doc.uploaded_by = request.user
            doc.original_filename = uploaded.name
            doc.file_type = os.path.splitext(uploaded.name)[1].lstrip('.').upper()
            doc.file_size = uploaded.size
            if not doc.title:
                doc.title = os.path.splitext(uploaded.name)[0]
            doc.status = LandDocument.Status.UPLOADED
            doc.save()

            log_activity(
                actor=request.user,
                action='DOCUMENT_UPLOADED',
                entity_type='LandDocument',
                entity_id=doc.document_code,
                details=f'Uploaded {doc.original_filename} ({doc.file_type})',
            )

            _process_ocr_and_validation(doc, request.user)
            if doc.status == LandDocument.Status.OCR_FAILED:
                messages.warning(
                    request,
                    f'Document uploaded, but OCR failed: {doc.ocr_error_message}',
                )
            else:
                messages.success(
                    request,
                    f'Document {doc.document_code} uploaded and processed.',
                )
            return redirect('documents:detail', document_code=doc.document_code)
    else:
        form = LandDocumentUploadForm()

    return render(request, 'documents/upload.html', {'form': form})


@login_required
def document_list_view(request):
    """List permitted documents with search, category, date, status filters, and pagination."""
    queryset = LandDocument.objects.select_related('uploaded_by', 'extracted_record')
    if not request.user.is_verifier:
        queryset = queryset.filter(uploaded_by=request.user)

    status_filter = request.GET.get('status', '').strip()
    category_filter = request.GET.get('category', '').strip()
    date_filter = request.GET.get('upload_date', '').strip()
    search_query = request.GET.get('q', '').strip()

    if status_filter:
        queryset = queryset.filter(status=status_filter)
    if category_filter:
        queryset = queryset.filter(category=category_filter)
    if date_filter:
        queryset = queryset.filter(upload_date__date=date_filter)
    if search_query:
        queryset = queryset.filter(
            Q(document_code__icontains=search_query)
            | Q(title__icontains=search_query)
            | Q(original_filename__icontains=search_query)
            | Q(uploaded_by__username__icontains=search_query)
            | Q(extracted_record__owner_name__icontains=search_query)
            | Q(extracted_record__khasra_number__icontains=search_query)
            | Q(extracted_record__village__icontains=search_query)
        )

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'documents/list.html',
        {
            'documents': page_obj,
            'page_obj': page_obj,
            'status_choices': LandDocument.Status.choices,
            'category_choices': LandDocument.Category.choices,
            'status_filter': status_filter,
            'category_filter': category_filter,
            'date_filter': date_filter,
            'search_query': search_query,
        },
    )


@login_required
def document_detail_view(request, document_code):
    """View document preview, OCR output, structured fields, and validation results."""
    document = _get_accessible_document(request.user, document_code)
    if document is None:
        return render(request, 'accounts/access_denied.html', status=403)

    record, _ = ExtractedRecord.objects.get_or_create(document=document)

    if request.method == 'POST':
        if document.status == LandDocument.Status.VERIFIED and not request.user.is_verifier:
            return render(request, 'accounts/access_denied.html', status=403)

        form = ExtractedRecordForm(request.POST, instance=record, editor=request.user)
        if form.is_valid():
            record = form.save()
            run_validation_for_record(record)
            if document.status == LandDocument.Status.OCR_FAILED:
                document.status = LandDocument.Status.PENDING_REVIEW
                document.save(update_fields=['status'])
            log_activity(
                actor=request.user,
                action='RECORD_UPDATED',
                entity_type='LandDocument',
                entity_id=document.document_code,
                details='Structured fields saved and validation re-run.',
            )
            messages.success(request, 'Structured fields saved and validation updated.')
            return redirect('documents:detail', document_code=document.document_code)
    else:
        form = ExtractedRecordForm(instance=record)

    validation_results = record.validation_results.all()
    verifications = record.verifications.select_related('reviewed_by').all()

    return render(
        request,
        'documents/detail.html',
        {
            'document': document,
            'record': record,
            'form': form,
            'validation_results': validation_results,
            'verifications': verifications,
            'can_delete': _can_delete_document(request.user, document),
        },
    )


@login_required
def document_file_view(request, document_code):
    """Serve the private uploaded file only to authorized users (owner or Admin/Verifier)."""
    document = _get_accessible_document(request.user, document_code)
    if document is None:
        return render(request, 'accounts/access_denied.html', status=403)

    if not document.original_file or not os.path.exists(document.original_file.path):
        raise Http404('Document file not found.')

    content_type, _ = mimetypes.guess_type(document.original_file.path)
    as_attachment = request.GET.get('download') == '1'
    return FileResponse(
        open(document.original_file.path, 'rb'),
        as_attachment=as_attachment,
        filename=document.original_filename or os.path.basename(document.original_file.path),
        content_type=content_type or 'application/octet-stream',
    )


@login_required
def document_delete_view(request, document_code):
    """Delete a document after confirmation and permission checks."""
    document = _get_accessible_document(request.user, document_code)
    if document is None or not _can_delete_document(request.user, document):
        return render(request, 'accounts/access_denied.html', status=403)

    if request.method == 'POST':
        code = document.document_code
        file_path = document.original_file.path if document.original_file else None
        document.delete()
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass
        log_activity(
            actor=request.user,
            action='DOCUMENT_DELETED',
            entity_type='LandDocument',
            entity_id=code,
            details=f'Document {code} deleted by {request.user.username}.',
        )
        messages.success(request, f'Document {code} deleted successfully.')
        return redirect('documents:list')

    return render(request, 'documents/confirm_delete.html', {'document': document})


@login_required
def retry_ocr_view(request, document_code):
    """Process or retry OCR; only a verifier may reprocess a verified document."""
    document = _get_accessible_document(request.user, document_code)
    if document is None:
        return render(request, 'accounts/access_denied.html', status=403)

    if request.method == 'POST':
        reprocessing_verified = (
            document.status == LandDocument.Status.VERIFIED
            and request.user.is_verifier
        )
        if (
            document.status == LandDocument.Status.VERIFIED
            and not request.user.is_verifier
        ):
            return render(request, 'accounts/access_denied.html', status=403)
        if not reprocessing_verified and document.status not in (
            LandDocument.Status.UPLOADED,
            LandDocument.Status.OCR_FAILED,
        ):
            messages.info(request, 'OCR can only be processed for uploaded or failed documents.')
            return redirect('documents:detail', document_code=document.document_code)

        _process_ocr_and_validation(document, request.user)
        if reprocessing_verified:
            messages.warning(
                request,
                'Reprocessing removed the current Verified status. Previous verification history was retained.',
            )
        if document.status == LandDocument.Status.OCR_FAILED:
            messages.warning(request, f'OCR failed: {document.ocr_error_message}')
        else:
            messages.success(request, 'OCR extraction completed.')
    return redirect('documents:detail', document_code=document.document_code)
