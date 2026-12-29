from django.db import models
from django.conf import settings


class Conversation(models.Model):
    user1 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversations_as_user1'
    )
    user2 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversations_as_user2'
    )
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user1', 'user2')
        ordering = ['-updated_at']

    def other_user(self, current_user):
        return self.user2 if self.user1_id == current_user.id else self.user1

    @classmethod
    def get_or_create_between(cls, a, b):
        # DSA: Canonical pair ordering — always save (smaller_id, larger_id)
        # so Alice->Bob and Bob->Alice map to the exact same chat thread.
        u1, u2 = (a, b) if a.id < b.id else (b, a)
        return cls.objects.get_or_create(user1=u1, user2=u2)

    def __str__(self):
        return f"Chat: {self.user1.username} & {self.user2.username}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    # Text can be empty when the user only sends an image or file.
    body = models.TextField(max_length=2000, blank=True, default='')
    # Optional file or image uploaded inside the chat.
    attachment = models.FileField(upload_to='chat_attachments/', null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def is_image_attachment(self):
        """Return True if the uploaded file is an image we can preview inline."""
        if not self.attachment:
            return False
        name = self.attachment.name.lower()
        return name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))

    def attachment_name(self):
        """Show only the clean file name without folder paths."""
        if not self.attachment:
            return ''
        return self.attachment.name.split('/')[-1]

    def __str__(self):
        preview = self.body[:30] if self.body else self.attachment_name()
        return f"{self.sender.username}: {preview}"
