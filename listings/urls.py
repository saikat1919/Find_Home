from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('create-listing/', views.create_listing, name='create_listing'),
    path('listing/<int:pk>/', views.listing_detail, name='listing_detail'),
    path('listing/<int:pk>/save/', views.save_listing, name='save_listing'),
    path('listing/<int:pk>/interest/', views.show_interest, name='show_interest'),
    path('listing/<int:pk>/comment/', views.add_comment, name='add_comment'),
    path('listing/<int:pk>/update-status/', views.update_listing_status, name='update_listing_status'),
    path('listing/<int:pk>/report/', views.report_listing, name='report_listing'),
    path('admin/report/<int:pk>/resolve/', views.admin_resolve_report, name='resolve_report'),
]
