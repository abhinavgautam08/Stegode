from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from django.views.generic import RedirectView

from graphene_django.views import GraphQLView
from django.views.decorators.csrf import csrf_exempt
from accounts.decorators import admin_required
from accounts.views import user_profile_by_username

urlpatterns = [
    path('admin/admin_interface/theme/', RedirectView.as_view(url='/admin/accounts/sitesettings/1/change/', permanent=False)),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('chat/', include('chat.urls')),
    path('hub/', include('hub.urls')),
    path('meetings/', include('meetings.urls')),
    path("ql", csrf_exempt(admin_required(GraphQLView.as_view(graphiql=True)))),
    
    # Serve media files even when DEBUG=False (lightweight single-process hosting)
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    
    # Blog URLs
    path('', include('blog.urls')),
    
    # Custom user URL pattern - must be last to avoid conflicts
    path('<str:username>/', user_profile_by_username, name='user_profile_by_username'),
]

# Serve static files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
