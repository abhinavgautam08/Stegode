import secrets
import string
from django.db import models
from django.conf import settings


def generate_room_code():
    alphabet = string.ascii_lowercase + string.digits
    return '-'.join(''.join(secrets.choice(alphabet) for _ in range(3)) for _ in range(3))


class Meeting(models.Model):
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='hosted_meetings')
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    code = models.CharField(max_length=20, unique=True, default=generate_room_code, db_index=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.code})"
