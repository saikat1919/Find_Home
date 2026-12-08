from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


from accounts.models import UserProfile

profile_admin = admin.site.get_model_admin(UserProfile)
legacy_profile_urls = [
    path(str(route.pattern), route.callback,
         name=route.name.replace('accounts_', 'home_', 1) if route.name else None)
    for route in profile_admin.urls
]
admin_urls = [path('home/userprofile/', include(legacy_profile_urls)), *admin.site.get_urls()]

urlpatterns = [
    path('admin/', (admin_urls, 'admin', admin.site.name)),
    path('', include('accounts.urls')),
    path('', include('listings.urls')),
    path('', include('chat.urls')),
    path('', include('rental_assistant.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
