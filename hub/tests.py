"""
Automated tests for Developer Hub (repositories, files, privacy, issues).

Run with:
    python manage.py test hub
"""

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from hub.models import Issue, RepoFile, Repository


class HubCrudAndPrivacyTests(TestCase):
    def setUp(self):
        self.owner = CustomUser.objects.create_user(
            username='devowner',
            email='devowner@example.com',
            full_name='Dev Owner',
            phone='4444444444',
            password='StrongPassword123!',
            is_active=True,
        )
        self.other = CustomUser.objects.create_user(
            username='visitor',
            email='visitor@example.com',
            full_name='Visitor User',
            phone='5555555555',
            password='StrongPassword123!',
            is_active=True,
        )
        self.repo = Repository.objects.create(
            owner=self.owner,
            name='Starter App',
            slug='starter-app',
            description='Test repo',
            language='Python',
            visibility='public',
        )
        self.readme = RepoFile.objects.create(
            repo=self.repo,
            path='README.md',
            content='# Starter',
            updated_by=self.owner,
        )

    def test_owner_can_edit_and_delete_file(self):
        """Repo owners can update and delete files inside their repo."""
        self.client.force_login(self.owner)

        edit_url = reverse('hub:edit_file', kwargs={
            'username': self.owner.username,
            'repo_slug': self.repo.slug,
            'file_id': self.readme.id,
        })
        resp = self.client.post(edit_url, {'path': 'README.md', 'content': '# Updated'})
        self.assertEqual(resp.status_code, 302)
        self.readme.refresh_from_db()
        self.assertEqual(self.readme.content, '# Updated')

        delete_url = reverse('hub:delete_file', kwargs={
            'username': self.owner.username,
            'repo_slug': self.repo.slug,
            'file_id': self.readme.id,
        })
        resp = self.client.post(delete_url)
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(RepoFile.objects.filter(pk=self.readme.id).exists())

    def test_other_user_cannot_delete_owners_file(self):
        """Non-owners are blocked from deleting someone else's repo files."""
        self.client.force_login(self.other)
        delete_url = reverse('hub:delete_file', kwargs={
            'username': self.owner.username,
            'repo_slug': self.repo.slug,
            'file_id': self.readme.id,
        })
        self.client.post(delete_url)
        self.assertTrue(RepoFile.objects.filter(pk=self.readme.id).exists())

    def test_private_repo_hidden_from_other_users(self):
        """Private repositories return 404 to everyone except the owner."""
        private_repo = Repository.objects.create(
            owner=self.owner,
            name='Secret Repo',
            slug='secret-repo',
            visibility='private',
        )
        self.client.force_login(self.other)
        url = reverse('hub:repo_detail', kwargs={
            'username': self.owner.username,
            'repo_slug': private_repo.slug,
        })
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_issue_create_and_toggle(self):
        """Logged-in users can open an issue and its author can close it."""
        self.client.force_login(self.other)
        create_url = reverse('hub:create_issue', kwargs={
            'username': self.owner.username,
            'repo_slug': self.repo.slug,
        })
        self.client.post(create_url, {'title': 'Fix typo', 'body': 'Small fix', 'label': 'bug'})
        issue = Issue.objects.get(repo=self.repo, title='Fix typo')
        self.assertEqual(issue.status, 'open')

        toggle_url = reverse('hub:toggle_issue', kwargs={
            'username': self.owner.username,
            'repo_slug': self.repo.slug,
            'issue_id': issue.id,
        })
        self.client.post(toggle_url)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'closed')
