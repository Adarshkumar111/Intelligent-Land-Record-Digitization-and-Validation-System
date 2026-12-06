from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import verifier_required
from documents.forms import ExtractedRecordForm
from documents.models import ExtractedRecord, LandDocument
from validation.services import run_validation_for_record
from verification.forms import VerificationDecisionForm
from verification.models import ActivityLog
from verification.services import log_activity, record_verification_decision


@verifier_required
def admin_queue_view(request):
    """Admin / Verifier queue of all uploaded documents with search and status filter."""
    queryset = LandDocument.objects.select_related('uploaded_by', 'extracted_record').all()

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

    context = {
        'documents': page_obj,
        'page_obj': page_obj,
        'status_choices': LandDocument.Status.choices,
        'category_choices': LandDocument.Category.choices,
        'status_filter': status_filter,
        'category_filter': category_filter,
        'date_filter': date_filter,
        'search_query': search_query,
    }
    return render(request, 'admin_panel/queue.html', context)


@verifier_required
def admin_review_view(request, document_code):
    """Admin / Verifier side-by-side review, correction, and verification page."""
    document = get_object_or_404(
        LandDocument.objects.select_related('uploaded_by'),
        document_code=document_code,
    )
    record, _ = ExtractedRecord.objects.get_or_create(document=document)

    if request.method == 'POST':
        action = request.POST.get('action', 'save_fields')
        record_form = ExtractedRecordForm(
            request.POST,
            instance=record,
            editor=request.user,
        )
        decision_form = VerificationDecisionForm(request.POST)

        if action == 'save_fields' and record_form.is_valid():
            record = record_form.save()
            run_validation_for_record(record)
            log_activity(
                actor=request.user,
                action='RECORD_CORRECTED',
                entity_type='LandDocument',
                entity_id=document.document_code,
                details='Admin updated structured fields and re-ran validation.',
            )
            messages.success(request, 'Extracted fields updated and validation re-run.')
            return redirect('verification:review', document_code=document.document_code)

        if action == 'submit_decision':
            if record_form.is_valid():
                record = record_form.save()
                run_validation_for_record(record)
            if decision_form.is_valid():
                record_verification_decision(
                    record=record,
                    reviewer=request.user,
                    decision=decision_form.cleaned_data['decision'],
                    comments=decision_form.cleaned_data['comments'],
                )
                messages.success(request, f'Document {document.document_code} verification saved.')
                return redirect('verification:review', document_code=document.document_code)
    else:
        record_form = ExtractedRecordForm(instance=record)
        decision_form = VerificationDecisionForm()

    validation_results = record.validation_results.all()
    verifications = record.verifications.select_related('reviewed_by').all()

    context = {
        'document': document,
        'record': record,
        'record_form': record_form,
        'decision_form': decision_form,
        'validation_results': validation_results,
        'verifications': verifications,
    }
    return render(request, 'admin_panel/review.html', context)


@verifier_required
def activity_log_view(request):
    """View recent administrative and user activity logs."""
    logs = ActivityLog.objects.select_related('actor').all()[:200]
    return render(request, 'admin_panel/activity_logs.html', {'logs': logs})
