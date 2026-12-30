"""
Accounts, profiles, friend requests, notifications, and 2FA views for Stegode.

Routes (see accounts/urls.py):
- /accounts/register/, /login/, /logout/ -> Core authentication
- /accounts/profile/, /profile/update/   -> Personal profile & editing
- /<username>/                           -> Public user profile
- /accounts/my-friends/, /friend-requests/ -> Friends & pending requests
- /accounts/notifications/               -> Notification feed & mark-all-read
- /accounts/securityauth/, /verify-totp/ -> TOTP two-factor authentication (2FA)
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views import View
from django.http import HttpResponse, JsonResponse
from django.core.cache import cache
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone
from django.urls import reverse
from django.db.models import Q

import pyotp
import base64
import io
import qrcode
import secrets

from utils.rate_limit import get_client_ip, is_rate_limited, clear_rate_limit
from .forms import (
    CustomUserCreationForm,
    CustomAuthenticationForm,
    CustomPasswordResetForm,
    ProfileUpdateForm,
    UserSearchForm,
)
from .models import CustomUser, FriendRequest, Notification, OTP, TeamMember, PersonalAccessToken
from blog.models import BlogPost

def register(request):
    # Unified GitHub OAuth handles both sign-up and sign-in.
    return redirect('accounts:github_login')


def user_login(request):
    # User login is GitHub-only (Django Admin keeps its own login form at /admin/login/).
    if request.method == 'POST':
        messages.info(request, 'Please sign in using your GitHub account.')
        return redirect('accounts:github_login')
    is_returning_user = request.COOKIES.get('stegode_returning_user') == '1'
    return render(request, 'accounts/login.html', {'is_returning_user': is_returning_user})

def user_logout(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    response = redirect('blog:home')
    response.set_cookie('stegode_returning_user', '1', max_age=365 * 24 * 60 * 60, httponly=True, samesite='Lax')
    return response

@login_required
def profile(request):
    user = request.user
    qr_code_svg = None
    totp_secret = None

    if not user.totp_enabled:
        # Generate a new secret if not already in session for the modal
        if 'totp_secret' not in request.session:
            totp_secret = pyotp.random_base32()
            request.session['totp_secret'] = totp_secret
        else:
            totp_secret = request.session['totp_secret']

        # Generate QR code
        totp_uri = pyotp.totp.TOTP(totp_secret).provisioning_uri(
            name=request.user.email,
            issuer_name="Stegode"
        )
        
        # Generate white QR code with transparent background for dark modal
        qr = qrcode.QRCode(version=1, box_size=8, border=1)
        qr.add_data(totp_uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#f8fafc", back_color="transparent").convert("RGBA")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        qr_code_svg = base64.b64encode(buffer.getvalue()).decode('utf-8')
        request.session['qr_code_svg'] = qr_code_svg

    gh_login_for_badge = request.session.get('github_login') or user.username
    contributor_info = _get_github_contributor_info(gh_login_for_badge)

    # Count other active sessions (streamed in chunks for O(1) RAM)
    current_key = request.session.session_key
    user_id_str = str(user.pk)
    other_sessions_count = 0
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator(chunk_size=200):
        if session.session_key == current_key:
            continue
        if str(session.get_decoded().get('_auth_user_id')) == user_id_str:
            other_sessions_count += 1

    context = {
        'qr_code_svg': qr_code_svg,
        'totp_secret': totp_secret,
        'is_contributor': bool(contributor_info),
        'contributor_commits': contributor_info.get('contributions', 0) if contributor_info else 0,
        'other_sessions_count': other_sessions_count,
    }
    return render(request, 'accounts/profile.html', context)

@login_required
def update_profile(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated successfully!')
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=request.user, user=request.user)
    return render(request, 'accounts/update_profile.html', {'form': form})

@login_required
def setup_totp(request):
    user = request.user
    if user.totp_enabled:
        messages.info(request, "Two-factor authentication is already enabled.")
        return redirect('accounts:profile')

    if request.method == 'POST':
        otp_code = request.POST.get('otp_code')
        if not otp_code:
            messages.error(request, "Please enter the OTP code.")
            return redirect('accounts:profile') # Redirect back to profile to show messages

        # Retrieve the secret from session (it was stored there after generation)
        totp_secret = request.session.get('totp_secret')
        if not totp_secret:
            messages.error(request, "TOTP secret not found. Please restart the setup process.")
            return redirect('accounts:profile')

        totp = pyotp.TOTP(totp_secret)
        if totp.verify(otp_code):
            # Save the 2FA secret encrypted so it is safe inside the database.
            user.set_totp_secret(totp_secret)
            user.totp_enabled = True
            user.save()
            messages.success(request, "Two-factor authentication has been successfully enabled!")
            del request.session['totp_secret']  # Clear secret from session
            del request.session['qr_code_svg'] # Clear QR code from session
            return redirect('accounts:profile')
        else:
            messages.error(request, "Invalid OTP code. Please try again.")
            return redirect('accounts:profile') # Redirect back to profile to show messages
    else:
        return redirect('accounts:profile') # Only POST requests are expected for setup_totp now

@login_required
def disable_totp(request):
    user = request.user
    if not user.totp_enabled:
        messages.info(request, "Two-factor authentication is not enabled.")
        return redirect('accounts:profile')

    if request.method == 'POST':
        # In a real application, you might ask for password confirmation here
        user.totp_enabled = False
        user.totp_secret = None  # Clear the secret
        user.save()
        messages.success(request, "Two-factor authentication has been disabled.")
        return redirect('accounts:profile')
    
    return redirect('accounts:profile') # Only POST requests are expected for disable_totp now

def verify_totp(request):
    if request.method == 'POST':
        client_ip = get_client_ip(request)
        if is_rate_limited('totp', client_ip, limit=6, window_seconds=300):
            messages.error(request, 'Too many 2FA attempts. Please wait 5 minutes.')
            return redirect('accounts:login')

        otp_code = request.POST.get('otp_code')
        user_id = request.session.get('mfa_user_id')

        if not user_id or not otp_code:
            messages.error(request, "Invalid request.")
            return redirect('accounts:login')

        user = get_object_or_404(CustomUser, pk=user_id)
        if not user.totp_enabled or not user.totp_secret:
            messages.error(request, "Two-factor authentication is not enabled for this account.")
            return redirect('accounts:login')

        # Decrypt the saved 2FA secret before checking the user's code.
        raw_secret = user.get_totp_secret()
        if not raw_secret:
            messages.error(request, "Could not verify your 2FA secret. Please contact the admin.")
            return redirect('accounts:login')

        totp = pyotp.TOTP(raw_secret)
        if totp.verify(otp_code):
            login(request, user)
            messages.success(request, "Successfully logged in with two-factor authentication!")
            del request.session['mfa_user_id']
            return redirect('blog:home')
        else:
            messages.error(request, "Invalid OTP code. Please try again.")
            return render(request, 'accounts/verify_totp.html', {'username': user.username})
    else:
        # This view should only be accessed via POST from the login view
        messages.error(request, "Access denied.")
        return redirect('accounts:login')


class MyFriendsView(View):
    def dispatch(self, request, *args, **kwargs):
        return login_required(super().dispatch)(request, *args, **kwargs)

    def get(self, request):
        query = request.GET.get('q', '').strip()
        friends = request.user.friends.all()
        if query:
            clean_query = query.lstrip('@')
            friends = friends.filter(
                Q(username__icontains=clean_query) |
                Q(full_name__icontains=query)
            )
        return render(request, 'accounts/my_friends.html', {'friends': friends, 'query': query})

def find_friends(request):
    return HttpResponse("Find Friends Page (Placeholder)")

def _safe_next_url(request, fallback):
    next_url = request.GET.get('next')
    if next_url and next_url.startswith('/') and not next_url.startswith('//'):
        return next_url
    return fallback

@login_required
def friend_requests(request):
    received_requests = FriendRequest.objects.filter(
        receiver=request.user,
        status='pending'
    ).select_related('sender').order_by('-created_at')
    sent_requests = FriendRequest.objects.filter(
        sender=request.user,
        status='pending'
    ).select_related('receiver').order_by('-created_at')
    return render(request, 'accounts/friend_requests.html', {
        'received_requests': received_requests,
        'sent_requests': sent_requests,
    })

@login_required
def cancel_friend_request(request, username):
    target_user = get_object_or_404(CustomUser, username=username)
    deleted, _ = FriendRequest.objects.filter(
        sender=request.user,
        receiver=target_user,
        status='pending'
    ).delete()
    if deleted:
        messages.success(request, f'Friend request to {target_user.username} canceled.')
    else:
        messages.info(request, f'No pending friend request to {target_user.username} found.')
    return redirect(_safe_next_url(request, 'accounts:friend_requests'))

@login_required
def send_friend_request(request, username):
    target_user = get_object_or_404(CustomUser, username=username)
    fallback = f'/{target_user.username}/'
    if target_user == request.user:
        messages.error(request, 'You cannot send a friend request to yourself.')
        return redirect(_safe_next_url(request, 'accounts:profile'))
    if request.user.friends.filter(pk=target_user.pk).exists():
        messages.info(request, f'You are already friends with {target_user.username}.')
        return redirect(_safe_next_url(request, fallback))

    # If the other user already sent a pending request, accept it automatically
    reverse_req = FriendRequest.objects.filter(
        sender=target_user, receiver=request.user, status='pending'
    ).first()
    if reverse_req:
        reverse_req.status = 'accepted'
        reverse_req.save()
        request.user.friends.add(target_user)
        messages.success(request, f'You are now friends with {target_user.username}!')
        return redirect(_safe_next_url(request, fallback))

    fr, created = FriendRequest.objects.get_or_create(
        sender=request.user,
        receiver=target_user,
        defaults={'status': 'pending'}
    )
    if created:
        messages.success(request, f'Friend request sent to {target_user.username}.')
    elif fr.status == 'pending':
        messages.info(request, f'Friend request to {target_user.username} is already pending.')
    else:
        fr.status = 'pending'
        fr.save()
        messages.success(request, f'Friend request sent to {target_user.username}.')
    return redirect(_safe_next_url(request, fallback))

@login_required
def respond_to_friend_request(request, username, response):
    sender = get_object_or_404(CustomUser, username=username)
    fr = FriendRequest.objects.filter(
        sender=sender,
        receiver=request.user,
        status='pending'
    ).first()
    if not fr:
        messages.error(request, f'No pending friend request from {sender.username} found.')
        return redirect(_safe_next_url(request, 'accounts:friend_requests'))

    if response == 'accept':
        fr.status = 'accepted'
        fr.save()
        request.user.friends.add(sender)
        Notification.objects.create(
            recipient=sender,
            actor=request.user,
            verb='accepted your friend request',
        )
        messages.success(request, f'You are now friends with {sender.username}!')
    elif response == 'reject':
        fr.status = 'rejected'
        fr.save()
        messages.info(request, f'Friend request from {sender.username} rejected.')
    else:
        messages.error(request, 'Invalid response.')
    return redirect(_safe_next_url(request, 'accounts:friend_requests'))

@login_required
def remove_friend(request, username):
    if username == "null":
        messages.error(request, "Invalid username provided for removing friend.")
        return redirect('accounts:my_friends')

    target_user = get_object_or_404(CustomUser, username=username)
    if request.user.friends.filter(pk=target_user.pk).exists():
        request.user.friends.remove(target_user)
        messages.success(request, f'{target_user.username} has been removed from your friends.')
    else:
        messages.error(request, f'{target_user.username} is not in your friends list.')
    return redirect('accounts:my_friends')


@login_required
def notifications_view(request):
    items = Notification.objects.filter(recipient=request.user).select_related('actor')[:50]
    return render(request, 'accounts/notifications.html', {'notifications': items})


@login_required
def mark_all_notifications_read(request):
    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
    return redirect('accounts:notifications')

def _send_otp_email(user, otp_code, purpose):
    """Send a 6-digit verification code using Django's SMTP settings."""
    if not getattr(settings, 'EMAIL_HOST_USER', None):
        return False
    subject = 'Stegode Password Reset Code' if purpose == 'password_reset' else 'Stegode Verification Code'
    body = (
        f"Hi {user.full_name or user.username},\n\n"
        f"Your 6-digit Stegode code is: {otp_code}\n\n"
        "This code expires in 10 minutes. If you did not request it, you can safely ignore this email."
    )
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
        return True
    except Exception:
        return False


def verify_otp(request, user_id, purpose):
    if purpose == 'password_reset':
        return redirect('accounts:reset_password_confirm', user_id=user_id)
    messages.info(request, 'Please sign in to continue.')
    return redirect('accounts:login')


def resend_otp(request, user_id, purpose):
    """Create and email a fresh 6-digit OTP code (rate-limited)."""
    client_ip = get_client_ip(request)
    if is_rate_limited('resend_otp', f"{client_ip}:{user_id}", limit=3, window_seconds=600):
        messages.error(request, 'Too many code requests. Please wait 10 minutes.')
        return redirect('accounts:reset_password_confirm', user_id=user_id)

    user = get_object_or_404(CustomUser, pk=user_id)
    # Mark older unused codes for this purpose as used.
    OTP.objects.filter(user=user, purpose=purpose, is_used=False).update(is_used=True)
    otp = OTP.objects.create(user=user, otp_code=OTP.generate_otp(), purpose=purpose)
    sent = _send_otp_email(user, otp.otp_code, purpose)
    if sent:
        messages.success(request, 'A new 6-digit verification code has been emailed to you.')
    else:
        messages.warning(request, 'Email server is not configured yet. Please contact the admin.')
    return redirect('accounts:reset_password_confirm', user_id=user.id)


def forgot_password(request):
    if request.method == 'POST':
        client_ip = get_client_ip(request)
        if is_rate_limited('forgot_pw', client_ip, limit=5, window_seconds=600):
            messages.error(request, 'Too many reset requests. Please wait 10 minutes.')
            return redirect('accounts:forgot_password')

        form = CustomPasswordResetForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            user = CustomUser.objects.filter(email__iexact=email).first()
            if user:
                OTP.objects.filter(user=user, purpose='password_reset', is_used=False).update(is_used=True)
                otp = OTP.objects.create(user=user, otp_code=OTP.generate_otp(), purpose='password_reset')
                _send_otp_email(user, otp.otp_code, 'password_reset')
                messages.success(request, 'If an account exists with that email, a 6-digit reset code has been sent.')
                return redirect('accounts:reset_password_confirm', user_id=user.id)
            messages.success(request, 'If an account exists with that email, a 6-digit reset code has been sent.')
            return redirect('accounts:login')
    else:
        form = CustomPasswordResetForm()
    return render(request, 'accounts/forgot_password.html', {'form': form})


def reset_password_confirm(request, user_id):
    """Verify the 6-digit OTP code and let the user pick a new password."""
    reset_user = get_object_or_404(CustomUser, pk=user_id)
    if request.method == 'POST':
        client_ip = get_client_ip(request)
        if is_rate_limited('reset_confirm', f"{client_ip}:{user_id}", limit=6, window_seconds=300):
            messages.error(request, 'Too many invalid code attempts. Please wait 5 minutes.')
            return redirect('accounts:reset_password_confirm', user_id=user_id)

        otp_code = request.POST.get('otp_code', '').strip()
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'accounts/reset_password_confirm.html', {'reset_user': reset_user})
        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'accounts/reset_password_confirm.html', {'reset_user': reset_user})

        otp = OTP.objects.filter(
            user=reset_user,
            otp_code=otp_code,
            purpose='password_reset',
            is_used=False,
        ).order_by('-created_at').first()

        if not otp or not otp.is_valid():
            messages.error(request, 'Invalid or expired 6-digit code. Please request a new one.')
            return render(request, 'accounts/reset_password_confirm.html', {'reset_user': reset_user})

        reset_user.set_password(new_password)
        reset_user.save(update_fields=['password'])
        otp.is_used = True
        otp.save(update_fields=['is_used'])
        clear_rate_limit('reset_confirm', f"{client_ip}:{user_id}")
        messages.success(request, 'Your password has been updated. You can now sign in.')
        return redirect('accounts:login')

    return render(request, 'accounts/reset_password_confirm.html', {'reset_user': reset_user})


@login_required
def logout_other_sessions(request):
    """Sign out this account from every other browser/device."""
    if request.method != 'POST':
        return redirect('accounts:profile')

    current_key = request.session.session_key
    user_id_str = str(request.user.pk)
    # DSA Optimization: Stream sessions in small chunks (O(1) RAM) and batch-delete
    # matching keys in ONE SQL DELETE query instead of deleting one by one.
    keys_to_delete = []
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator(chunk_size=200):
        if session.session_key == current_key:
            continue
        data = session.get_decoded()
        if str(data.get('_auth_user_id')) == user_id_str:
            keys_to_delete.append(session.session_key)

    removed = len(keys_to_delete)
    if keys_to_delete:
        Session.objects.filter(session_key__in=keys_to_delete).delete()

    if removed:
        messages.success(request, f'Logged out from {removed} other active device(s).')
    else:
        messages.info(request, 'No other active devices found.')
    return redirect('accounts:profile')


@login_required
def tokens_view(request):
    """Manage Personal Access Tokens for API & MCP clients."""
    return render(request, 'accounts/tokens.html', {
        'api_tokens': request.user.api_tokens.all(),
        'new_api_token': request.session.pop('new_api_token', None),
    })


@login_required
def create_api_token(request):
    """Create a hashed Personal Access Token for API & MCP clients."""
    if request.method != 'POST':
        return redirect('accounts:tokens')
    name = request.POST.get('name', '').strip()
    scope = request.POST.get('scope', 'write')
    if not name:
        messages.error(request, 'Token name is required.')
        return redirect('accounts:tokens')
    _, raw_token = PersonalAccessToken.create_for_user(request.user, name, scope=scope)
    request.session['new_api_token'] = raw_token
    messages.success(request, 'Token created! Copy it now — it will not be shown again.')
    return redirect('accounts:tokens')


@login_required
def revoke_api_token(request, token_id):
    """Revoke (delete) one of the user's own API/MCP tokens."""
    if request.method == 'POST':
        deleted, _ = PersonalAccessToken.objects.filter(pk=token_id, user=request.user).delete()
        if deleted:
            messages.success(request, 'Token revoked.')
    return redirect('accounts:tokens')


@login_required
def team_dashboard(request):
    """Manage employees and open-source contributors (Admin / Super Admin only)."""
    if not request.user.is_staff:
        messages.error(request, 'Only Admins can access Team Management.')
        return redirect('blog:home')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        member_type = request.POST.get('member_type', 'contributor')
        if member_type not in ('employee', 'contributor'):
            member_type = 'contributor'
        role_title = request.POST.get('role_title', '').strip()
        department = request.POST.get('department', '').strip()
        github_username = request.POST.get('github_username', '').strip().lstrip('@')
        assigned_task = request.POST.get('assigned_task', '').strip()
        status = request.POST.get('status', 'active')
        if status not in ('active', 'on_leave', 'inactive'):
            status = 'active'

        if not name:
            messages.error(request, 'Name is required.')
        else:
            linked_user = (
                CustomUser.objects.filter(username__iexact=github_username).first()
                if github_username else None
            )
            TeamMember.objects.create(
                user=linked_user,
                name=name[:150],
                member_type=member_type,
                role_title=role_title[:120],
                department=department[:80],
                github_username=github_username[:100],
                assigned_task=assigned_task[:200],
                status=status,
            )
            messages.success(request, f'Added {name} to {member_type}s.')
            return redirect('accounts:team_dashboard')

    member_filter = request.GET.get('type', 'all')
    query = request.GET.get('q', '').strip()
    members = TeamMember.objects.all()

    if member_filter in ('employee', 'contributor'):
        members = members.filter(member_type=member_filter)
    if query:
        members = members.filter(
            Q(name__icontains=query)
            | Q(role_title__icontains=query)
            | Q(department__icontains=query)
            | Q(github_username__icontains=query)
            | Q(assigned_task__icontains=query)
        )

    # Single aggregate query for dashboard counts
    all_members = TeamMember.objects.all()
    counts = {
        'total': all_members.count(),
        'employees': all_members.filter(member_type='employee').count(),
        'contributors': all_members.filter(member_type='contributor').count(),
        'active': all_members.filter(status='active').count(),
        'on_leave': all_members.filter(status='on_leave').count(),
    }

    return render(request, 'accounts/team_dashboard.html', {
        'members': members,
        'counts': counts,
        'member_filter': member_filter,
        'query': query,
    })


@login_required
def team_update_status(request, member_id):
    """Update a team member's status (Admin / Super Admin only)."""
    if request.method == 'POST' and request.user.is_staff:
        member = get_object_or_404(TeamMember, pk=member_id)
        new_status = request.POST.get('status', '')
        if new_status in ('active', 'on_leave', 'inactive'):
            member.status = new_status
            member.save(update_fields=['status', 'updated_at'])
            messages.success(request, f'{member.name} is now {member.get_status_display()}.')
    return redirect('accounts:team_dashboard')


@login_required
def team_delete_member(request, member_id):
    """Delete a team record (Super Admin only)."""
    if request.method == 'POST' and request.user.is_superuser:
        member = get_object_or_404(TeamMember, pk=member_id)
        name = member.name
        member.delete()
        messages.success(request, f'Removed {name} from Team Management.')
    return redirect('accounts:team_dashboard')

def user_profile_by_username(request, username):
    user = get_object_or_404(CustomUser, username=username)
    is_own_profile = request.user.is_authenticated and request.user == user
    is_friend = False
    friend_request_sent = False
    friend_request_received = False

    if request.user.is_authenticated and not is_own_profile:
        is_friend = request.user.friends.filter(username=username).exists()
        friend_request_sent = FriendRequest.objects.filter(sender=request.user, receiver=user, status='pending').exists()
        friend_request_received = FriendRequest.objects.filter(sender=user, receiver=request.user, status='pending').exists()

    posts = BlogPost.objects.filter(author=user, privacy='public').order_by('-created_at')[:5] # Get last 5 public posts
    lookup_login = (request.session.get('github_login') if is_own_profile else None) or user.username
    contributor_info = _get_github_contributor_info(lookup_login)

    # Use 'profile_user' (not 'user') so we never overwrite Django's logged-in
    # `request.user` variable inside the navbar in base.html.
    context = {
        'profile_user': user,
        'is_own_profile': is_own_profile,
        'is_friend': is_friend,
        'friend_request_sent': friend_request_sent,
        'friend_request_received': friend_request_received,
        'posts': posts,
        'is_contributor': bool(contributor_info),
        'contributor_commits': contributor_info.get('contributions', 0) if contributor_info else 0,
    }
    return render(request, 'accounts/public_profile.html', context)


# ---------------------------------------------------------------------------
# Session-based QR Login (Desktop shows QR -> Logged-in device approves POST)
# ---------------------------------------------------------------------------
QR_LOGIN_TTL = 180  # 3 minutes for pending QR code
QR_APPROVED_TTL = 60  # 1 minute to claim after approval


def _qr_cache_key(token):
    # DSA: Hash Map cache key for O(1) lookup and one-time delete on QR claim.
    return f'qr_login:{token}'


def _make_qr_base64(url):
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#111115', back_color='#f8fafc')
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue()).decode('utf-8')


def qr_login(request):
    """Display a short-lived QR code for signing into this browser session."""
    if request.user.is_authenticated:
        return redirect('blog:home')

    # Limit QR creation so bots cannot spam the cache.
    if is_rate_limited('qr_login', get_client_ip(request), limit=12, window_seconds=300):
        messages.error(request, 'Too many QR requests. Please wait a few minutes.')
        return redirect('accounts:login')

    token = secrets.token_urlsafe(32)
    cache.set(_qr_cache_key(token), {'status': 'pending', 'user_id': None}, timeout=QR_LOGIN_TTL)

    confirm_path = reverse('accounts:qr_login_confirm', kwargs={'token': token})
    confirm_url = request.build_absolute_uri(confirm_path)
    qr_code_b64 = _make_qr_base64(confirm_url)
    next_url = _safe_next_url(request, reverse('blog:home'))

    return render(request, 'accounts/qr_login.html', {
        'token': token,
        'confirm_url': confirm_url,
        'qr_code_b64': qr_code_b64,
        'ttl_seconds': QR_LOGIN_TTL,
        'next_url': next_url,
    })


def qr_login_status(request, token):
    """Polling endpoint for the waiting browser session to claim an approved login."""
    next_url = _safe_next_url(request, reverse('blog:home'))
    if request.user.is_authenticated:
        return JsonResponse({'status': 'approved', 'redirect': next_url})

    key = _qr_cache_key(token)
    data = cache.get(key)
    if not data:
        return JsonResponse({'status': 'expired'})

    if data.get('status') == 'approved' and data.get('user_id'):
        user = CustomUser.objects.filter(pk=data['user_id'], is_active=True).first()
        # One-time use: delete immediately before logging in
        cache.delete(key)
        if user:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, f'Signed in via QR as {user.username}.')
            redirect_to = next_url if (not next_url.startswith('/admin') or user.is_staff) else reverse('blog:home')
            response = JsonResponse({'status': 'approved', 'redirect': redirect_to})
            response.set_cookie('stegode_returning_user', '1', max_age=365 * 24 * 60 * 60, httponly=True, samesite='Lax')
            return response
        return JsonResponse({'status': 'expired'})

    if data.get('status') == 'denied':
        cache.delete(key)
        return JsonResponse({'status': 'denied'})

    return JsonResponse({'status': 'pending'})


@login_required
def qr_scan(request):
    """In-app camera scanner to approve a QR Login session from another device."""
    return render(request, 'accounts/qr_scan.html')


@login_required
def qr_login_confirm(request, token):
    """Opened on the already logged-in device after scanning the QR code."""
    key = _qr_cache_key(token)
    data = cache.get(key)

    if not data or data.get('status') != 'pending':
        return render(request, 'accounts/qr_login_confirm.html', {
            'expired': True,
            'token': token,
        })

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'approve':
            cache.set(key, {'status': 'approved', 'user_id': request.user.pk}, timeout=QR_APPROVED_TTL)
            messages.success(request, 'Login approved! Your other device will sign in shortly.')
            return redirect('blog:home')
        cache.set(key, {'status': 'denied', 'user_id': None}, timeout=QR_APPROVED_TTL)
        messages.info(request, 'QR login request denied.')
        return redirect('blog:home')

    return render(request, 'accounts/qr_login_confirm.html', {
        'expired': False,
        'token': token,
    })


# ---------------------------------------------------------------------------
# GitHub OAuth (Sign in / Sign up with GitHub — uses stdlib + requests only)
# ---------------------------------------------------------------------------
def _get_github_contributor_info(github_login):
    """Return contributor dict from cached GitHub repo contributors list (30 min TTL)."""
    if not github_login:
        return None
    cache_key = 'stegode_gh_contributors_map_v1'
    if not github_login:
        return None
    cache_key = 'gh_contributors_map_v2'
    cmap = cache.get(cache_key)
    if cmap is None:
        cmap = {}
        try:
            import requests
            resp = requests.get(
                'https://api.github.com/repos/abhinavgautam08/Stegode/contributors?per_page=100',
                headers={
                    'Accept': 'application/vnd.github+json',
                    'User-Agent': 'Stegode-App',
                },
                timeout=6,
            )
            if resp.status_code == 200:
                for entry in resp.json():
                    login_name = (entry.get('login') or '').lower()
                    if login_name:
                        cmap[login_name] = {'login': entry.get('login'), 'contributions': entry.get('contributions', 0)}
                cache.set(cache_key, cmap, timeout=1800)  # 30 min
            else:
                cache.set(cache_key, cmap, timeout=60)  # retry soon on rate limit
        except Exception:
            cache.set(cache_key, cmap, timeout=60)

    info = cmap.get(github_login.lower())
    if info:
        return info
    # Fallback: recognize contributors registered in Team Management (/accounts/team/)
    if TeamMember.objects.filter(member_type='contributor', github_username__iexact=github_login).exists():
        return {'login': github_login, 'contributions': 0}
    return None


def github_login(request):
    """Redirect the user to GitHub's OAuth authorization page."""
    from urllib.parse import urlencode
    from django.conf import settings

    client_id = getattr(settings, 'GITHUB_CLIENT_ID', '')
    if not client_id:
        messages.error(request, 'GitHub sign-in is not configured yet. Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET in .env.')
        return redirect('accounts:login')

    state = secrets.token_urlsafe(24)
    request.session['github_oauth_state'] = state
    callback_url = request.build_absolute_uri(reverse('accounts:github_callback'))
    params = urlencode({
        'client_id': client_id,
        'redirect_uri': callback_url,
        'scope': 'read:user user:email',
        'state': state,
    })
    return redirect(f'https://github.com/login/oauth/authorize?{params}')


def github_callback(request):
    """Handle GitHub's OAuth callback: sign in existing user or create a new one."""
    import requests
    from django.conf import settings

    expected_state = request.session.pop('github_oauth_state', None)
    received_state = request.GET.get('state')
    code = request.GET.get('code')

    if not expected_state or received_state != expected_state:
        messages.error(request, 'Invalid GitHub login state. Please try again.')
        return redirect('accounts:login')

    if not code:
        messages.error(request, 'GitHub authorization was cancelled.')
        return redirect('accounts:login')

    client_id = getattr(settings, 'GITHUB_CLIENT_ID', '')
    client_secret = getattr(settings, 'GITHUB_CLIENT_SECRET', '')
    if not client_id or not client_secret:
        messages.error(request, 'GitHub OAuth credentials are missing.')
        return redirect('accounts:login')

    callback_url = request.build_absolute_uri(reverse('accounts:github_callback'))
    try:
        token_resp = requests.post(
            'https://github.com/login/oauth/access_token',
            headers={'Accept': 'application/json'},
            data={
                'client_id': client_id,
                'client_secret': client_secret,
                'code': code,
                'redirect_uri': callback_url,
            },
            timeout=10,
        )
        token_data = token_resp.json()
        access_token = token_data.get('access_token')
        if not access_token:
            err_msg = token_data.get('error_description') or token_data.get('error') or 'Unknown error'
            messages.error(request, f'Could not obtain access token from GitHub: {err_msg}')
            return redirect('accounts:login')

        gh_headers = {
            'Authorization': f'Bearer {access_token}',
            'Accept': 'application/vnd.github+json',
        }
        profile_data = requests.get('https://api.github.com/user', headers=gh_headers, timeout=10).json()
        gh_login = (profile_data.get('login') or '').strip()
        gh_name = (profile_data.get('name') or gh_login).strip()
        email = (profile_data.get('email') or '').strip().lower()

        if not email:
            emails_resp = requests.get('https://api.github.com/user/emails', headers=gh_headers, timeout=10)
            if emails_resp.status_code == 200:
                for entry in emails_resp.json():
                    if entry.get('primary') and entry.get('verified'):
                        email = entry.get('email', '').strip().lower()
                        break
                if not email:
                    for entry in emails_resp.json():
                        if entry.get('verified'):
                            email = entry.get('email', '').strip().lower()
                            break

        if not email:
            messages.error(request, 'No verified email found on your GitHub account.')
            return redirect('accounts:login')

        user = CustomUser.objects.filter(email__iexact=email).first()
        is_new = False
        if not user:
            base_username = (gh_login or email.split('@')[0]).lower()[:24] or 'user'
            username = base_username
            counter = 1
            while CustomUser.objects.filter(username__iexact=username).exists():
                username = f'{base_username}{counter}'
                counter += 1
            user = CustomUser(
                username=username,
                email=email,
                full_name=gh_name or username,
                phone='',
                is_active=True,
            )
            user.set_unusable_password()
            user.save()
            is_new = True

        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        if gh_login:
            request.session['github_login'] = gh_login
            # Auto-fill the user's GitHub profile link on sign-in / sign-up.
            gh_profile_url = f'https://github.com/{gh_login}'
            if user.github_url != gh_profile_url:
                user.github_url = gh_profile_url
                user.save(update_fields=['github_url'])

        # Sync GitHub profile picture if missing, default, or broken on disk.
        avatar_url = (profile_data.get('avatar_url') or '').strip()
        pic_name = user.profile_picture.name if user.profile_picture else ''
        has_file_on_disk = False
        if pic_name:
            try:
                import os
                has_file_on_disk = os.path.isfile(user.profile_picture.path)
            except (OSError, ValueError):
                has_file_on_disk = False

        if avatar_url and (not pic_name or 'default' in pic_name or not has_file_on_disk):
            try:
                from django.core.files.base import ContentFile
                from PIL import Image
                img_resp = requests.get(avatar_url, timeout=8)
                if img_resp.status_code == 200 and len(img_resp.content) <= 2 * 1024 * 1024:
                    img = Image.open(io.BytesIO(img_resp.content)).convert('RGB')
                    img.thumbnail((256, 256))
                    webp_buf = io.BytesIO()
                    img.save(webp_buf, format='WEBP', quality=85)
                    user.profile_picture.save(
                        f'{user.username}.webp',
                        ContentFile(webp_buf.getvalue()),
                        save=True,
                    )
            except Exception as err:
                import logging
                logging.getLogger(__name__).warning('GitHub avatar sync failed for %s: %s', user.username, err)
        if is_new:
            messages.success(request, f'Welcome to Stegode, @{user.username}!')
        else:
            messages.success(request, f'Signed in with GitHub as @{user.username}.')
        response = redirect('blog:home')
        response.set_cookie('stegode_returning_user', '1', max_age=365 * 24 * 60 * 60, httponly=True, samesite='Lax')
        return response
    except Exception:
        messages.error(request, 'Something went wrong signing in with GitHub. Please try again.')
        return redirect('accounts:login')

# Add other view functions below this line
