from django.urls import path

from . import views

app_name = 'verification'

urlpatterns = [
    path('queue/', views.admin_queue_view, name='queue'),
    path('review/<str:document_code>/', views.admin_review_view, name='review'),
    path('logs/', views.activity_log_view, name='logs'),
]
