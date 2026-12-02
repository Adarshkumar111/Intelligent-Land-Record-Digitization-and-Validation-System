from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('dashboard/', include('dashboard.urls')),
    path('verification/', include('verification.urls')),
    path('reports/', include('reports.urls')),
    path('', include('documents.urls')),
]
