from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from io import BytesIO
from accounts.models import CustomUser
from blog.models import BlogPost
import os
import tempfile
from django.conf import settings

class WebPConversionTestCase(TestCase):
    def setUp(self):
        # Create a test image (JPEG)
        image_io = BytesIO()
        image = Image.new('RGB', (100, 100), color='red')
        image.save(image_io, format='JPEG')
        image_io.seek(0)
        self.test_image = SimpleUploadedFile(
            'test_image.jpg',
            image_io.read(),
            content_type='image/jpeg'
        )
        
        # Create a test user without a profile picture first
        self.user = CustomUser.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword',
            full_name='Test User',
            phone='+1234567890',
            is_active=True,
            profile_picture=None  # No profile picture initially
        )
    
    def test_profile_picture_webp_conversion(self):
        """Test that profile pictures are converted to WebP format"""
        # Update user with a profile picture
        self.user.profile_picture = self.test_image
        self.user.save()
        
        # Check that the file was saved with WebP extension
        self.assertTrue(self.user.profile_picture.name.endswith('.webp'))
        
        # Check that the file exists
        self.assertTrue(os.path.exists(self.user.profile_picture.path))
    
    def test_blog_image_webp_conversion(self):
        """Test that blog post images are converted to WebP format"""
        # Create a blog post with an image
        blog_post = BlogPost.objects.create(
            title='Test Blog Post',
            content='This is a test blog post',
            author=self.user,
            image=self.test_image
        )
        
        # Check that the file was saved with WebP extension
        self.assertTrue(blog_post.image.name.endswith('.webp'))
        
        # Check that the file exists
        self.assertTrue(os.path.exists(blog_post.image.path))
