from django.urls import path

from . import views

urlpatterns = [
    path('rental-assistant/', views.rental_assistant, name='rental_assistant'),
]
