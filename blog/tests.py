"""
Automated tests for blog Markdown rendering and @mention notifications.

Run with:
    python manage.py test blog
"""

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser, Notification
from blog.models import BlogPost
from blog.templatetags.stegode_text import render_stegode_text


class BlogFormattingAndMentionTests(TestCase):
    def setUp(self):
        self.author = CustomUser.objects.create_user(
            username='writer',
            email='writer@example.com',
            full_name='Writer User',
            phone='6666666666',
            password='StrongPassword123!',
            is_active=True,
        )
        self.mentioned = CustomUser.objects.create_user(
            username='teammate',
            email='teammate@example.com',
            full_name='Team Mate',
            phone='7777777777',
            password='StrongPassword123!',
            is_active=True,
        )
        self.post = BlogPost.objects.create(
            author=self.author,
            title='Code Notes',
            content='Hello world',
            privacy='public',
        )

    def test_markdown_filter_escapes_html_and_renders_code_and_mentions(self):
        """Raw script tags are escaped while code blocks and @mentions render safely."""
        raw = 'Hi @teammate <script>alert(1)</script>\n```python\nprint("hi")\n```'
        html = str(render_stegode_text(raw))

        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('href="/teammate/"', html)
        self.assertIn('<pre ', html)
        self.assertIn('python', html)

    def test_post_detail_displays_reading_time_rounded_up(self):
        url = reverse('blog:post_detail', kwargs={'slug': self.post.slug})

        for word_count, expected_minutes in ((2, 1), (200, 1), (201, 2)):
            with self.subTest(word_count=word_count):
                self.post.content = ' '.join(['word'] * word_count)
                self.post.save(update_fields=['content'])

                response = self.client.get(url)

                self.assertContains(response, f'<span>{expected_minutes} min read</span>', html=True)

    def test_post_detail_omits_reading_time_for_blank_content(self):
        self.post.content = '   '
        self.post.save(update_fields=['content'])
        url = reverse('blog:post_detail', kwargs={'slug': self.post.slug})

        response = self.client.get(url)

        self.assertNotContains(response, 'min read')

    def test_comment_mention_creates_notification(self):
        """Mentioning @teammate in a comment sends them a notification."""
        self.client.force_login(self.author)
        url = reverse('blog:post_detail', kwargs={'slug': self.post.slug})
        self.client.post(url, {'content': 'Great catch @teammate!'})

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.mentioned,
                actor=self.author,
                verb__icontains='mentioned you',
            ).exists()
        )
