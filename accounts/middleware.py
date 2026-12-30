from ipware import get_client_ip
import ipaddress
import requests
from django.conf import settings
from django.core.cache import cache

SKIP_PREFIXES = (
    '/static/',
    '/media/',
    '/favicon.ico',
    '/api/',
    '/accounts/qr-login/status/',
)


class IPTrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path.startswith(SKIP_PREFIXES) or path.endswith('/messages/') or path.endswith('/signal/'):
            request.client_ip = None
            request.client_location = None
            return self.get_response(request)

        # Process request: Get IP address
        client_ip, is_routable = get_client_ip(request)
        
        # Store IP in request for later use in views
        request.client_ip = client_ip
        # Only call external geolocation API on account actions (login/register) to avoid blocking normal pages
        needs_geo = path.startswith('/accounts/') and client_ip and is_routable and not self._is_private_ip(client_ip)
        request.client_location = self.get_location(client_ip) if needs_geo else None
        
        # Continue processing
        response = self.get_response(request)
        return response

    def _is_private_ip(self, ip_address):
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            return ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved
        except ValueError:
            return True
    
    def get_location(self, ip_address):
        """Get location information from IP address using a cached geolocation API lookup"""
        cache_key = f"geo_ip:{ip_address}"
        cached = cache.get(cache_key)
        if cached is not None:
            return cached or None

        try:
            api_key = getattr(settings, 'GEOLOCATION_API_KEY', None)
            if api_key:
                url = f"https://ipinfo.io/{ip_address}?token={api_key}"
            else:
                url = f"https://ipinfo.io/{ip_address}/json"

            response = requests.get(url, timeout=1.5)
            if response.status_code == 200:
                data = response.json()
                location = f"{data.get('city', '')}, {data.get('region', '')}, {data.get('country', '')}".strip(', ')
                cache.set(cache_key, location, 86400)  # Cache 24h
                return location or None

            cache.set(cache_key, '', 3600)
            return None
        except Exception:
            cache.set(cache_key, '', 600)
            return None