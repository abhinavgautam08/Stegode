from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, FriendRequest, OTP, Notification, SiteSettings, TeamMember



class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'role_label', 'email', 'full_name', 'is_active', 'is_suspended', 'totp_enabled', 'ip_address', 'location')
    list_filter = ('is_superuser', 'is_staff', 'is_active', 'is_suspended', 'totp_enabled')
    search_fields = ('username', 'email', 'full_name', 'phone', 'ip_address', 'location')
    ordering = ('-is_superuser', '-is_staff', '-date_joined')

    @admin.display(description='Role')
    def role_label(self, obj):
        return obj.role_name
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('full_name', 'email', 'phone')}),
        ('Tracking', {'fields': ('ip_address', 'location')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
        ('Two-Factor Authentication', {'fields': ('totp_enabled', 'totp_secret')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'full_name', 'email', 'phone', 'password'),
        }),
    )
    
    def get_fieldsets(self, request, obj=None):
        if not obj:  # obj is None when creating a new user
            return self.add_fieldsets
        
        fieldsets = list(super().get_fieldsets(request, obj))
        
        # Find the 'Two-Factor Authentication' fieldset and modify it
        for i, fieldset in enumerate(fieldsets):
            if fieldset[0] == 'Two-Factor Authentication':
                if not request.user.is_superuser:
                    # Remove totp_secret if not superuser
                    fields = list(fieldset[1]['fields'])
                    if 'totp_secret' in fields:
                        fields.remove('totp_secret')
                    fieldsets[i][1]['fields'] = tuple(fields)
                break
        return fieldsets

    def get_readonly_fields(self, request, obj=None):
        """Only a Super Admin can promote/demote Admins or edit Super Admin flags."""
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            readonly.extend(['is_superuser', 'is_staff', 'groups', 'user_permissions'])
        return readonly

    def has_change_permission(self, request, obj=None):
        # Admins cannot edit Super Admin accounts.
        if obj and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        # Nobody below Super Admin can delete a Super Admin or Admin account.
        if obj and (obj.is_superuser or obj.is_staff) and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)

    actions = ['suspend_users', 'activate_users']

    def suspend_users(self, request, queryset):
        # Never suspend a Super Admin; Admins can only suspend regular Users.
        targets = queryset.filter(is_superuser=False)
        if not request.user.is_superuser:
            targets = targets.filter(is_staff=False)
        count = targets.update(is_suspended=True)
        self.message_user(request, f"{count} user(s) have been suspended.")
    suspend_users.short_description = "Suspend selected users"
    
    def activate_users(self, request, queryset):
        queryset.update(is_suspended=False, is_active=True)
        self.message_user(request, f"{queryset.count()} users have been activated.")
    activate_users.short_description = "Activate selected users"

class OTPAdmin(admin.ModelAdmin):
    list_display = ('user', 'otp_code', 'purpose', 'created_at', 'is_used')
    list_filter = ('purpose', 'is_used')
    search_fields = ('user__username', 'user__email', 'otp_code')
    ordering = ('-created_at',)

admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(OTP, OTPAdmin)


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = '__all__'
        widgets = {
            'accent_color': forms.TextInput(attrs={'type': 'color', 'style': 'height:38px;width:72px;padding:2px;cursor:pointer;'}),
            'accent_strong_color': forms.TextInput(attrs={'type': 'color', 'style': 'height:38px;width:72px;padding:2px;cursor:pointer;'}),
            'bg_color': forms.TextInput(attrs={'type': 'color', 'style': 'height:38px;width:72px;padding:2px;cursor:pointer;'}),
            'surface_color': forms.TextInput(attrs={'type': 'color', 'style': 'height:38px;width:72px;padding:2px;cursor:pointer;'}),
        }


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    form = SiteSettingsForm
    fieldsets = (
        ('UI Theme Colors (live across entire site & admin)', {
            'fields': ('accent_color', 'accent_strong_color', 'bg_color', 'surface_color'),
        }),
        ('Footer Branding (editable live)', {
            'fields': ('footer_wordmark', 'footer_tagline'),
        }),
        ('Social Connect Buttons (leave blank to hide)', {
            'fields': (
                'github_url',
                'discord_url',
                'linkedin_url',
                'facebook_url',
                'twitter_url',
                'youtube_url',
                'instagram_url',
                'website_url',
            ),
        }),
    )

    def has_add_permission(self, request):
        from django.db.utils import OperationalError, ProgrammingError
        try:
            return not SiteSettings.objects.exists()
        except (OperationalError, ProgrammingError):
            return False

    def has_change_permission(self, request, obj=None):
        # Only Super Admin can change global site theme & social links.
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        """Skip the 1-row list page and open the singleton Site Settings form directly."""
        from django.shortcuts import redirect
        obj = SiteSettings.load()
        return redirect(f'/admin/accounts/sitesettings/{obj.pk}/change/')


# Hide the redundant legacy django-admin-interface Theme list (still shows old "CodeChemy" name)
try:
    from admin_interface.models import Theme
    admin.site.unregister(Theme)
except Exception:
    pass


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'member_type', 'role_title', 'department', 'github_username', 'status', 'assigned_task', 'joined_date')
    list_filter = ('member_type', 'status', 'department')
    search_fields = ('name', 'role_title', 'department', 'github_username', 'assigned_task')
    ordering = ('member_type', 'status', 'name')
    actions = ['mark_active', 'mark_on_leave', 'mark_inactive']

    def has_delete_permission(self, request, obj=None):
        # Only Super Admin can permanently remove team records.
        return request.user.is_superuser

    def mark_active(self, request, queryset):
        updated = queryset.update(status='active')
        self.message_user(request, f'{updated} member(s) marked active.')
    mark_active.short_description = 'Mark selected as Active'

    def mark_on_leave(self, request, queryset):
        updated = queryset.update(status='on_leave')
        self.message_user(request, f'{updated} member(s) marked on leave.')
    mark_on_leave.short_description = 'Mark selected as On Leave'

    def mark_inactive(self, request, queryset):
        updated = queryset.update(status='inactive')
        self.message_user(request, f'{updated} member(s) marked inactive.')
    mark_inactive.short_description = 'Mark selected as Inactive'



