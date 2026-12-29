import os
from django.db import models
from django.conf import settings
from django.utils.text import slugify
from django.urls import reverse
from utils.image_utils import convert_to_webp

def blog_image_path(instance, filename):
    """
    Define the upload path for blog post images
    Convert all images to WebP format
    """
    # Create a slug from the title for the filename
    slug = slugify(instance.title)
    # Return the path with .webp extension
    return f'blog_images/{slug}.webp'

class BlogPost(models.Model):
    PRIVACY_CHOICES = (
        ('public', 'Public'),
        ('private', 'Private'),
    )
    
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    content = models.TextField()
    image = models.ImageField(upload_to=blog_image_path, blank=True, null=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blog_posts')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    privacy = models.CharField(max_length=10, choices=PRIVACY_CHOICES, default='public')
    comments_enabled = models.BooleanField(default=True)
    
    # IP and location tracking
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        # Check if the instance is being created or updated
        is_new = not self.pk
        old_image = None

        if not is_new:
            try:
                old_instance = BlogPost.objects.get(pk=self.pk)
                old_image = old_instance.image
            except BlogPost.DoesNotExist:
                pass # Should not happen if self.pk exists

        # Handle slug generation
        if not self.slug:
            self.slug = slugify(self.title)
            
        # Ensure slug uniqueness
        original_slug = self.slug
        counter = 1
        while BlogPost.objects.filter(slug=self.slug).exclude(id=self.id).exists():
            self.slug = f"{original_slug}-{counter}"
            counter += 1

        # Perform image conversion only if a new image is provided or the image has changed
        if self.image and (is_new or (old_image and self.image != old_image)):
            if not self.image.name.lower().endswith('.webp'):
                self.image = convert_to_webp(self.image)
        
        # Save the instance
        super().save(*args, **kwargs)

        # Delete old image after saving the new one, to prevent data loss if save fails
        if old_image and old_image != self.image:
            if os.path.isfile(old_image.path):
                os.remove(old_image.path)
    
    def get_absolute_url(self):
        return reverse('blog:post_detail', kwargs={'slug': self.slug})
    
    def is_public(self):
        return self.privacy == 'public'

class Comment(models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self):
        return f"Comment by {self.author.username} on {self.post.title}"


class PostLike(models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='post_likes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('post', 'user')

    def __str__(self):
        return f"{self.user.username} likes {self.post.title}"


class SavedPost(models.Model):
    post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='saved_by')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_posts')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('post', 'user')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} saved {self.post.title}"
