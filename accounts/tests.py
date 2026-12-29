"""
Automated tests for Stegode accounts, security, encryption, and roles.

Run with:
    python manage.py test accounts
"""

from django.contrib.admin.sites import AdminSite
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.admin import SiteSettingsAdmin
from accounts.models import CustomUser, OTP, SiteSettings
from blog.models import BlogPost
from utils.encryption import decrypt_text, encrypt_text
from utils.rate_limit import clear_rate_limit, is_rate_limited


class SecurityAndRoleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()
        self.superadmin = CustomUser.objects.create_superuser(
            username='owner',
            email='owner@example.com',
            full_name='Owner Admin',
            phone='1111111111',
            password='StrongPassword123!',
        )
        self.admin = CustomUser.objects.create_user(
            username='modadmin',
            email='mod@example.com',
            full_name='Mod Admin',
            phone='2222222222',
            password='StrongPassword123!',
            is_staff=True,
            is_active=True,
        )
        self.member = CustomUser.objects.create_user(
            username='alice',
            email='alice@example.com',
            full_name='Alice Member',
            phone='3333333333',
            password='StrongPassword123!',
            is_active=True,
        )
        self.post = BlogPost.objects.create(
            author=self.member,
            title='Public Test Post',
            content='Hello Stegode',
            privacy='public',
        )

    def test_role_hierarchy_labels(self):
        """Users map cleanly to Super Admin -> Admin -> User."""
        self.assertEqual(self.superadmin.role_name, 'Super Admin')
        self.assertEqual(self.admin.role_name, 'Admin')
        self.assertEqual(self.member.role_name, 'User')

    def test_only_superadmin_can_change_site_settings(self):
        """Regular Admins cannot edit global theme colors or social links."""
        model_admin = SiteSettingsAdmin(SiteSettings, AdminSite())

        req_super = self.factory.get('/admin/accounts/sitesettings/1/change/')
        req_super.user = self.superadmin
        self.assertTrue(model_admin.has_change_permission(req_super))

        req_admin = self.factory.get('/admin/accounts/sitesettings/1/change/')
        req_admin.user = self.admin
        self.assertFalse(model_admin.has_change_permission(req_admin))

    def test_guests_allowed_on_public_pages_and_blocked_on_private(self):
        """Public pages open without login; private/action pages require login."""
        public_urls = [
            reverse('blog:post_detail', kwargs={'slug': self.post.slug}),
            reverse('hub:index'),
            reverse('user_profile_by_username', kwargs={'username': self.member.username}),
        ]
        for url in public_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Expected 200 for public page {url}')

        protected_urls = [
            reverse('blog:create_post'),
            reverse('blog:saved_posts'),
            reverse('chat:inbox'),
            reverse('meetings:index'),
            reverse('accounts:profile'),
        ]
        for url in protected_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f'Expected redirect for {url}')
            self.assertIn('/accounts/login/', resp['Location'])

    def test_guest_search_hides_user_accounts(self):
        """Searching by email while logged out must not leak user records."""
        resp = self.client.get(reverse('blog:home'), {'q': 'alice@example.com'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context['users']), [])

    def test_encryption_helper_round_trip(self):
        """encrypt_text locks values and decrypt_text unlocks them safely."""
        secret = 'JBSWY3DPEHPK3PXP'
        encrypted = encrypt_text(secret)
        self.assertEqual(decrypt_text(encrypted), secret)
        # Encrypting an already encrypted value should not double-wrap it.
        self.assertEqual(encrypt_text(encrypted), encrypted)
        # Legacy plain-text values remain readable without breaking.
        self.assertEqual(decrypt_text('OLD_PLAIN_SECRET'), 'OLD_PLAIN_SECRET')

    def test_otp_is_six_digits(self):
        """Generated OTP codes are always 6 numeric digits."""
        code = OTP.generate_otp()
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_rate_limiter_blocks_and_resets(self):
        """Cache-based rate limiter stops excess tries and resets cleanly."""
        self.assertFalse(is_rate_limited('login', '1.2.3.4', limit=2, window_seconds=60))
        self.assertFalse(is_rate_limited('login', '1.2.3.4', limit=2, window_seconds=60))
        self.assertTrue(is_rate_limited('login', '1.2.3.4', limit=2, window_seconds=60))

        clear_rate_limit('login', '1.2.3.4')
        self.assertFalse(is_rate_limited('login', '1.2.3.4', limit=2, window_seconds=60))
