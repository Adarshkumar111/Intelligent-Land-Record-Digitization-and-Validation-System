from django.contrib import admin

from .models import ActivityLog, Verification


@admin.register(Verification)
class VerificationAdmin(admin.ModelAdmin):
    list_display = ('record', 'decision', 'reviewed_by', 'reviewed_at')
    list_filter = ('decision', 'reviewed_at')


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor', 'action', 'entity_type', 'entity_id')
    list_filter = ('action', 'entity_type')
    search_fields = ('entity_id', 'details')
