# Lightweight Model Context Protocol (MCP) server for Stegode.
# Uses JSON-RPC 2.0 over HTTP so AI agents (Antigravity, Claude, Cursor, Codex)
# can query Stegode and — with a Bearer token — create posts, issues, and PRs.

import json

from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from accounts.models import CustomUser
from blog.models import BlogPost, Comment
from hub.models import Issue, PullRequest, Repository
from utils.rate_limit import get_client_ip, is_rate_limited
from .api_views import _get_token_user

MCP_PROTOCOL_VERSION = "2024-11-05"
MCP_RATE_LIMIT = 60
MCP_WINDOW_SECONDS = 60

MCP_TOOLS = [
    {
        "name": "get_stats",
        "description": "Get public platform counts (posts, repos, active members, comments).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_posts",
        "description": "List or search latest public blog posts on Stegode.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional search keyword."},
                "limit": {"type": "integer", "description": "Max items (1-50).", "default": 10},
            },
        },
    },
    {
        "name": "list_repos",
        "description": "List or search public repositories in Stegode Dev Hub.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional name, description, or language."},
                "limit": {"type": "integer", "description": "Max items (1-50).", "default": 20},
            },
        },
    },
    {
        "name": "get_user",
        "description": "Get public profile details for a Stegode username (no email/phone/IP).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "username": {"type": "string", "description": "Stegode username."},
            },
            "required": ["username"],
        },
    },
    {
        "name": "create_post",
        "description": "Publish a new blog post (requires Authorization: Bearer <token>).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "privacy": {"type": "string", "enum": ["public", "private"], "default": "public"},
            },
            "required": ["title", "content"],
        },
    },
    {
        "name": "open_issue",
        "description": "Open an issue in a Stegode Dev Hub repo (requires Bearer token).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner username."},
                "repo_slug": {"type": "string", "description": "Repository slug."},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "label": {"type": "string", "enum": ["bug", "feature", "enhancement", "question"], "default": "feature"},
            },
            "required": ["owner", "repo_slug", "title"],
        },
    },
    {
        "name": "open_pr",
        "description": "Open a Pull Request in a Stegode Dev Hub repo (requires Bearer token).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner username."},
                "repo_slug": {"type": "string", "description": "Repository slug."},
                "title": {"type": "string"},
                "file_path": {"type": "string"},
                "proposed_content": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["owner", "repo_slug", "title", "file_path", "proposed_content"],
        },
    },
]


def _rpc_result(req_id, result):
    return JsonResponse({"jsonrpc": "2.0", "id": req_id, "result": result})


def _rpc_error(req_id, code, message, status=200):
    return JsonResponse({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}, status=status)


def _tool_text(data, is_error=False):
    return {
        "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
        "isError": is_error,
    }


def _call_tool(request, name, args):
    if name == "get_stats":
        return _tool_text({
            "public_posts": BlogPost.objects.filter(privacy="public").count(),
            "public_repos": Repository.objects.filter(visibility="public").count(),
            "members": CustomUser.objects.filter(is_active=True).count(),
            "comments": Comment.objects.filter(post__privacy="public").count(),
        })

    if name == "list_posts":
        query = str(args.get("query", "")).strip()
        try:
            limit = max(1, min(int(args.get("limit", 10)), 50))
        except (TypeError, ValueError):
            limit = 10
        qs = BlogPost.objects.filter(privacy="public").select_related("author").annotate(likes_count=Count("likes")).order_by("-created_at")
        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(content__icontains=query))
        return _tool_text([
            {
                "title": p.title,
                "slug": p.slug,
                "author": p.author.username,
                "likes": p.likes_count,
                "excerpt": p.content[:180],
                "url": request.build_absolute_uri(f"/post/{p.slug}/"),
            }
            for p in qs[:limit]
        ])

    if name == "list_repos":
        query = str(args.get("query", "")).strip()
        try:
            limit = max(1, min(int(args.get("limit", 20)), 50))
        except (TypeError, ValueError):
            limit = 20
        qs = Repository.objects.filter(visibility="public").select_related("owner").annotate(
            files_count=Count("files", distinct=True),
            open_issues=Count("issues", filter=Q(issues__status="open"), distinct=True),
        ).order_by("-created_at")
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(language__icontains=query))
        return _tool_text([
            {
                "owner": r.owner.username,
                "name": r.name,
                "slug": r.slug,
                "language": r.language,
                "files_count": r.files_count,
                "open_issues": r.open_issues,
                "url": request.build_absolute_uri(f"/hub/{r.owner.username}/{r.slug}/"),
            }
            for r in qs[:limit]
        ])

    if name == "get_user":
        username = str(args.get("username", "")).strip().lstrip("@")
        user = CustomUser.objects.filter(username__iexact=username, is_active=True).first()
        if not user:
            return _tool_text({"error": "User not found."}, is_error=True)
        return _tool_text({
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role_name,
            "joined": user.date_joined.isoformat(),
            "public_posts_count": BlogPost.objects.filter(author=user, privacy="public").count(),
            "social_links": user.social_links(),
            "profile_url": request.build_absolute_uri(f"/{user.username}/"),
        })

    # Write tools require a valid Bearer token from POST /api/auth/login/
    user = _get_token_user(request)
    if not user:
        return _tool_text({"error": "Missing or invalid Bearer token."}, is_error=True)

    if name == "create_post":
        title = str(args.get("title", "")).strip()
        content = str(args.get("content", "")).strip()
        privacy = str(args.get("privacy", "public")).strip()
        if privacy not in ("public", "private"):
            privacy = "public"
        if not title or not content:
            return _tool_text({"error": "title and content are required."}, is_error=True)
        post = BlogPost.objects.create(author=user, title=title[:200], content=content, privacy=privacy)
        return _tool_text({
            "id": post.id,
            "title": post.title,
            "slug": post.slug,
            "url": request.build_absolute_uri(f"/post/{post.slug}/"),
        })

    if name == "open_issue":
        owner = str(args.get("owner", "")).strip()
        repo_slug = str(args.get("repo_slug", "")).strip()
        title = str(args.get("title", "")).strip()
        body = str(args.get("body", "")).strip()
        label = str(args.get("label", "feature")).strip()
        if label not in ("bug", "feature", "enhancement", "question"):
            label = "feature"
        repo = Repository.objects.select_related("owner").filter(owner__username=owner, slug=repo_slug).first()
        if not repo or (repo.visibility == "private" and repo.owner != user):
            return _tool_text({"error": "Repository not found."}, is_error=True)
        if not title:
            return _tool_text({"error": "title is required."}, is_error=True)
        issue = Issue.objects.create(repo=repo, author=user, title=title[:200], body=body, label=label)
        return _tool_text({
            "id": issue.id,
            "title": issue.title,
            "status": issue.status,
            "url": request.build_absolute_uri(f"/hub/{owner}/{repo_slug}/?tab=issues"),
        })

    if name == "open_pr":
        owner = str(args.get("owner", "")).strip()
        repo_slug = str(args.get("repo_slug", "")).strip()
        title = str(args.get("title", "")).strip()
        file_path = str(args.get("file_path", "")).strip().lstrip("/")
        proposed_content = str(args.get("proposed_content", ""))
        description = str(args.get("description", "")).strip()
        repo = Repository.objects.select_related("owner").filter(owner__username=owner, slug=repo_slug).first()
        if not repo or (repo.visibility == "private" and repo.owner != user):
            return _tool_text({"error": "Repository not found."}, is_error=True)
        if not title or not file_path:
            return _tool_text({"error": "title and file_path are required."}, is_error=True)
        pr = PullRequest.objects.create(
            repo=repo,
            author=user,
            title=title[:200],
            description=description,
            file_path=file_path[:255],
            proposed_content=proposed_content,
        )
        return _tool_text({
            "id": pr.id,
            "title": pr.title,
            "status": pr.status,
            "url": request.build_absolute_uri(f"/hub/{owner}/{repo_slug}/pulls/{pr.pk}/"),
        })

    return None


@csrf_exempt
def mcp_endpoint(request):
    # GET returns basic server info so humans/healthchecks get a clean response.
    if request.method == "GET":
        return JsonResponse({
            "name": "stegode-mcp",
            "version": "1.0.0",
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "transport": "streamable-http",
            "tools": [t["name"] for t in MCP_TOOLS],
        })

    if request.method != "POST":
        return JsonResponse({"error": "Use POST with JSON-RPC 2.0."}, status=405)

    if is_rate_limited("mcp", get_client_ip(request), limit=MCP_RATE_LIMIT, window_seconds=MCP_WINDOW_SECONDS):
        return _rpc_error(None, -32000, "Rate limit exceeded. Max 60 requests per minute.", status=429)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _rpc_error(None, -32700, "Parse error: invalid JSON.", status=400)

    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return _rpc_error(payload.get("id") if isinstance(payload, dict) else None, -32600, "Invalid JSON-RPC request.", status=400)

    req_id = payload.get("id")
    method = payload.get("method", "")
    params = payload.get("params") or {}

    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "stegode-mcp", "version": "1.0.0"},
        })

    if method == "notifications/initialized":
        return JsonResponse({}, status=202)

    if method == "ping":
        return _rpc_result(req_id, {})

    if method == "tools/list":
        return _rpc_result(req_id, {"tools": MCP_TOOLS})

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return _rpc_error(req_id, -32602, "Tool arguments must be an object.")
        result = _call_tool(request, name, args)
        if result is None:
            return _rpc_error(req_id, -32601, f"Unknown tool: {name}")
        return _rpc_result(req_id, result)

    return _rpc_error(req_id, -32601, f"Method not found: {method}")
