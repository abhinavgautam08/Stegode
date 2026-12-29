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

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.http import Http404
from django.utils.text import slugify

from .models import Repository, RepoFile, Issue


def _get_repo_or_404(request, username, repo_slug):
    repo = get_object_or_404(
        Repository.objects.select_related('owner'),
        owner__username=username,
        slug=repo_slug,
    )
    if repo.visibility == 'private' and (not request.user.is_authenticated or repo.owner != request.user):
        raise Http404("Repository not found")
    return repo


@login_required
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


@login_required
def repo_detail(request, username, repo_slug):
    repo = _get_repo_or_404(request, username, repo_slug)
    files = repo.files.all()
    issues = repo.issues.select_related('author').all()
    tab = request.GET.get('tab', 'files')
    readme = files.filter(path__iexact='README.md').first()
    return render(request, 'hub/repo_detail.html', {
        'repo': repo,
        'files': files,
        'issues': issues,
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


@login_required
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
