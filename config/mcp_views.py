# Stegode MCP Server v2.0 (JSON-RPC 2.0 over Streamable HTTP).
# Covers public read tools, authenticated user tools (Bearer token),
# and staff-only team management tools. Zero extra dependencies.

import json

from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt

from accounts.models import CustomUser, Notification, TeamMember
from blog.models import BlogPost, Comment, PostLike, SavedPost
from chat.models import Conversation, Message
from hub.models import Issue, PullRequest, RepoFile, Repository
from meetings.models import Meeting
from utils.rate_limit import get_client_ip, is_rate_limited
from .api_views import _get_token_user

MCP_PROTOCOL_VERSION = "2024-11-05"
MCP_VERSION = "2.0.0"
MCP_RATE_LIMIT = 60
MCP_WINDOW_SECONDS = 60

MCP_TOOLS = [
    # --- Public Read Tools ---
    {"name": "get_stats", "description": "Get public platform counts.", "inputSchema": {"type": "object", "properties": {}}},
    {
        "name": "list_posts",
        "description": "List or search public blog posts.",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 10}}},
    },
    {
        "name": "get_post",
        "description": "Get a blog post and its comments by slug.",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}}, "required": ["slug"]},
    },
    {
        "name": "list_repos",
        "description": "List or search public Dev Hub repositories.",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 20}}},
    },
    {
        "name": "get_repo",
        "description": "Get repository details, file paths, issue count, and PR count.",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}}, "required": ["owner", "repo_slug"]},
    },
    {
        "name": "get_file",
        "description": "Read a file's content inside a repository.",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "path": {"type": "string"}}, "required": ["owner", "repo_slug", "path"]},
    },
    {
        "name": "list_issues",
        "description": "List issues in a repository.",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "status": {"type": "string", "enum": ["open", "closed"]}}, "required": ["owner", "repo_slug"]},
    },
    {
        "name": "list_prs",
        "description": "List pull requests in a repository.",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "status": {"type": "string", "enum": ["open", "merged", "closed"]}}, "required": ["owner", "repo_slug"]},
    },
    {
        "name": "get_user",
        "description": "Get public profile details for a username (no email/phone/IP).",
        "inputSchema": {"type": "object", "properties": {"username": {"type": "string"}}, "required": ["username"]},
    },
    {"name": "list_contributors", "description": "List contributors tracked on Stegode.", "inputSchema": {"type": "object", "properties": {}}},

    # --- Authenticated User Tools (Bearer token required) ---
    {"name": "get_me", "description": "Get your own authenticated profile info (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {
        "name": "create_post",
        "description": "Create a blog post (auth).",
        "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "privacy": {"type": "string", "enum": ["public", "private"], "default": "public"}}, "required": ["title", "content"]},
    },
    {
        "name": "edit_post",
        "description": "Edit your own blog post by slug (auth).",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}, "title": {"type": "string"}, "content": {"type": "string"}, "privacy": {"type": "string", "enum": ["public", "private"]}}, "required": ["slug"]},
    },
    {
        "name": "delete_post",
        "description": "Delete your own blog post by slug (auth).",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}}, "required": ["slug"]},
    },
    {
        "name": "add_comment",
        "description": "Add a comment to a post (auth).",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}, "content": {"type": "string"}}, "required": ["slug", "content"]},
    },
    {
        "name": "toggle_like",
        "description": "Like or unlike a post (auth).",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}}, "required": ["slug"]},
    },
    {
        "name": "toggle_save",
        "description": "Bookmark or unbookmark a post (auth).",
        "inputSchema": {"type": "object", "properties": {"slug": {"type": "string"}}, "required": ["slug"]},
    },
    {"name": "list_saved_posts", "description": "List your bookmarked posts (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {
        "name": "create_repo",
        "description": "Create a new Dev Hub repository (auth).",
        "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "description": {"type": "string"}, "language": {"type": "string", "default": "Python"}, "visibility": {"type": "string", "enum": ["public", "private"], "default": "public"}}, "required": ["name"]},
    },
    {
        "name": "save_file",
        "description": "Create or update a file in your own repo (auth).",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "path": {"type": "string"}, "content": {"type": "string"}}, "required": ["owner", "repo_slug", "path", "content"]},
    },
    {
        "name": "open_issue",
        "description": "Open an issue in a repository (auth).",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "title": {"type": "string"}, "body": {"type": "string"}, "label": {"type": "string", "enum": ["bug", "feature", "enhancement", "question"], "default": "feature"}}, "required": ["owner", "repo_slug", "title"]},
    },
    {
        "name": "toggle_issue",
        "description": "Close or reopen an issue (auth, owner/author/staff).",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "issue_id": {"type": "integer"}}, "required": ["owner", "repo_slug", "issue_id"]},
    },
    {
        "name": "open_pr",
        "description": "Open a Pull Request proposing a file change (auth).",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "title": {"type": "string"}, "file_path": {"type": "string"}, "proposed_content": {"type": "string"}, "description": {"type": "string"}}, "required": ["owner", "repo_slug", "title", "file_path", "proposed_content"]},
    },
    {
        "name": "merge_pr",
        "description": "Merge an open Pull Request (auth, repo owner/staff).",
        "inputSchema": {"type": "object", "properties": {"owner": {"type": "string"}, "repo_slug": {"type": "string"}, "pr_id": {"type": "integer"}}, "required": ["owner", "repo_slug", "pr_id"]},
    },
    {"name": "list_notifications", "description": "List your recent notifications (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "mark_notifications_read", "description": "Mark all notifications as read (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_friends", "description": "List your friends (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_conversations", "description": "List your 1-to-1 chat conversations (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {
        "name": "send_message",
        "description": "Send a 1-to-1 message to another user (auth).",
        "inputSchema": {"type": "object", "properties": {"to_username": {"type": "string"}, "body": {"type": "string"}}, "required": ["to_username", "body"]},
    },
    {"name": "list_meetings", "description": "List your hosted video meetings (auth).", "inputSchema": {"type": "object", "properties": {}}},
    {
        "name": "create_meeting",
        "description": "Create a new video meeting room (auth).",
        "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}}, "required": ["title"]},
    },

    # --- Staff / Admin Tools ---
    {"name": "list_team", "description": "List employees and contributors (staff only).", "inputSchema": {"type": "object", "properties": {"member_type": {"type": "string", "enum": ["employee", "contributor"]}}}},
    {
        "name": "add_team_member",
        "description": "Add an employee or contributor (staff only).",
        "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "member_type": {"type": "string", "enum": ["employee", "contributor"], "default": "contributor"}, "role_title": {"type": "string"}, "department": {"type": "string"}, "github_username": {"type": "string"}, "assigned_task": {"type": "string"}}, "required": ["name"]},
    },
]


def _rpc_result(req_id, result):
    return JsonResponse({"jsonrpc": "2.0", "id": req_id, "result": result})


def _rpc_error(req_id, code, message, status=200):
    return JsonResponse({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}, status=status)


def _tool_text(data, is_error=False):
    return {"content": [{"type": "text", "text": json.dumps(data, indent=2)}], "isError": is_error}


def _clamp_limit(value, default=10, maximum=50):
    try:
        return max(1, min(int(value), maximum))
    except (TypeError, ValueError):
        return default


def _visible_repo(owner, repo_slug, user=None):
    repo = Repository.objects.select_related("owner").filter(owner__username=owner, slug=repo_slug).first()
    if not repo:
        return None
    if repo.visibility == "private" and (not user or (repo.owner != user and not user.is_staff)):
        return None
    return repo


def _call_tool(request, name, args):
    auth_user = _get_token_user(request)

    # --- Public Read Tools ---
    if name == "get_stats":
        return _tool_text({
            "public_posts": BlogPost.objects.filter(privacy="public").count(),
            "public_repos": Repository.objects.filter(visibility="public").count(),
            "members": CustomUser.objects.filter(is_active=True).count(),
            "comments": Comment.objects.filter(post__privacy="public").count(),
        })

    if name == "list_posts":
        query = str(args.get("query", "")).strip()
        limit = _clamp_limit(args.get("limit", 10))
        qs = BlogPost.objects.filter(privacy="public").select_related("author").annotate(likes_count=Count("likes")).order_by("-created_at")
        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(content__icontains=query))
        return _tool_text([
            {"title": p.title, "slug": p.slug, "author": p.author.username, "likes": p.likes_count, "excerpt": p.content[:180], "url": request.build_absolute_uri(f"/post/{p.slug}/")}
            for p in qs[:limit]
        ])

    if name == "get_post":
        slug = str(args.get("slug", "")).strip()
        post = BlogPost.objects.select_related("author").filter(slug=slug).first()
        if not post or (post.privacy == "private" and (not auth_user or post.author != auth_user)):
            return _tool_text({"error": "Post not found."}, is_error=True)
        return _tool_text({
            "title": post.title,
            "slug": post.slug,
            "author": post.author.username,
            "content": post.content,
            "privacy": post.privacy,
            "likes": post.likes.count(),
            "comments": [{"author": c.author.username, "content": c.content} for c in post.comments.select_related("author").all()[:50]],
        })

    if name == "list_repos":
        query = str(args.get("query", "")).strip()
        limit = _clamp_limit(args.get("limit", 20))
        qs = Repository.objects.filter(visibility="public").select_related("owner").annotate(
            files_count=Count("files", distinct=True),
            open_issues=Count("issues", filter=Q(issues__status="open"), distinct=True),
        ).order_by("-created_at")
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(language__icontains=query))
        return _tool_text([
            {"owner": r.owner.username, "name": r.name, "slug": r.slug, "language": r.language, "files_count": r.files_count, "open_issues": r.open_issues, "url": request.build_absolute_uri(f"/hub/{r.owner.username}/{r.slug}/")}
            for r in qs[:limit]
        ])

    if name == "get_repo":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        if not repo:
            return _tool_text({"error": "Repository not found."}, is_error=True)
        return _tool_text({
            "owner": repo.owner.username,
            "name": repo.name,
            "slug": repo.slug,
            "description": repo.description,
            "language": repo.language,
            "visibility": repo.visibility,
            "files": list(repo.files.values_list("path", flat=True)),
            "issues_count": repo.issues.count(),
            "prs_count": repo.pull_requests.count(),
        })

    if name == "get_file":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        path = str(args.get("path", "")).strip().lstrip("/")
        if not repo:
            return _tool_text({"error": "Repository not found."}, is_error=True)
        f = RepoFile.objects.filter(repo=repo, path=path).first()
        if not f:
            return _tool_text({"error": "File not found."}, is_error=True)
        return _tool_text({"path": f.path, "content": f.content, "updated_at": f.updated_at.isoformat()})

    if name == "list_issues":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        if not repo:
            return _tool_text({"error": "Repository not found."}, is_error=True)
        qs = repo.issues.select_related("author").all()
        if args.get("status") in ("open", "closed"):
            qs = qs.filter(status=args["status"])
        return _tool_text([{"id": i.id, "title": i.title, "status": i.status, "label": i.label, "author": i.author.username} for i in qs[:50]])

    if name == "list_prs":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        if not repo:
            return _tool_text({"error": "Repository not found."}, is_error=True)
        qs = repo.pull_requests.select_related("author").all()
        if args.get("status") in ("open", "merged", "closed"):
            qs = qs.filter(status=args["status"])
        return _tool_text([{"id": p.id, "title": p.title, "status": p.status, "file_path": p.file_path, "author": p.author.username} for p in qs[:50]])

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

    if name == "list_contributors":
        items = TeamMember.objects.filter(member_type="contributor").values("name", "github_username", "role_title", "assigned_task", "status")
        return _tool_text(list(items))

    # --- All tools below require Bearer token auth ---
    if not auth_user:
        return _tool_text({"error": "Missing or invalid Bearer token."}, is_error=True)

    if name == "get_me":
        return _tool_text({
            "id": auth_user.id,
            "username": auth_user.username,
            "full_name": auth_user.full_name,
            "email": auth_user.email,
            "role": auth_user.role_name,
            "social_links": auth_user.social_links(),
        })

    # Reject write tools when using a read-only Personal Access Token.
    if name not in ("list_saved_posts", "list_notifications", "list_friends", "list_conversations", "list_meetings", "list_team"):
        if getattr(request, "api_token_scope", "write") == "read":
            return _tool_text({"error": "This token is read-only. Create a Read & write token in Profile."}, is_error=True)

    if name == "create_post":
        title = str(args.get("title", "")).strip()
        content = str(args.get("content", "")).strip()
        privacy = args.get("privacy", "public") if args.get("privacy") in ("public", "private") else "public"
        if not title or not content:
            return _tool_text({"error": "title and content are required."}, is_error=True)
        post = BlogPost.objects.create(author=auth_user, title=title[:200], content=content, privacy=privacy)
        return _tool_text({"id": post.id, "title": post.title, "slug": post.slug, "url": request.build_absolute_uri(f"/post/{post.slug}/")})

    if name == "edit_post":
        post = BlogPost.objects.filter(slug=str(args.get("slug", "")).strip()).first()
        if not post or (post.author != auth_user and not auth_user.is_staff):
            return _tool_text({"error": "Post not found or forbidden."}, is_error=True)
        if args.get("title"):
            post.title = str(args["title"]).strip()[:200]
        if args.get("content"):
            post.content = str(args["content"])
        if args.get("privacy") in ("public", "private"):
            post.privacy = args["privacy"]
        post.save()
        return _tool_text({"slug": post.slug, "title": post.title, "privacy": post.privacy})

    if name == "delete_post":
        post = BlogPost.objects.filter(slug=str(args.get("slug", "")).strip()).first()
        if not post or (post.author != auth_user and not auth_user.is_staff):
            return _tool_text({"error": "Post not found or forbidden."}, is_error=True)
        post.delete()
        return _tool_text({"deleted": True})

    if name == "add_comment":
        post = BlogPost.objects.filter(slug=str(args.get("slug", "")).strip()).first()
        content = str(args.get("content", "")).strip()
        if not post or (post.privacy == "private" and post.author != auth_user) or not content:
            return _tool_text({"error": "Post not found or empty content."}, is_error=True)
        comment = Comment.objects.create(post=post, author=auth_user, content=content)
        if post.author != auth_user:
            Notification.objects.create(recipient=post.author, actor=auth_user, verb=f'commented on "{post.title}"')
        return _tool_text({"id": comment.id, "post": post.slug})

    if name == "toggle_like":
        post = BlogPost.objects.filter(slug=str(args.get("slug", "")).strip()).first()
        if not post or (post.privacy == "private" and post.author != auth_user):
            return _tool_text({"error": "Post not found."}, is_error=True)
        like, created = PostLike.objects.get_or_create(post=post, user=auth_user)
        if not created:
            like.delete()
        return _tool_text({"liked": created, "likes": post.likes.count()})

    if name == "toggle_save":
        post = BlogPost.objects.filter(slug=str(args.get("slug", "")).strip()).first()
        if not post or (post.privacy == "private" and post.author != auth_user):
            return _tool_text({"error": "Post not found."}, is_error=True)
        saved, created = SavedPost.objects.get_or_create(post=post, user=auth_user)
        if not created:
            saved.delete()
        return _tool_text({"saved": created})

    if name == "list_saved_posts":
        items = SavedPost.objects.filter(user=auth_user).select_related("post", "post__author")[:50]
        return _tool_text([{"title": s.post.title, "slug": s.post.slug, "author": s.post.author.username} for s in items])

    if name == "create_repo":
        rname = str(args.get("name", "")).strip()
        if not rname:
            return _tool_text({"error": "name is required."}, is_error=True)
        slug = slugify(rname) or "repo"
        if Repository.objects.filter(owner=auth_user, slug=slug).exists():
            return _tool_text({"error": "Repository already exists."}, is_error=True)
        vis = args.get("visibility", "public") if args.get("visibility") in ("public", "private") else "public"
        repo = Repository.objects.create(owner=auth_user, name=rname[:120], slug=slug, description=str(args.get("description", "")).strip(), language=str(args.get("language", "Python")).strip()[:40], visibility=vis)
        RepoFile.objects.create(repo=repo, path="README.md", content=f"# {repo.name}\n\n{repo.description}\n", updated_by=auth_user)
        return _tool_text({"owner": auth_user.username, "slug": repo.slug, "url": request.build_absolute_uri(f"/hub/{auth_user.username}/{repo.slug}/")})

    if name == "save_file":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        path = str(args.get("path", "")).strip().lstrip("/")
        if not repo or (repo.owner != auth_user and not auth_user.is_staff) or not path:
            return _tool_text({"error": "Forbidden or invalid path."}, is_error=True)
        f, created = RepoFile.objects.update_or_create(repo=repo, path=path[:255], defaults={"content": str(args.get("content", "")), "updated_by": auth_user})
        return _tool_text({"path": f.path, "created": created})

    if name == "open_issue":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        title = str(args.get("title", "")).strip()
        label = args.get("label", "feature") if args.get("label") in ("bug", "feature", "enhancement", "question") else "feature"
        if not repo or not title:
            return _tool_text({"error": "Repository not found or missing title."}, is_error=True)
        issue = Issue.objects.create(repo=repo, author=auth_user, title=title[:200], body=str(args.get("body", "")).strip(), label=label)
        return _tool_text({"id": issue.id, "title": issue.title, "status": issue.status})

    if name == "toggle_issue":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        issue = Issue.objects.filter(repo=repo, pk=args.get("issue_id")).first() if repo else None
        if not issue or (auth_user != repo.owner and auth_user != issue.author and not auth_user.is_staff):
            return _tool_text({"error": "Issue not found or forbidden."}, is_error=True)
        issue.status = "closed" if issue.status == "open" else "open"
        issue.save(update_fields=["status", "updated_at"])
        return _tool_text({"id": issue.id, "status": issue.status})

    if name == "open_pr":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        title = str(args.get("title", "")).strip()
        file_path = str(args.get("file_path", "")).strip().lstrip("/")
        if not repo or not title or not file_path:
            return _tool_text({"error": "Repository, title, and file_path are required."}, is_error=True)
        pr = PullRequest.objects.create(repo=repo, author=auth_user, title=title[:200], description=str(args.get("description", "")).strip(), file_path=file_path[:255], proposed_content=str(args.get("proposed_content", "")))
        return _tool_text({"id": pr.id, "title": pr.title, "status": pr.status})

    if name == "merge_pr":
        repo = _visible_repo(str(args.get("owner", "")).strip(), str(args.get("repo_slug", "")).strip(), auth_user)
        pr = PullRequest.objects.filter(repo=repo, pk=args.get("pr_id")).first() if repo else None
        if not pr or pr.status != "open" or (auth_user != repo.owner and not auth_user.is_staff):
            return _tool_text({"error": "Open PR not found or forbidden."}, is_error=True)
        RepoFile.objects.update_or_create(repo=repo, path=pr.file_path, defaults={"content": pr.proposed_content, "updated_by": pr.author})
        pr.status = "merged"
        pr.save(update_fields=["status", "updated_at"])
        return _tool_text({"id": pr.id, "status": "merged"})

    if name == "list_notifications":
        items = Notification.objects.filter(recipient=auth_user).select_related("actor")[:30]
        return _tool_text([{"id": n.id, "actor": n.actor.username if n.actor else None, "verb": n.verb, "is_read": n.is_read} for n in items])

    if name == "mark_notifications_read":
        count = Notification.objects.filter(recipient=auth_user, is_read=False).update(is_read=True)
        return _tool_text({"marked_read": count})

    if name == "list_friends":
        return _tool_text([{"username": f.username, "full_name": f.full_name} for f in auth_user.friends.all()])

    if name == "list_conversations":
        convos = Conversation.objects.filter(Q(user1=auth_user) | Q(user2=auth_user)).select_related("user1", "user2")
        return _tool_text([{"id": c.id, "with": c.other_user(auth_user).username, "updated_at": c.updated_at.isoformat()} for c in convos])

    if name == "send_message":
        target = CustomUser.objects.filter(username__iexact=str(args.get("to_username", "")).strip().lstrip("@")).first()
        body = str(args.get("body", "")).strip()
        if not target or target == auth_user or not body:
            return _tool_text({"error": "Valid recipient and body required."}, is_error=True)
        convo, _ = Conversation.get_or_create_between(auth_user, target)
        msg = Message.objects.create(conversation=convo, sender=auth_user, body=body[:2000])
        convo.updated_at = timezone.now()
        convo.save(update_fields=["updated_at"])
        return _tool_text({"conversation_id": convo.id, "message_id": msg.id})

    if name == "list_meetings":
        items = Meeting.objects.filter(host=auth_user)
        return _tool_text([{"title": m.title, "code": m.code, "is_active": m.is_active} for m in items])

    if name == "create_meeting":
        title = str(args.get("title", "")).strip()
        if not title:
            return _tool_text({"error": "title is required."}, is_error=True)
        m = Meeting.objects.create(host=auth_user, title=title[:200], description=str(args.get("description", "")).strip())
        return _tool_text({"title": m.title, "code": m.code, "url": request.build_absolute_uri(f"/meetings/{m.code}/")})

    # --- Staff / Admin Tools ---
    if name in ("list_team", "add_team_member"):
        if not auth_user.is_staff:
            return _tool_text({"error": "Admin access required."}, is_error=True)
        if name == "list_team":
            qs = TeamMember.objects.all()
            if args.get("member_type") in ("employee", "contributor"):
                qs = qs.filter(member_type=args["member_type"])
            return _tool_text(list(qs.values("id", "name", "member_type", "role_title", "department", "github_username", "status", "assigned_task")))
        tname = str(args.get("name", "")).strip()
        if not tname:
            return _tool_text({"error": "name is required."}, is_error=True)
        mtype = args.get("member_type", "contributor") if args.get("member_type") in ("employee", "contributor") else "contributor"
        gh = str(args.get("github_username", "")).strip().lstrip("@")
        member = TeamMember.objects.create(
            user=CustomUser.objects.filter(username__iexact=gh).first() if gh else None,
            name=tname[:150],
            member_type=mtype,
            role_title=str(args.get("role_title", "")).strip()[:120],
            department=str(args.get("department", "")).strip()[:80],
            github_username=gh[:100],
            assigned_task=str(args.get("assigned_task", "")).strip()[:200],
        )
        return _tool_text({"id": member.id, "name": member.name, "member_type": member.member_type})

    return None


@csrf_exempt
def mcp_endpoint(request):
    if request.method == "GET":
        return JsonResponse({
            "name": "stegode",
            "version": MCP_VERSION,
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "transport": "streamable-http",
            "tools_count": len(MCP_TOOLS),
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
            "serverInfo": {"name": "stegode", "version": MCP_VERSION},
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
