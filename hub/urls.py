from django.urls import path
from . import views

app_name = 'hub'

urlpatterns = [
    path('', views.index, name='index'),
    path('new/', views.create_repo, name='create_repo'),
    path('<str:username>/<slug:repo_slug>/', views.repo_detail, name='repo_detail'),
    path('<str:username>/<slug:repo_slug>/file/new/', views.create_file, name='create_file'),
    path('<str:username>/<slug:repo_slug>/file/<int:file_id>/', views.file_detail, name='file_detail'),
    path('<str:username>/<slug:repo_slug>/file/<int:file_id>/edit/', views.edit_file, name='edit_file'),
    path('<str:username>/<slug:repo_slug>/file/<int:file_id>/delete/', views.delete_file, name='delete_file'),
    path('<str:username>/<slug:repo_slug>/issues/new/', views.create_issue, name='create_issue'),
    path('<str:username>/<slug:repo_slug>/issues/<int:issue_id>/toggle/', views.toggle_issue, name='toggle_issue'),
    path('<str:username>/<slug:repo_slug>/pulls/new/', views.create_pr, name='create_pr'),
    path('<str:username>/<slug:repo_slug>/pulls/<int:pr_id>/', views.pr_detail, name='pr_detail'),
    path('<str:username>/<slug:repo_slug>/pulls/<int:pr_id>/merge/', views.merge_pr, name='merge_pr'),
    path('<str:username>/<slug:repo_slug>/pulls/<int:pr_id>/close/', views.close_pr, name='close_pr'),
]
