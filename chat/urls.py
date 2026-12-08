from django.urls import path

from . import views

urlpatterns = [
    path('listing/<int:pk>/chat/', views.chat_view, name='chat_view'),
    path('listing/<int:pk>/send-message/', views.send_message, name='send_message'),
]
