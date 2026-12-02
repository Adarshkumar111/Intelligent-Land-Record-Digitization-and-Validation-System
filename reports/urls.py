from django.urls import path

from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.report_index_view, name='index'),
    path('export/csv/', views.export_csv_view, name='export_csv'),
    path('document/<str:document_code>/pdf/', views.document_pdf_view, name='document_pdf'),
]
