"""
Public read-only JSON API for Stegode.

Only safe, public data is returned (no emails, phones, IPs, private posts,
or private repositories). All JSON endpoints share a simple rate limit of
60 requests per minute per IP.
"""

import json

from django.contrib.auth import authenticate
from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt

from accounts.models import CustomUser
from blog.models import BlogPost, Comment
from hub.models import Repository
from utils.rate_limit import clear_rate_limit, get_client_ip, is_rate_limited

API_RATE_LIMIT = 60
API_WINDOW_SECONDS = 60
API_TOKEN_MAX_AGE = 60 * 60 * 24 * 7  # 7 days
_token_signer = TimestampSigner(salt='stegode-api-token-v1')


def _make_api_token(user):
    """Create a signed Bearer token for an authenticated user."""
    return _token_signer.sign(str(user.pk))


def _get_token_user(request):
    """Read `Authorization: Bearer <token>` and return the active user or None."""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return None
    raw_token = auth_header[7:].strip()
    if not raw_token:
        return None
    try:
        user_id = _token_signer.unsign(raw_token, max_age=API_TOKEN_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    return CustomUser.objects.filter(pk=user_id, is_active=True, is_suspended=False).first()


def _parse_json_body(request):
    try:
        return json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None


def _check_limit(request):
    """Return a 429 JSON response when an IP exceeds the API rate limit."""
    if is_rate_limited('public_api', get_client_ip(request), limit=API_RATE_LIMIT, window_seconds=API_WINDOW_SECONDS):
        return JsonResponse(
            {'error': 'Rate limit exceeded. Max 60 requests per minute.'},
            status=429,
        )
    return None


def _parse_limit(request, default=10, maximum=50):
    try:
        value = int(request.GET.get('limit', default))
    except ValueError:
        return default
    return max(1, min(value, maximum))


def api_docs(request):
    """Interactive Public API documentation page."""
    return render(request, 'api/docs.html', {
        'base_url': request.build_absolute_uri('/api/'),
        'rate_limit': API_RATE_LIMIT,
    })


def api_stats(request):
    """Return cached public counts for Stegode."""
    blocked = _check_limit(request)
    if blocked:
        return blocked

    data = cache.get('public_api_stats_v1')
    if data is None:
        data = {
            'public_posts': BlogPost.objects.filter(privacy='public').count(),
            'public_repos': Repository.objects.filter(visibility='public').count(),
            'members': CustomUser.objects.filter(is_active=True).count(),
            'comments': Comment.objects.filter(post__privacy='public').count(),
        }
        cache.set('public_api_stats_v1', data, timeout=300)
    return JsonResponse(data)


def api_posts(request):
    """List latest public blog posts."""
    blocked = _check_limit(request)
    if blocked:
        return blocked

    limit = _parse_limit(request, default=10)
    query = request.GET.get('q', '').strip()

    qs = (
        BlogPost.objects.filter(privacy='public')
        .select_related('author')
        .annotate(likes_count=Count('likes'))
        .order_by('-created_at')
    )
    if query:
        qs = qs.filter(Q(title__icontains=query) | Q(content__icontains=query))

    posts = [
        {
            'title': p.title,
            'slug': p.slug,
            'excerpt': p.content[:180],
            'author': p.author.username,
            'likes': p.likes_count,
            'created_at': p.created_at.isoformat(),
            'url': request.build_absolute_uri(f'/post/{p.slug}/'),
        }
        for p in qs[:limit]
    ]
    return JsonResponse({'count': len(posts), 'results': posts})


def api_repos(request):
    """List public Developer Hub repositories."""
    blocked = _check_limit(request)
    if blocked:
        return blocked

    limit = _parse_limit(request, default=20)
    query = request.GET.get('q', '').strip()

    qs = (
        Repository.objects.filter(visibility='public')
        .select_related('owner')
        .annotate(
            files_count=Count('files', distinct=True),
            open_issues=Count('issues', filter=Q(issues__status='open'), distinct=True),
        )
        .order_by('-created_at')
    )
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(language__icontains=query))

    repos = [
        {
            'name': r.name,
            'slug': r.slug,
            'owner': r.owner.username,
            'description': r.description,
            'language': r.language,
            'files_count': r.files_count,
            'open_issues': r.open_issues,
            'url': request.build_absolute_uri(f'/hub/{r.owner.username}/{r.slug}/'),
        }
        for r in qs[:limit]
    ]
    return JsonResponse({'count': len(repos), 'results': repos})


def api_user(request, username):
    """Return safe public profile fields for a user (never email, phone, or IP)."""
    blocked = _check_limit(request)
    if blocked:
        return blocked

    user = get_object_or_404(CustomUser, username=username, is_active=True)
    public_posts_count = BlogPost.objects.filter(author=user, privacy='public').count()

    return JsonResponse({
        'username': user.username,
        'full_name': user.full_name,
        'role': user.role_name,
        'joined': user.date_joined.isoformat(),
        'public_posts_count': public_posts_count,
        'social_links': user.social_links(),
        'profile_url': request.build_absolute_uri(f'/{user.username}/'),
    })


@csrf_exempt
def api_login(request):
    """POST /api/auth/login/ -> returns a 7-day signed Bearer token."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Use POST with JSON {username, password}.'}, status=405)

    client_ip = get_client_ip(request)
    if is_rate_limited('api_login', client_ip, limit=10, window_seconds=300):
        return JsonResponse({'error': 'Too many login attempts. Wait 5 minutes.'}, status=429)

    data = _parse_json_body(request)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON body.'}, status=400)

    username = str(data.get('username', '')).strip()
    password = str(data.get('password', ''))
    if not username or not password:
        return JsonResponse({'error': 'Username and password are required.'}, status=400)

    user = authenticate(username=username, password=password)
    if not user or not user.is_active or user.is_suspended:
        return JsonResponse({'error': 'Invalid credentials.'}, status=401)

    clear_rate_limit('api_login', client_ip)
    return JsonResponse({
        'token': _make_api_token(user),
        'token_type': 'Bearer',
        'expires_in': API_TOKEN_MAX_AGE,
        'user': {
            'id': user.id,
            'username': user.username,
            'full_name': user.full_name,
            'role': user.role_name,
        },
    })


def api_me(request):
    """GET /api/auth/me/ -> returns the authenticated user's profile."""
    blocked = _check_limit(request)
    if blocked:
        return blocked

    user = _get_token_user(request)
    if not user:
        return JsonResponse({'error': 'Missing or invalid Bearer token.'}, status=401)

    return JsonResponse({
        'id': user.id,
        'username': user.username,
        'full_name': user.full_name,
        'email': user.email,
        'role': user.role_name,
        'joined': user.date_joined.isoformat(),
        'social_links': user.social_links(),
    })


@csrf_exempt
def api_create_post(request):
    """POST /api/posts/create/ -> create a post using a Bearer token."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Use POST with JSON {title, content, privacy}.'}, status=405)

    blocked = _check_limit(request)
    if blocked:
        return blocked

    user = _get_token_user(request)
    if not user:
        return JsonResponse({'error': 'Missing or invalid Bearer token.'}, status=401)

    data = _parse_json_body(request)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid JSON body.'}, status=400)

    title = str(data.get('title', '')).strip()
    content = str(data.get('content', '')).strip()
    privacy = str(data.get('privacy', 'public')).strip()
    if privacy not in ('public', 'private'):
        privacy = 'public'

    if not title or not content:
        return JsonResponse({'error': 'Both title and content are required.'}, status=400)

    post = BlogPost.objects.create(
        author=user,
        title=title[:200],
        content=content,
        privacy=privacy,
    )
    return JsonResponse({
        'id': post.id,
        'title': post.title,
        'slug': post.slug,
        'privacy': post.privacy,
        'url': request.build_absolute_uri(f'/post/{post.slug}/'),
    }, status=201)
