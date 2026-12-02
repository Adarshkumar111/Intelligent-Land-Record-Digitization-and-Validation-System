from django.db import transaction

from documents.models import ExtractedRecord, LandDocument
from verification.models import ActivityLog, Verification


def log_activity(actor, action: str, entity_type: str, entity_id: str, details: str = ''):
    """Record an entry in the ActivityLog table."""
    return ActivityLog.objects.create(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details,
    )


@transaction.atomic
def record_verification_decision(
    record: ExtractedRecord,
    reviewer,
    decision: str,
    comments: str = '',
) -> Verification:
    """Save an administrative verification decision and update the document status."""
    verification = Verification.objects.create(
        record=record,
        reviewed_by=reviewer,
        decision=decision,
        comments=comments,
    )

    status_map = {
        Verification.Decision.VERIFIED: LandDocument.Status.VERIFIED,
        Verification.Decision.REJECTED: LandDocument.Status.REJECTED,
        Verification.Decision.NEEDS_REVIEW: LandDocument.Status.NEEDS_REVIEW,
    }
    doc = record.document
    doc.status = status_map.get(decision, LandDocument.Status.PENDING_REVIEW)
    doc.save(update_fields=['status'])

    log_activity(
        actor=reviewer,
        action=f'DOCUMENT_{decision}',
        entity_type='LandDocument',
        entity_id=doc.document_code,
        details=comments or f'Status updated to {doc.get_status_display()}',
    )
    return verification
