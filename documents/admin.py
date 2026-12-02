from django.contrib import admin

from .models import ExtractedRecord, LandDocument


@admin.register(LandDocument)
class LandDocumentAdmin(admin.ModelAdmin):
    list_display = ('document_code', 'category', 'file_type', 'status', 'uploaded_by', 'upload_date')
    list_filter = ('status', 'category', 'file_type')
    search_fields = ('document_code', 'original_filename', 'uploaded_by__username')


@admin.register(ExtractedRecord)
class ExtractedRecordAdmin(admin.ModelAdmin):
    list_display = ('document', 'owner_name', 'khasra_number', 'khata_number', 'village', 'area', 'area_unit')
    search_fields = ('document__document_code', 'owner_name', 'khasra_number', 'village')
