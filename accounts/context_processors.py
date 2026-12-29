from django.core.cache import cache

from .models import Notification, SiteSettings


def notifications(request):
    unread_notifications_count = 0
    if request.user.is_authenticated and not request.path.startswith('/admin/'):
        cache_key = f'unread_notif:{request.user.pk}'
        cached = cache.get(cache_key)
        if cached is None:
            cached = Notification.objects.filter(recipient=request.user, is_read=False).count()
            cache.set(cache_key, cached, timeout=20)
        unread_notifications_count = cached
    return {
        'unread_notifications_count': unread_notifications_count,
        'site_settings': SiteSettings.load(),
    }