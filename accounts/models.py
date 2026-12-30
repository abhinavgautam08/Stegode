from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone
import secrets
import string
import os
from datetime import timedelta
from utils.image_utils import convert_to_webp
from utils.encryption import encrypt_text, decrypt_text
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

def user_profile_path(instance, filename):
    # File will be uploaded to MEDIA_ROOT/user_<id>/<filename>
    # We'll convert to WebP in the save method, so we don't need to worry about extension here
    new_filename = f"{instance.username}"
    return f'profile_pics/user_{instance.username}/{new_filename}.webp'

class CustomUserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        if not username:
            raise ValueError('The Username field must be set')
        
        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(username, email, password, **extra_fields)

class CustomUser(AbstractBaseUser, PermissionsMixin):
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=15)
    phone_privacy = models.BooleanField(default=False, help_text="If enabled, your phone number will be private")
    profile_picture = models.ImageField(upload_to=user_profile_path, null=True, blank=True, default='profile_pics/default.png')
    
    # IP and location tracking
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    
    # Account status
    is_active = models.BooleanField(default=False)  # False until email verification
    is_staff = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)
    
    # Timestamps
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    
    # Account change tracking
    last_username_change = models.DateTimeField(null=True, blank=True)
    username_changes_count = models.PositiveSmallIntegerField(default=0)
    last_email_change = models.DateTimeField(null=True, blank=True)
    email_changes_count = models.PositiveSmallIntegerField(default=0)
    last_phone_change = models.DateTimeField(null=True, blank=True)
    phone_changes_count = models.PositiveSmallIntegerField(default=0)

    # Stored encrypted in the database using utils/encryption.py.
    totp_secret = models.CharField(max_length=255, blank=True, null=True)
    totp_enabled = models.BooleanField(default=False)

    def set_totp_secret(self, raw_secret):
        """Encrypt and store a user's 2FA secret key."""
        self.totp_secret = encrypt_text(raw_secret)

    def get_totp_secret(self):
        """Read and decrypt a user's 2FA secret key."""
        return decrypt_text(self.totp_secret)

    # Social profile links (optional — shown as icons on profile pages when filled)
    github_url = models.URLField(blank=True, default='')
    linkedin_url = models.URLField(blank=True, default='')
    twitter_url = models.URLField(blank=True, default='')
    website_url = models.URLField(blank=True, default='')

    def social_links(self):
        items = [
            ('GitHub', 'bi-github', self.github_url),
            ('LinkedIn', 'bi-linkedin', self.linkedin_url),
            ('X / Twitter', 'bi-twitter-x', self.twitter_url),
            ('Website', 'bi-globe2', self.website_url),
        ]
        return [{'name': name, 'icon': icon, 'url': url} for name, icon, url in items if url]

    @property
    def role_name(self):
        """Simple role label following: Super Admin -> Admin -> User."""
        if self.is_superuser:
            return 'Super Admin'
        if self.is_staff:
            return 'Admin'
        return 'User'

    objects = CustomUserManager()
    
    USERNAME_FIELD = 'username'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['email', 'full_name', 'phone']
    
    

    def __str__(self):
        return self.username
    
    def save(self, *args, **kwargs):
        # Check if the instance is being created or updated
        is_new = not self.pk
        old_profile_picture = None

        if not is_new:
            try:
                old_instance = CustomUser.objects.get(pk=self.pk)
                old_profile_picture = old_instance.profile_picture
            except CustomUser.DoesNotExist:
                pass # Should not happen if self.pk exists

        # Perform image conversion only if a new image is provided or the image has changed
        if self.profile_picture and (is_new or (old_profile_picture and self.profile_picture != old_profile_picture)):
            if not self.profile_picture.name.lower().endswith('.webp'):
                self.profile_picture = convert_to_webp(self.profile_picture)
        
        # Save the instance
        super().save(*args, **kwargs)

        # Delete old custom profile picture (never delete the shared default avatar)
        if old_profile_picture and old_profile_picture != self.profile_picture:
            old_name = old_profile_picture.name or ''
            if old_name and 'default' not in old_name:
                try:
                    if os.path.isfile(old_profile_picture.path):
                        os.remove(old_profile_picture.path)
                except (OSError, ValueError):
                    pass
    
    def can_change_username(self):
        """Check if user can change username (once every 6 months)"""
        if not self.last_username_change:
            return True
        six_months_ago = timezone.now() - timedelta(days=180)
        return self.last_username_change <= six_months_ago
    
    def can_change_email(self):
        """Check if user can change email (twice per year)"""
        if self.email_changes_count < 2:
            return True
        one_year_ago = timezone.now() - timedelta(days=365)
        return self.last_email_change <= one_year_ago
    
    def can_change_phone(self):
        """Check if user can change phone (only 2 times)"""
        return self.phone_changes_count < 2

class OTP(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    otp_code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    purpose = models.CharField(max_length=20, choices=[
        ('verification', 'Account Verification'),
        ('password_reset', 'Password Reset'),
    ])
    is_used = models.BooleanField(default=False)
    
    @classmethod
    def generate_otp(cls):
        """Generate a safe random 6-digit OTP code."""
        # Use Python's `secrets` module (safer than `random`) for login codes.
        return ''.join(secrets.choice(string.digits) for _ in range(6))
    
    def is_valid(self):
        """Check if OTP is still valid (not expired and not used)"""
        from django.conf import settings
        from django.utils import timezone
        
        expiry_time = getattr(settings, 'OTP_EXPIRY_TIME', 10)  # Default 10 minutes
        expiry = self.created_at + timezone.timedelta(minutes=expiry_time)
        return not self.is_used and timezone.now() <= expiry
    
    def __str__(self):
        return f"{self.user.username} - {self.purpose} - {self.otp_code}"
class FriendRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    )
    
    sender = models.ForeignKey(CustomUser, related_name='sent_friend_requests', on_delete=models.CASCADE)
    receiver = models.ForeignKey(CustomUser, related_name='received_friend_requests', on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('sender', 'receiver')
        
    def __str__(self):
        return f"{self.sender.username} -> {self.receiver.username} ({self.status})"

# Add ManyToMany relationship for friends to CustomUser model
CustomUser.add_to_class('friends', models.ManyToManyField('self', blank=True, symmetrical=True))

class Notification(models.Model):
    recipient = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    actor = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='sent_notifications')
    verb = models.CharField(max_length=255)
    action_object_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    action_object_object_id = models.PositiveIntegerField(null=True, blank=True)
    action_object = GenericForeignKey('action_object_content_type', 'action_object_object_id')
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-timestamp']
        
    def __str__(self):
        if self.actor:
            return f'{self.actor.username} {self.verb} {self.recipient.username}'
        return f'{self.verb} {self.recipient.username}'


class SiteSettings(models.Model):
    """Singleton settings editable from Django Admin (UI colors & social links)."""
    accent_color = models.CharField(
        max_length=7,
        default='#fb923c',
        help_text='Primary accent color hex (e.g. #fb923c orange, #7dd3fc blue, #34d399 green).',
    )
    accent_strong_color = models.CharField(
        max_length=7,
        default='#f97316',
        help_text='Stronger accent color hex for glows & highlights (e.g. #f97316).',
    )
    bg_color = models.CharField(
        max_length=7,
        default='#111115',
        help_text='Main page background color hex (default #111115).',
    )
    surface_color = models.CharField(
        max_length=7,
        default='#16171d',
        help_text='Card & panel surface color hex (default #16171d).',
    )

    # Editable footer branding
    footer_wordmark = models.CharField(
        max_length=40,
        default='Stegode',
        blank=True,
        help_text='Giant outlined wordmark shown behind the footer.',
    )
    footer_tagline = models.CharField(
        max_length=160,
        default='Code, share, connect, and meet — all in one workspace.',
        blank=True,
        help_text='Short tagline shown in the footer.',
    )

    # Social connect links — leave blank to hide a button from the site footer
    github_url = models.URLField(blank=True, default='https://github.com/abhinavgautam08/Stegode')
    discord_url = models.URLField(blank=True, default='')
    linkedin_url = models.URLField(blank=True, default='')
    facebook_url = models.URLField(blank=True, default='')
    twitter_url = models.URLField(blank=True, default='')
    youtube_url = models.URLField(blank=True, default='')
    instagram_url = models.URLField(blank=True, default='')
    website_url = models.URLField(blank=True, default='')

    updated_at = models.DateTimeField(auto_now=True)

    CACHE_KEY = 'stegode_site_settings_v1'

    class Meta:
        verbose_name = 'Site Settings'
        verbose_name_plural = 'Site Settings'

    def __str__(self):
        return 'Site Settings (Theme & Social Links)'

    def save(self, *args, **kwargs):
        from django.core.cache import cache
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    def delete(self, *args, **kwargs):
        return None  # Singleton cannot be deleted

    @classmethod
    def load(cls):
        from django.core.cache import cache
        from django.db.utils import OperationalError, ProgrammingError

        cached = cache.get(cls.CACHE_KEY)
        if cached is not None:
            return cached
        try:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, timeout=300)
            return obj
        except (OperationalError, ProgrammingError):
            # Safe default before migrations are applied
            return cls(pk=1)

    def social_links(self):
        """Return only the social buttons configured by the admin."""
        items = [
            ('GitHub', 'bi-github', self.github_url),
            ('Discord', 'bi-discord', self.discord_url),
            ('LinkedIn', 'bi-linkedin', self.linkedin_url),
            ('Facebook', 'bi-facebook', self.facebook_url),
            ('X / Twitter', 'bi-twitter-x', self.twitter_url),
            ('YouTube', 'bi-youtube', self.youtube_url),
            ('Instagram', 'bi-instagram', self.instagram_url),
            ('Website', 'bi-globe2', self.website_url),
        ]
        return [{'name': name, 'icon': icon, 'url': url} for name, icon, url in items if url]


class TeamMember(models.Model):
    """Track both employees and open-source contributors in one simple table."""
    MEMBER_TYPES = (
        ('employee', 'Employee'),
        ('contributor', 'Contributor'),
    )
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('on_leave', 'On Leave'),
        ('inactive', 'Inactive'),
    )

    # Optional link to a registered Stegode account (blank for external contributors).
    user = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='team_records'
    )
    name = models.CharField(max_length=150)
    member_type = models.CharField(max_length=20, choices=MEMBER_TYPES, default='contributor')
    role_title = models.CharField(max_length=120, blank=True, help_text='e.g. Backend Developer, UI Designer')
    department = models.CharField(max_length=80, blank=True, help_text='e.g. Engineering, Design, Community')
    github_username = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    assigned_task = models.CharField(max_length=200, blank=True, help_text='Current issue, PR, or responsibility')
    joined_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['member_type', 'status', 'name']
        verbose_name = 'Team Member'
        verbose_name_plural = 'Employees & Contributors'

    def __str__(self):
        return f"{self.name} ({self.get_member_type_display()})"


class PersonalAccessToken(models.Model):
    """Hashed API & MCP token so GitHub-only users can authenticate external tools."""
    SCOPE_CHOICES = (
        ('read', 'Read only'),
        ('write', 'Read & write'),
    )

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='api_tokens')
    name = models.CharField(max_length=80)
    prefix = models.CharField(max_length=12)
    # Only the SHA-256 hash is stored — never the raw secret token.
    token_hash = models.CharField(max_length=64, unique=True)
    scope = models.CharField(max_length=10, choices=SCOPE_CHOICES, default='write')
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    @staticmethod
    def hash_token(raw_token):
        import hashlib
        return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

    @classmethod
    def create_for_user(cls, user, name, scope='write'):
        raw_token = 'stg_' + secrets.token_urlsafe(32)
        obj = cls.objects.create(
            user=user,
            name=name[:80],
            prefix=raw_token[:10],
            token_hash=cls.hash_token(raw_token),
            scope=scope if scope in ('read', 'write') else 'write',
        )
        return obj, raw_token

    def __str__(self):
        return f"{self.user.username} — {self.name} ({self.prefix}...)"
