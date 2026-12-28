from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, FriendRequest, OTP, FriendRequest, Notification



class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'full_name', 'phone', 'is_active', 'is_suspended', 'totp_enabled', 'ip_address', 'location')
    list_filter = ('is_active', 'is_staff', 'is_suspended', 'totp_enabled')
    search_fields = ('username', 'email', 'full_name', 'phone', 'ip_address', 'location')
    ordering = ('-date_joined',)
    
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

    actions = ['suspend_users', 'activate_users']
    
    def suspend_users(self, request, queryset):
        queryset.update(is_suspended=True)
        self.message_user(request, f"{queryset.count()} users have been suspended.")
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



