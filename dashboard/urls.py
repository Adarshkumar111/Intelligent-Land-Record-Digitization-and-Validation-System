from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_home_view, name='home'),
    path('user/', views.user_dashboard_view, name='user_dashboard'),
    path('admin/', views.admin_dashboard_view, name='admin_dashboard'),
    path('users/', views.admin_users_view, name='users'),
]
