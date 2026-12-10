from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts.models import UserProfile


profile_admin = admin.site.get_model_admin(UserProfile)
legacy_profile_urls = []
for route in profile_admin.urls:
    legacy_name = route.name
    if legacy_name:
        legacy_name = legacy_name.replace('accounts_', 'home_', 1)
    legacy_profile_urls.append(path(str(route.pattern), route.callback, name=legacy_name))

admin_urls = [path('home/userprofile/', include(legacy_profile_urls))]
admin_urls.extend(admin.site.get_urls())

urlpatterns = [
    path('', include('accounts.urls')),
    path('', include('listings.urls')),
    path('admin/', (admin_urls, 'admin', admin.site.name)),
    path('', include('chat.urls')),
    path('', include('rental_assistant.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
