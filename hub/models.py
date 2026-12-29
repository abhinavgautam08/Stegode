from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Repository(models.Model):
    VISIBILITY_CHOICES = (
        ('public', 'Public'),
        ('private', 'Private'),
    )

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='repositories')
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140)
    description = models.TextField(blank=True)
    language = models.CharField(max_length=40, blank=True, default='Python')
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default='public')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('owner', 'slug')
        ordering = ['-updated_at']
        verbose_name_plural = 'Repositories'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.owner.username}/{self.name}"


class RepoFile(models.Model):
    repo = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='files')
    path = models.CharField(max_length=255)
    content = models.TextField(blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('repo', 'path')
        ordering = ['path']

    def __str__(self):
        return f"{self.repo} — {self.path}"


class Issue(models.Model):
    STATUS_CHOICES = (
        ('open', 'Open'),
        ('closed', 'Closed'),
    )
    LABEL_CHOICES = (
        ('bug', 'Bug'),
        ('feature', 'Feature'),
        ('enhancement', 'Enhancement'),
        ('question', 'Question'),
    )

    repo = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='issues')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='hub_issues')
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    label = models.CharField(max_length=20, choices=LABEL_CHOICES, default='feature')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.status}] {self.title}"


class PullRequest(models.Model):
    """Propose a file addition or edit inside a repo with diff review & merge."""
    STATUS_CHOICES = (
        ('open', 'Open'),
        ('merged', 'Merged'),
        ('closed', 'Closed'),
    )

    repo = models.ForeignKey(Repository, on_delete=models.CASCADE, related_name='pull_requests')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='hub_pull_requests')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    file_path = models.CharField(max_length=255)
    proposed_content = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"PR #{self.pk} [{self.status}] {self.title}"


class PRComment(models.Model):
    """Review comment left on a Pull Request."""
    pull_request = models.ForeignKey(PullRequest, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='pr_comments')
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.author.username} on PR #{self.pull_request_id}"
