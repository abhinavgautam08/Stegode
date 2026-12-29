from django.contrib import admin
from .models import Meeting


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ('title', 'code', 'host', 'scheduled_for', 'is_active', 'created_at')
    list_filter = ('is_active',)
