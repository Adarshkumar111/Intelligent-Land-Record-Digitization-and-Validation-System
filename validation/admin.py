from django.contrib import admin

from .models import ValidationResult


@admin.register(ValidationResult)
class ValidationResultAdmin(admin.ModelAdmin):
    list_display = ('record', 'field_name', 'rule_code', 'result_status', 'checked_at')
    list_filter = ('result_status', 'field_name')
    search_fields = ('record__document__document_code', 'message')
