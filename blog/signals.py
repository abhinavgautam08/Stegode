from django.db.models.signals import post_delete
from django.dispatch import receiver
from .models import BlogPost
import os

@receiver(post_delete, sender=BlogPost)
def auto_delete_file_on_delete(sender, instance, **kwargs):
    """
    Deletes file from filesystem
    when corresponding `BlogPost` object is deleted.
    """
    if instance.image:
        if os.path.isfile(instance.image.path):
            os.remove(instance.image.path)
