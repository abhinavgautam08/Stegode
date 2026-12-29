"""
Developer Hub views for Stegode (repositories, code files, and issues).

Routes (see hub/urls.py):
- /hub/                                       -> Browse & search repositories
- /hub/new/                                   -> Create a repository
- /hub/<username>/<repo_slug>/                -> Repo overview (Files & Issues tabs)
- /hub/<username>/<repo_slug>/file/new/       -> Add or update a file (owner only)
- /hub/<username>/<repo_slug>/file/<id>/      -> View a single file
- /hub/<username>/<repo_slug>/file/<id>/edit/ -> Edit a file (owner only)
- /hub/<username>/<repo_slug>/file/<id>/delete/ -> Delete a file (owner only)
- /hub/<username>/<repo_slug>/issues/new/     -> Open an issue
- /hub/<username>/<repo_slug>/issues/<id>/toggle/ -> Close or reopen an issue
"""

import difflib

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.http import Http404
from django.utils.text import slugify

from accounts.models import Notification
from .models import Repository, RepoFile, Issue, PullRequest, PRComment


def _get_repo_or_404(request, username, repo_slug):
    repo = get_object_or_404(
        Repository.objects.select_related('owner'),
        owner__username=username,
        slug=repo_slug,
    )
    if repo.visibility == 'private' and (not request.user.is_authenticated or repo.owner != request.user):
        raise Http404("Repository not found")
    return repo


def index(request):
    if request.user.is_authenticated:
        repos = Repository.objects.select_related('owner').filter(
            Q(visibility='public') | Q(owner=request.user)
        )
    else:
        repos = Repository.objects.select_related('owner').filter(visibility='public')

    q = request.GET.get('q', '').strip()
    if q:
        repos = repos.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(language__icontains=q))

    repos = repos.annotate(
        file_count=Count('files', distinct=True),
        open_issues=Count('issues', filter=Q(issues__status='open'), distinct=True),
    )
    return render(request, 'hub/index.html', {'repos': repos, 'q': q})


@login_required
def create_repo(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        language = request.POST.get('language', 'Python').strip() or 'Python'
        visibility = request.POST.get('visibility', 'public')
        if visibility not in ('public', 'private'):
            visibility = 'public'

        if not name:
            messages.error(request, 'Repository name is required.')
        else:
            slug = slugify(name) or 'repo'
            if Repository.objects.filter(owner=request.user, slug=slug).exists():
                messages.error(request, 'You already have a repository with that name.')
            else:
                repo = Repository.objects.create(
                    owner=request.user,
                    name=name,
                    slug=slug,
                    description=description,
                    language=language,
                    visibility=visibility,
                )
                RepoFile.objects.create(
                    repo=repo,
                    path='README.md',
                    content=f'# {repo.name}\n\n{repo.description}\n',
                    updated_by=request.user,
                )
                messages.success(request, f'Repository "{repo.name}" created!')
                return redirect('hub:repo_detail', username=request.user.username, repo_slug=repo.slug)

    return render(request, 'hub/repo_form.html')


def repo_detail(request, username, repo_slug):
    repo = _get_repo_or_404(request, username, repo_slug)
    files = repo.files.all()
    issues = repo.issues.select_related('author').all()
    pull_requests = repo.pull_requests.select_related('author').all()
    tab = request.GET.get('tab', 'files')
    readme = files.filter(path__iexact='README.md').first()
    return render(request, 'hub/repo_detail.html', {
        'repo': repo,
        'files': files,
        'issues': issues,
        'pull_requests': pull_requests,
        'readme': readme,
        'tab': tab,
    })


@login_required
def create_file(request, username, repo_slug):
    repo = _get_repo_or_404(request, username, repo_slug)
    if repo.owner != request.user:
        messages.error(request, 'Only the repository owner can add files.')
        return redirect('hub:repo_detail', username=username, repo_slug=repo_slug)

    if request.method == 'POST':
        path = request.POST.get('path', '').strip().lstrip('/')
        content = request.POST.get('content', '')
        if not path:
            messages.error(request, 'File path is required (e.g. main.py).')
        else:
            RepoFile.objects.update_or_create(
                repo=repo,
                path=path,
                defaults={'content': content, 'updated_by': request.user},
            )
            messages.success(request, f'Saved "{path}".')
            return redirect('hub:repo_detail', username=username, repo_slug=repo_slug)

    return render(request, 'hub/file_form.html', {'repo': repo})


def file_detail(request, username, repo_slug, file_id):
    repo = _get_repo_or_404(request, username, repo_slug)
    repo_file = get_object_or_404(RepoFile, pk=file_id, repo=repo)
    return render(request, 'hub/file_detail.html', {'repo': repo, 'repo_file': repo_file})


@login_required
def edit_file(request, username, repo_slug, file_id):
    repo = _get_repo_or_404(request, username, repo_slug)
    repo_file = get_object_or_404(RepoFile, pk=file_id, repo=repo)
    if repo.owner != request.user:
        messages.error(request, 'Only the repository owner can edit files.')
        return redirect('hub:file_detail', username=username, repo_slug=repo_slug, file_id=file_id)

    if request.method == 'POST':
        path = request.POST.get('path', '').strip().lstrip('/')
        content = request.POST.get('content', '')
        if not path:
            messages.error(request, 'File path is required (e.g. main.py).')
        elif path != repo_file.path and RepoFile.objects.filter(repo=repo, path=path).exists():
            messages.error(request, f'A file named "{path}" already exists in this repository.')
        else:
            repo_file.path = path
            repo_file.content = content
            repo_file.updated_by = request.user
            repo_file.save(update_fields=['path', 'content', 'updated_by', 'updated_at'])
            messages.success(request, f'Updated "{path}".')
            return redirect('hub:file_detail', username=username, repo_slug=repo_slug, file_id=repo_file.id)

    return render(request, 'hub/file_form.html', {'repo': repo, 'repo_file': repo_file, 'is_edit': True})


@login_required
def delete_file(request, username, repo_slug, file_id):
    repo = _get_repo_or_404(request, username, repo_slug)
    repo_file = get_object_or_404(RepoFile, pk=file_id, repo=repo)
    if repo.owner != request.user:
        messages.error(request, 'Only the repository owner can delete files.')
        return redirect('hub:file_detail', username=username, repo_slug=repo_slug, file_id=file_id)

    if request.method == 'POST':
        deleted_path = repo_file.path
        repo_file.delete()
        messages.success(request, f'Deleted "{deleted_path}".')
        return redirect('hub:repo_detail', username=username, repo_slug=repo_slug)

    return redirect('hub:file_detail', username=username, repo_slug=repo_slug, file_id=file_id)


@login_required
def create_issue(request, username, repo_slug):
    repo = _get_repo_or_404(request, username, repo_slug)
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        body = request.POST.get('body', '').strip()
        label = request.POST.get('label', 'feature')
        if label not in ('bug', 'feature', 'enhancement', 'question'):
            label = 'feature'
        if not title:
            messages.error(request, 'Issue title is required.')
        else:
            Issue.objects.create(repo=repo, author=request.user, title=title, body=body, label=label)
            messages.success(request, 'Issue opened!')
            return redirect(f"/hub/{username}/{repo_slug}/?tab=issues")
    return render(request, 'hub/issue_form.html', {'repo': repo})


@login_required
def toggle_issue(request, username, repo_slug, issue_id):
    repo = _get_repo_or_404(request, username, repo_slug)
    issue = get_object_or_404(Issue, pk=issue_id, repo=repo)
    if request.method == 'POST' and (request.user == repo.owner or request.user == issue.author or request.user.is_staff):
        issue.status = 'closed' if issue.status == 'open' else 'open'
        issue.save(update_fields=['status', 'updated_at'])
        messages.success(request, f'Issue marked as {issue.status}.')
    return redirect(f"/hub/{username}/{repo_slug}/?tab=issues")


@login_required
def create_pr(request, username, repo_slug):
    """Open a pull request proposing a new file or file change."""
    repo = _get_repo_or_404(request, username, repo_slug)
    initial_path = request.GET.get('path', '').strip().lstrip('/')
    initial_content = ''
    if initial_path:
        existing = RepoFile.objects.filter(repo=repo, path=initial_path).first()
        if existing:
            initial_content = existing.content

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        file_path = request.POST.get('file_path', '').strip().lstrip('/')
        proposed_content = request.POST.get('proposed_content', '')
        if not title or not file_path:
            messages.error(request, 'Title and file path are required.')
        else:
            pr = PullRequest.objects.create(
                repo=repo,
                author=request.user,
                title=title[:200],
                description=description,
                file_path=file_path[:255],
                proposed_content=proposed_content,
            )
            if repo.owner != request.user:
                Notification.objects.create(
                    recipient=repo.owner,
                    actor=request.user,
                    verb=f'opened PR #{pr.pk} "{pr.title}" in {repo.name}',
                )
            messages.success(request, f'Pull request #{pr.pk} opened!')
            return redirect('hub:pr_detail', username=username, repo_slug=repo_slug, pr_id=pr.pk)

    return render(request, 'hub/pr_form.html', {
        'repo': repo,
        'initial_path': initial_path,
        'initial_content': initial_content,
    })


def pr_detail(request, username, repo_slug, pr_id):
    """View a pull request diff and leave code review comments."""
    repo = _get_repo_or_404(request, username, repo_slug)
    pr = get_object_or_404(PullRequest.objects.select_related('author'), pk=pr_id, repo=repo)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        body = request.POST.get('body', '').strip()
        if body:
            PRComment.objects.create(pull_request=pr, author=request.user, body=body[:2000])
            messages.success(request, 'Review comment posted.')
            return redirect('hub:pr_detail', username=username, repo_slug=repo_slug, pr_id=pr.pk)

    # Build simple unified diff lines using Python's built-in difflib.
    existing = RepoFile.objects.filter(repo=repo, path=pr.file_path).first()
    old_lines = existing.content.splitlines() if existing else []
    new_lines = pr.proposed_content.splitlines()
    raw_diff = list(difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f'a/{pr.file_path}',
        tofile=f'b/{pr.file_path}',
        lineterm='',
    ))
    diff_lines = []
    additions = deletions = 0
    for line in raw_diff:
        if line.startswith('+') and not line.startswith('+++'):
            kind = 'add'
            additions += 1
        elif line.startswith('-') and not line.startswith('---'):
            kind = 'del'
            deletions += 1
        elif line.startswith('@@'):
            kind = 'hunk'
        else:
            kind = 'ctx'
        diff_lines.append({'kind': kind, 'text': line})

    comments = pr.comments.select_related('author').all()
    return render(request, 'hub/pr_detail.html', {
        'repo': repo,
        'pr': pr,
        'diff_lines': diff_lines,
        'additions': additions,
        'deletions': deletions,
        'comments': comments,
    })


@login_required
def merge_pr(request, username, repo_slug, pr_id):
    """Apply the PR's file content into the repo (owner or staff only)."""
    repo = _get_repo_or_404(request, username, repo_slug)
    pr = get_object_or_404(PullRequest, pk=pr_id, repo=repo)
    if request.method == 'POST' and pr.status == 'open' and (request.user == repo.owner or request.user.is_staff):
        RepoFile.objects.update_or_create(
            repo=repo,
            path=pr.file_path,
            defaults={'content': pr.proposed_content, 'updated_by': pr.author},
        )
        pr.status = 'merged'
        pr.save(update_fields=['status', 'updated_at'])
        if pr.author != request.user:
            Notification.objects.create(
                recipient=pr.author,
                actor=request.user,
                verb=f'merged your PR #{pr.pk} "{pr.title}" in {repo.name}',
            )
        messages.success(request, f'Merged PR #{pr.pk} into {pr.file_path}.')
    return redirect('hub:pr_detail', username=username, repo_slug=repo_slug, pr_id=pr.pk)


@login_required
def close_pr(request, username, repo_slug, pr_id):
    """Close or reopen a pull request (author, repo owner, or staff)."""
    repo = _get_repo_or_404(request, username, repo_slug)
    pr = get_object_or_404(PullRequest, pk=pr_id, repo=repo)
    if request.method == 'POST' and pr.status != 'merged' and (
        request.user == repo.owner or request.user == pr.author or request.user.is_staff
    ):
        pr.status = 'closed' if pr.status == 'open' else 'open'
        pr.save(update_fields=['status', 'updated_at'])
        messages.info(request, f'PR #{pr.pk} marked as {pr.status}.')
    return redirect('hub:pr_detail', username=username, repo_slug=repo_slug, pr_id=pr.pk)
