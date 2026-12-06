from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.decorators import verifier_required
from documents.models import LandDocument
from validation.models import ValidationResult
from verification.models import ActivityLog

User = get_user_model()

PENDING_STATUSES = [
    LandDocument.Status.UPLOADED,
    LandDocument.Status.PROCESSING,
    LandDocument.Status.EXTRACTED,
    LandDocument.Status.VALIDATION_COMPLETED,
    LandDocument.Status.PENDING_REVIEW,
    LandDocument.Status.NEEDS_REVIEW,
]

NON_OCR_COMPLETED_STATUSES = [
    LandDocument.Status.UPLOADED,
    LandDocument.Status.PROCESSING,
    LandDocument.Status.OCR_FAILED,
]


def _status_chart_data(documents):
    status_counts = {
        row['status']: row['total']
        for row in documents.values('status').annotate(total=Count('id'))
    }
    return {
        'labels': [label for _, label in LandDocument.Status.choices],
        'data': [
            status_counts.get(status, 0)
            for status, _ in LandDocument.Status.choices
        ],
    }


def _daily_upload_chart_data(documents):
    today = timezone.localdate()
    first_day = today - timedelta(days=6)
    daily_counts = {
        row['day']: row['total']
        for row in documents.filter(
            upload_date__date__range=(first_day, today)
        )
        .annotate(day=TruncDate('upload_date'))
        .values('day')
        .annotate(total=Count('id'))
    }
    days = [first_day + timedelta(days=offset) for offset in range(7)]
    return {
        'labels': [day.strftime('%a') for day in days],
        'data': [daily_counts.get(day, 0) for day in days],
    }


@login_required
def dashboard_home_view(request):
    """Route to Admin Dashboard for verifiers or User Dashboard for normal users."""
    if request.user.is_verifier:
        return redirect('dashboard:admin_dashboard')
    return redirect('dashboard:user_dashboard')


@login_required
def user_dashboard_view(request):
    """Normal User Dashboard scoped strictly to the logged-in user's documents and activity."""
    user_docs = LandDocument.objects.select_related('extracted_record').filter(
        uploaded_by=request.user
    )

    total_docs = user_docs.count()
    ocr_completed = user_docs.exclude(status__in=NON_OCR_COMPLETED_STATUSES).count()
    pending_docs = user_docs.filter(status__in=PENDING_STATUSES).count()
    verified_docs = user_docs.filter(status=LandDocument.Status.VERIFIED).count()
    rejected_docs = user_docs.filter(status=LandDocument.Status.REJECTED).count()
    ocr_failed_docs = user_docs.filter(status=LandDocument.Status.OCR_FAILED).count()

    stats = {
        'total_uploaded': total_docs,
        'ocr_completed': ocr_completed,
        'pending': pending_docs,
        'verified': verified_docs,
        'rejected': rejected_docs,
        'ocr_failed': ocr_failed_docs,
    }

    # Status overview percentages for visual breakdown
    denom = total_docs or 1
    status_overview = [
        ('Verified', verified_docs, round(verified_docs * 100 / denom), 'bg-success'),
        ('Pending / In Review', pending_docs, round(pending_docs * 100 / denom), 'bg-warning'),
        ('Rejected', rejected_docs, round(rejected_docs * 100 / denom), 'bg-danger'),
        ('OCR Failed', ocr_failed_docs, round(ocr_failed_docs * 100 / denom), 'bg-secondary'),
    ]

    paginator = Paginator(user_docs, 5)
    page_obj = paginator.get_page(request.GET.get('page'))

    recent_activity = ActivityLog.objects.filter(actor=request.user)[:8]

    return render(
        request,
        'dashboard/user_dashboard.html',
        {
            'stats': stats,
            'status_overview': status_overview,
            'status_chart': _status_chart_data(user_docs),
            'uploads_chart': _daily_upload_chart_data(user_docs),
            'page_obj': page_obj,
            'recent_activity': recent_activity,
        },
    )


@verifier_required
def admin_dashboard_view(request):
    """Admin Dashboard showing system-wide user, document, validation, and activity data."""
    all_docs = LandDocument.objects.select_related('uploaded_by', 'extracted_record')

    stats = {
        'total_users': User.objects.count(),
        'total_documents': all_docs.count(),
        'ocr_processed': all_docs.exclude(status__in=NON_OCR_COMPLETED_STATUSES).count(),
        'pending_verification': all_docs.filter(status__in=PENDING_STATUSES).count(),
        'verified': all_docs.filter(status=LandDocument.Status.VERIFIED).count(),
        'rejected': all_docs.filter(status=LandDocument.Status.REJECTED).count(),
        'validation_error_records': all_docs.filter(
            extracted_record__validation_results__result_status__in=[
                ValidationResult.ResultStatus.MISSING,
                ValidationResult.ResultStatus.INVALID,
                ValidationResult.ResultStatus.REVIEW_REQUIRED,
                ValidationResult.ResultStatus.POSSIBLE_DUPLICATE,
            ]
        )
        .distinct()
        .count(),
    }
    status_chart = _status_chart_data(all_docs)
    uploads_chart = _daily_upload_chart_data(all_docs)
    category_counts = {
        row['category']: row['total']
        for row in all_docs.values('category').annotate(total=Count('id'))
    }
    category_chart = {
        'labels': [label for _, label in LandDocument.Category.choices],
        'data': [
            category_counts.get(category, 0)
            for category, _ in LandDocument.Category.choices
        ],
    }

    recent_paginator = Paginator(all_docs, 5)
    recent_page_obj = recent_paginator.get_page(request.GET.get('recent_page'))

    pending_qs = all_docs.filter(status__in=PENDING_STATUSES)
    pending_paginator = Paginator(pending_qs, 5)
    pending_page_obj = pending_paginator.get_page(request.GET.get('pending_page'))

    recent_users = User.objects.order_by('-date_joined')[:6]
    recent_activities = ActivityLog.objects.select_related('actor')[:8]

    return render(
        request,
        'dashboard/admin_dashboard.html',
        {
            'stats': stats,
            'status_chart': status_chart,
            'uploads_chart': uploads_chart,
            'category_chart': category_chart,
            'recent_page_obj': recent_page_obj,
            'pending_page_obj': pending_page_obj,
            'recent_users': recent_users,
            'recent_activities': recent_activities,
        },
    )


@verifier_required
def admin_users_view(request):
    """Admin view listing all registered users with pagination."""
    users_qs = User.objects.all().order_by('-date_joined')
    paginator = Paginator(users_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'dashboard/user_list.html', {'page_obj': page_obj, 'users': page_obj})
