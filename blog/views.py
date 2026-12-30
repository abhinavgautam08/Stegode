"""
Blog & social feed views for Stegode.

Routes (see blog/urls.py):
- /                         -> Landing page (guests) or feed (logged-in users)
- /post/<slug>/             -> Post detail, comments, likes, bookmarks & share
- /post/<slug>/like/        -> Toggle like (POST) and notify the post author
- /post/<slug>/save/        -> Toggle saved bookmark (POST)
- /saved/                   -> User's saved posts
- /my-posts/                -> Manage the logged-in user's posts
- /about/ & /contact/       -> Static info & contact email form
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.core.cache import cache
from django.http import Http404
from django.core.mail import send_mail
from django.conf import settings

from .models import BlogPost, Comment, PostLike, SavedPost
from .forms import BlogPostForm, CommentForm, ContactForm
from accounts.models import CustomUser, FriendRequest, Notification

from django.utils import timezone
import datetime
from math import ceil
import re

MENTION_USERNAME_RE = re.compile(r'(?<![\w/])@([A-Za-z0-9_.-]{2,40})')

READING_WORDS_PER_MINUTE = 200

def home(request):
    # Show public posts or all posts for the logged-in user (select_related + .only() avoids N+1 and heavy columns)
    if request.user.is_authenticated:
        posts = BlogPost.objects.select_related('author').filter(
            Q(privacy='public') | Q(author=request.user)
        ).only(
            'id', 'title', 'slug', 'content', 'image', 'privacy', 'created_at',
            'author__id', 'author__username',
        )
        show_hero_section = False
    else:
        posts = BlogPost.objects.select_related('author').filter(privacy='public').only(
            'id', 'title', 'slug', 'content', 'image', 'privacy', 'created_at',
            'author__id', 'author__username',
        )
        show_hero_section = True

    # Search functionality
    query = request.GET.get('q')
    users = CustomUser.objects.none()
    if query:
        posts = posts.filter(
            Q(title__icontains=query) |
            Q(content__icontains=query) |
            Q(author__username__icontains=query)
        )
        if request.user.is_authenticated:
            users_qs = CustomUser.objects.filter(
                Q(username__icontains=query) |
                Q(full_name__icontains=query) |
                Q(email__icontains=query)
            )
            # DSA: Store IDs in Python `set`s so checking membership is O(1) instant
            # instead of scanning a list or querying the database inside a loop.
            friend_ids = set(request.user.friends.values_list('pk', flat=True))
            sent_ids = set(FriendRequest.objects.filter(sender=request.user, status='pending').values_list('receiver_id', flat=True))
            received_ids = set(FriendRequest.objects.filter(receiver=request.user, status='pending').values_list('sender_id', flat=True))
            exclude_ids = friend_ids | sent_ids | received_ids | {request.user.id}
            users = list(users_qs.exclude(pk__in=exclude_ids))
            for user_obj in users:
                user_obj.friend_request_sent = user_obj.pk in sent_ids
                user_obj.friend_request_received = user_obj.pk in received_ids

    # DSA: Pagination slices only 6 posts per page instead of loading every row.
    paginator = Paginator(posts, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Cached platform stats — only queried for the guest landing page
    total_posts = total_users = total_comments = 0
    if not query and not request.user.is_authenticated:
        stats = cache.get('landing_stats')
        if stats is None:
            stats = (
                BlogPost.objects.filter(privacy='public').count(),
                CustomUser.objects.count(),
                Comment.objects.count(),
            )
            cache.set('landing_stats', stats, 300)  # Cache 5 min to reduce DB load
        total_posts, total_users, total_comments = stats

    return render(request, 'blog/home.html', {
        'page_obj': page_obj,
        'query': query,
        'show_hero_section': show_hero_section,
        'users': users,
        'total_posts': total_posts,
        'total_users': total_users,
        'total_comments': total_comments,
    })

def post_detail(request, slug):
    post = get_object_or_404(BlogPost.objects.select_related('author'), slug=slug)
    
    # Check if the post is private and the user is not the author
    if post.privacy == 'private' and (not request.user.is_authenticated or post.author != request.user):
        raise Http404("Post not found")
    
    comments = post.comments.select_related('author').all()
    likes_count = post.likes.count()
    is_liked = request.user.is_authenticated and post.likes.filter(user=request.user).exists()
    is_saved = request.user.is_authenticated and post.saved_by.filter(user=request.user).exists()
    
    # Comment form
    if request.method == 'POST' and request.user.is_authenticated:
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
            if post.author != request.user:
                Notification.objects.create(
                    recipient=post.author,
                    actor=request.user,
                    verb=f'commented on "{post.title}"',
                )
            # DSA: Using a `set` removes duplicate @mentions in O(n) so the same
            # person only gets one notification even if tagged multiple times.
            mentioned_names = set(MENTION_USERNAME_RE.findall(comment.content))
            if mentioned_names:
                already_notified = {request.user.id, post.author_id}
                for target in CustomUser.objects.filter(username__in=mentioned_names):
                    if target.id not in already_notified:
                        Notification.objects.create(
                            recipient=target,
                            actor=request.user,
                            verb=f'mentioned you in a comment on "{post.title}"',
                        )
                        already_notified.add(target.id)
            messages.success(request, "Your comment has been added.")
            return redirect('blog:post_detail', slug=post.slug)
    else:
        form = CommentForm()
    
    reading_minutes = ceil(len(post.content.split()) / READING_WORDS_PER_MINUTE)
    context = {
        'post': post,
        'reading_minutes': reading_minutes,
        'comments': comments,
        'form': form,
        'likes_count': likes_count,
        'is_liked': is_liked,
        'is_saved': is_saved,
    }
    return render(request, 'blog/post_detail.html', context)

@login_required
def create_post(request):
    if request.method == 'POST':
        form = BlogPostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            
            # Add IP and location tracking
            post.ip_address = request.client_ip
            post.location = request.client_location
            
            post.save()
            messages.success(request, "Your blog post has been created successfully!")
            return redirect('blog:post_detail', slug=post.slug)
    else:
        form = BlogPostForm()
    
    return render(request, 'blog/post_form.html', {'form': form, 'action': 'Create'})

@login_required
def edit_post(request, slug):
    post = get_object_or_404(BlogPost, slug=slug)
    
    # Check if user is the author
    if request.user != post.author:
        messages.error(request, "You don't have permission to edit this post.")
        return redirect('blog:post_detail', slug=post.slug)
    
    if request.method == 'POST':
        form = BlogPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            post = form.save()
            messages.success(request, "Your blog post has been updated successfully!")
            return redirect('blog:post_detail', slug=post.slug)
    else:
        form = BlogPostForm(instance=post)
    
    return render(request, 'blog/post_form.html', {'form': form, 'post': post, 'action': 'Edit'})

@login_required
def delete_post(request, slug):
    post = get_object_or_404(BlogPost, slug=slug)
    
    # Check if user is the author
    if request.user != post.author and not request.user.is_staff:
        messages.error(request, "You don't have permission to delete this post.")
        return redirect('blog:post_detail', slug=post.slug)
    
    if request.method == 'POST':
        post.delete()
        messages.success(request, "Your blog post has been deleted successfully!")
        return redirect('blog:home')
    
    return render(request, 'blog/post_confirm_delete.html', {'post': post})

@login_required
def user_posts(request):
    posts = BlogPost.objects.filter(author=request.user).only('title', 'slug', 'privacy', 'created_at', 'updated_at')
    return render(request, 'blog/user_posts.html', {'posts': posts})

def about(request):
    """View for the About page"""
    return render(request, 'blog/about.html')

def contact(request):
    """View for the Contact Us page"""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            # Get form data
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            subject = form.cleaned_data['subject']
            message = form.cleaned_data['message']
            
            # Prepare email content
            email_subject = f"Stegode Contact: {subject}"
            email_message = f"Name: {name}\nEmail: {email}\n\nMessage:\n{message}"
            
            try:
                # Send email
                send_mail(
                    email_subject,
                    email_message,
                    settings.DEFAULT_FROM_EMAIL,
                    [settings.DEFAULT_FROM_EMAIL],  # Send to the site admin
                    fail_silently=False,
                )
                messages.success(request, "Your message has been sent successfully. We'll get back to you soon!")
                return redirect('blog:contact')
            except Exception as e:
                messages.error(request, f"There was an error sending your message. Please try again later. Error: {str(e)}")
    else:
        form = ContactForm()
        
        # Pre-fill form if user is authenticated
        if request.user.is_authenticated:
            form = ContactForm(initial={
                'name': request.user.full_name,
                'email': request.user.email
            })
    
    return render(request, 'blog/contact.html', {'form': form})

@login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment.objects.select_related('post'), id=comment_id)
    post_slug = comment.post.slug

    # Check if the user is the comment author or a staff member
    if request.user == comment.author or request.user.is_staff:
        comment.delete()
        messages.success(request, "Comment deleted successfully.")
    else:
        messages.error(request, "You don't have permission to delete this comment.")
    
    return redirect('blog:post_detail', slug=post_slug)


@login_required
def toggle_like(request, slug):
    post = get_object_or_404(BlogPost, slug=slug)
    if post.privacy == 'private' and post.author != request.user:
        raise Http404("Post not found")
    if request.method == 'POST':
        like, created = PostLike.objects.get_or_create(post=post, user=request.user)
        if not created:
            like.delete()
        elif post.author != request.user:
            Notification.objects.create(
                recipient=post.author,
                actor=request.user,
                verb=f'liked your post "{post.title}"',
            )
    return redirect('blog:post_detail', slug=post.slug)


@login_required
def toggle_save(request, slug):
    post = get_object_or_404(BlogPost, slug=slug)
    if post.privacy == 'private' and post.author != request.user:
        raise Http404("Post not found")
    if request.method == 'POST':
        saved, created = SavedPost.objects.get_or_create(post=post, user=request.user)
        if not created:
            saved.delete()
            messages.info(request, "Removed from Saved Posts.")
        else:
            messages.success(request, "Post saved to your bookmarks!")
    return redirect('blog:post_detail', slug=post.slug)


@login_required
def saved_posts(request):
    items = SavedPost.objects.filter(user=request.user).select_related('post', 'post__author')
    return render(request, 'blog/saved_posts.html', {'saved_items': items})


def contributors(request):
    return render(request, 'blog/contributors.html')
