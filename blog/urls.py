from django.urls import path
from . import views

app_name = 'blog'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('contributors/', views.contributors, name='contributors'),
    path('post/create/', views.create_post, name='create_post'),  # This needs to come before the slug pattern
    path('post/<slug:slug>/', views.post_detail, name='post_detail'),
    path('post/<slug:slug>/edit/', views.edit_post, name='edit_post'),
    path('post/<slug:slug>/delete/', views.delete_post, name='delete_post'),
    path('post/<slug:slug>/like/', views.toggle_like, name='toggle_like'),
    path('post/<slug:slug>/save/', views.toggle_save, name='toggle_save'),
    path('saved/', views.saved_posts, name='saved_posts'),
    path('my-posts/', views.user_posts, name='user_posts'),
    path('comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
]
