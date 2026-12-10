from django.contrib.auth import views as auth_views
from django.urls import path

from . import inbox, views

urlpatterns = [
    path('chats/', inbox.inbox_page, {'panel': 'chats'}, name='chats'),
    path('notifications/', inbox.inbox_page, {'panel': 'notifications'}, name='notifications'),
    path('notifications/read/', inbox.mark_notifications_read, name='mark_notifications_read'),
    path('notifications/<str:kind>/<int:pk>/', inbox.open_notification, name='open_notification'),
    path('activity/', inbox.activity, name='inbox_activity'),
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin/toggle-user/<int:pk>/', views.toggle_user_status, name='toggle_user_status'),
]
