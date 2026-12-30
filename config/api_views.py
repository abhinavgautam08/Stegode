# Public & token-auth JSON API.
# Read endpoints share only public fields (no emails, phones, IPs, or private items).
# All endpoints are limited to 60 requests/min per IP.

import json

from django.contrib.auth import authenticate
from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from accounts.models import CustomUser, PersonalAccessToken
from blog.models import BlogPost, Comment
from hub.models import Repository
from utils.rate_limit import clear_rate_limit, get_client_ip, is_rate_limited

API_RATE_LIMIT = 60
API_WINDOW_SECONDS = 60
API_TOKEN_MAX_AGE = 60 * 60 * 24 * 7  # 7 days
_token_signer = TimestampSigner(salt='stegode-api-token-v1')


def _make_api_token(user):
    # Sign a 7-day Bearer token with Django's SECRET_KEY.
    return _token_signer.sign(str(user.pk))


def _get_token_user(request):
    # Look up the user from `Authorization: Bearer <token>`.
    # Supports both Personal Access Tokens (`stg_...`) and signed 7-day tokens.
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return None
    raw_token = auth_header[7:].strip()
    if not raw_token:
        return None

    if raw_token.startswith('stg_'):
        token_hash = PersonalAccessToken.hash_token(raw_token)
        pat = PersonalAccessToken.objects.select_related('user').filter(token_hash=token_hash).first()
        if not pat or not pat.user.is_active or pat.user.is_suspended:
            return None
        pat.last_used_at = timezone.now()
        pat.save(update_fields=['last_used_at'])
        request.api_token_scope = pat.scope
        return pat.user

    try:
        user_id = _token_signer.unsign(raw_token, max_age=API_TOKEN_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    request.api_token_scope = 'write'
    return CustomUser.objects.filter(pk=user_id, is_active=True, is_suspended=False).first()


def _parse_json_body(request):
    try:
        return json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return None


def _check_limit(request):
    # Return 429 if this IP hit the per-minute limit.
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
    if getattr(request, 'api_token_scope', 'write') == 'read':
        return JsonResponse({'error': 'Read-only token cannot create posts.'}, status=403)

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


def _with_cors(response):
    response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
    response['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    return response


def api_openapi(request):
    """Dynamic OpenAPI 3.1 schema for ChatGPT Actions and other AI platforms."""
    if request.method == 'OPTIONS':
        return _with_cors(JsonResponse({}))

    origin = request.build_absolute_uri('/').rstrip('/')
    schema = {
        'openapi': '3.1.0',
        'info': {
            'title': 'Stegode API',
            'version': '1.0.0',
            'description': (
                'Community developer platform API for Stegode — public stats, blog posts, '
                'Dev Hub repositories, public user profiles, and authenticated post publishing.'
            ),
        },
        'servers': [{'url': origin, 'description': 'Stegode server'}],
        'components': {
            'securitySchemes': {
                'BearerAuth': {
                    'type': 'http',
                    'scheme': 'bearer',
                    'description': 'Personal Access Token (stg_...) created at /accounts/tokens/.',
                }
            }
        },
        'paths': {
            '/api/stats/': {
                'get': {
                    'operationId': 'getStats',
                    'summary': 'Get public Stegode platform counts',
                    'security': [],
                    'responses': {
                        '200': {
                            'description': 'Public counts for posts, repos, members, and comments.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        }
                    },
                }
            },
            '/api/posts/': {
                'get': {
                    'operationId': 'listPosts',
                    'summary': 'List or search latest public blog posts',
                    'security': [],
                    'parameters': [
                        {
                            'name': 'limit',
                            'in': 'query',
                            'required': False,
                            'schema': {'type': 'integer', 'minimum': 1, 'maximum': 50, 'default': 10},
                            'description': 'Maximum number of posts to return.',
                        },
                        {
                            'name': 'q',
                            'in': 'query',
                            'required': False,
                            'schema': {'type': 'string'},
                            'description': 'Search keyword matching title or content.',
                        },
                    ],
                    'responses': {
                        '200': {
                            'description': 'List of public blog posts.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        }
                    },
                }
            },
            '/api/posts/create/': {
                'post': {
                    'operationId': 'createPost',
                    'summary': 'Publish a new blog post as the authenticated user',
                    'security': [{'BearerAuth': []}],
                    'requestBody': {
                        'required': True,
                        'content': {
                            'application/json': {
                                'schema': {
                                    'type': 'object',
                                    'required': ['title', 'content'],
                                    'properties': {
                                        'title': {'type': 'string', 'maxLength': 200},
                                        'content': {'type': 'string'},
                                        'privacy': {
                                            'type': 'string',
                                            'enum': ['public', 'private'],
                                            'default': 'public',
                                        },
                                    },
                                }
                            }
                        },
                    },
                    'responses': {
                        '201': {
                            'description': 'Created blog post.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        },
                        '401': {'description': 'Missing or invalid Bearer token.'},
                        '403': {'description': 'Read-only token cannot create posts.'},
                    },
                }
            },
            '/api/repos/': {
                'get': {
                    'operationId': 'listRepos',
                    'summary': 'List or search public Dev Hub repositories',
                    'security': [],
                    'parameters': [
                        {
                            'name': 'limit',
                            'in': 'query',
                            'required': False,
                            'schema': {'type': 'integer', 'minimum': 1, 'maximum': 50, 'default': 20},
                            'description': 'Maximum number of repositories to return.',
                        },
                        {
                            'name': 'q',
                            'in': 'query',
                            'required': False,
                            'schema': {'type': 'string'},
                            'description': 'Search keyword matching name, description, or language.',
                        },
                    ],
                    'responses': {
                        '200': {
                            'description': 'List of public repositories.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        }
                    },
                }
            },
            '/api/users/{username}/': {
                'get': {
                    'operationId': 'getUserProfile',
                    'summary': 'Get safe public profile fields for a username',
                    'security': [],
                    'parameters': [
                        {
                            'name': 'username',
                            'in': 'path',
                            'required': True,
                            'schema': {'type': 'string'},
                            'description': 'Stegode username.',
                        }
                    ],
                    'responses': {
                        '200': {
                            'description': 'Public profile summary.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        },
                        '404': {'description': 'User not found.'},
                    },
                }
            },
            '/api/auth/me/': {
                'get': {
                    'operationId': 'getMe',
                    'summary': 'Get the authenticated user profile',
                    'security': [{'BearerAuth': []}],
                    'responses': {
                        '200': {
                            'description': 'Authenticated user info.',
                            'content': {'application/json': {'schema': {'type': 'object'}}},
                        },
                        '401': {'description': 'Missing or invalid Bearer token.'},
                    },
                }
            },
        },
    }
    return _with_cors(JsonResponse(schema))


def api_ai_plugin(request):
    """AI plugin manifest for ChatGPT and OpenAPI-compatible AI platforms."""
    if request.method == 'OPTIONS':
        return _with_cors(JsonResponse({}))

    origin = request.build_absolute_uri('/').rstrip('/')
    manifest = {
        'schema_version': 'v1',
        'name_for_human': 'Stegode',
        'name_for_model': 'stegode',
        'description_for_human': 'Browse Stegode posts, Dev Hub repositories, stats, and profiles — or publish posts with your token.',
        'description_for_model': (
            'Use Stegode to read public platform stats, search blog posts, search Dev Hub repositories, '
            'and look up public user profiles. With a Bearer Personal Access Token (stg_...), you can '
            'also read the authenticated user profile and publish blog posts.'
        ),
        'auth': {
            'type': 'user_http',
            'authorization_type': 'bearer',
        },
        'api': {
            'type': 'openapi',
            'url': f'{origin}/openapi.json',
            'is_user_authenticated': False,
        },
        'logo_url': 'https://github.com/abhinavgautam08.png?size=200',
        'contact_email': 'abhinava8mar@gmail.com',
        'legal_info_url': f'{origin}/api/',
    }
    return _with_cors(JsonResponse(manifest))
