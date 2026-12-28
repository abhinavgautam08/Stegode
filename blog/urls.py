from django.urls import path
from . import views

app_name = 'blog'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('post/create/', views.create_post, name='create_post'),  # This needs to come before the slug pattern
    path('post/<slug:slug>/', views.post_detail, name='post_detail'),
    path('post/<slug:slug>/edit/', views.edit_post, name='edit_post'),
    path('post/<slug:slug>/delete/', views.delete_post, name='delete_post'),
    path('my-posts/', views.user_posts, name='user_posts'),
    path('comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
]
