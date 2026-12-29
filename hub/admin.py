from django.contrib import admin
from .models import Repository, RepoFile, Issue


@admin.register(Repository)
class RepositoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'language', 'visibility', 'updated_at')
    list_filter = ('visibility', 'language')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(RepoFile)
class RepoFileAdmin(admin.ModelAdmin):
    list_display = ('path', 'repo', 'updated_by', 'updated_at')


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ('title', 'repo', 'author', 'label', 'status', 'created_at')
    list_filter = ('status', 'label')
