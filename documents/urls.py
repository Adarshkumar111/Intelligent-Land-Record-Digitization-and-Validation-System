from django.urls import path

from . import views

app_name = 'documents'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('upload/', views.document_upload_view, name='upload'),
    path('documents/', views.document_list_view, name='list'),
    path('documents/<str:document_code>/', views.document_detail_view, name='detail'),
    path('documents/<str:document_code>/file/', views.document_file_view, name='file'),
    path('documents/<str:document_code>/delete/', views.document_delete_view, name='delete'),
    path('documents/<str:document_code>/retry-ocr/', views.retry_ocr_view, name='retry_ocr'),
]
