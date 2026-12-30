from django.urls import path
from . import views


app_name = 'accounts'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('github/login/', views.github_login, name='github_login'),
    path('github/callback/', views.github_callback, name='github_callback'),
    path('qr-login/', views.qr_login, name='qr_login'),
    path('qr-scan/', views.qr_scan, name='qr_scan'),
    path('qr-login/status/<str:token>/', views.qr_login_status, name='qr_login_status'),
    path('qr-login/confirm/<str:token>/', views.qr_login_confirm, name='qr_login_confirm'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('profile/update/', views.update_profile, name='update_profile'),
    
    # Friend-related URLs
    path('my-friends/', views.MyFriendsView.as_view(), name='my_friends'),
    
    path('friend-requests/', views.friend_requests, name='friend_requests'),
    path('cancel-friend-request/<str:username>/', views.cancel_friend_request, name='cancel_friend_request'),
    
    path('send-friend-request/<str:username>/', views.send_friend_request, name='send_friend_request'),
    path('respond-friend-request/<str:username>/<str:response>/', views.respond_to_friend_request, name='respond_to_friend_request'),
    path('remove-friend/<str:username>/', views.remove_friend, name='remove_friend'),
    
    # Notifications
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/read-all/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    
    
    # OTP verification
    path('resend-otp/<int:user_id>/<str:purpose>/', views.resend_otp, name='resend_otp'),

    # Password reset
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/<int:user_id>/', views.reset_password_confirm, name='reset_password_confirm'),

    # TOTP MFA
    path('securityauth/', views.setup_totp, name='setup_totp'),
    path('securityauth/disable/', views.disable_totp, name='disable_totp'),
    path('verify-totp/', views.verify_totp, name='verify_totp'),

    # Session security
    path('sessions/logout-others/', views.logout_other_sessions, name='logout_other_sessions'),

    # Personal Access Tokens (API & MCP)
    path('tokens/', views.tokens_view, name='tokens'),
    path('tokens/create/', views.create_api_token, name='create_api_token'),
    path('tokens/<int:token_id>/revoke/', views.revoke_api_token, name='revoke_api_token'),

    # Employee & Contributor management (Admin / Super Admin)
    path('team/', views.team_dashboard, name='team_dashboard'),
    path('team/<int:member_id>/status/', views.team_update_status, name='team_update_status'),
    path('team/<int:member_id>/delete/', views.team_delete_member, name='team_delete_member'),
]
