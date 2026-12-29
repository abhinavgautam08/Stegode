"""
Video Meetings views for Stegode.

Routes (see meetings/urls.py):
- /meetings/               -> Join a room by code & manage hosted meetings
- /meetings/new/           -> Create and optionally schedule a meeting room
- /meetings/<code>/        -> Meeting room with browser camera/mic/screen preview
- /meetings/<code>/toggle/ -> End or reopen a meeting room (host/staff only)
- /meetings/<code>/delete/ -> Delete a meeting from history (host/staff only)
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.dateparse import parse_datetime

from .models import Meeting


@login_required
def index(request):
    if request.method == 'POST':
        code = request.POST.get('code', '').strip().lower()
        if code:
            if Meeting.objects.filter(code=code).exists():
                return redirect('meetings:room', code=code)
            messages.error(request, f'No meeting found with code "{code}".')

    my_meetings = Meeting.objects.filter(host=request.user)
    return render(request, 'meetings/index.html', {'meetings': my_meetings})


@login_required
def create_meeting(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        scheduled_raw = request.POST.get('scheduled_for', '').strip()
        scheduled_for = parse_datetime(scheduled_raw) if scheduled_raw else None

        if not title:
            messages.error(request, 'Meeting title is required.')
        else:
            meeting = Meeting.objects.create(
                host=request.user,
                title=title,
                description=description,
                scheduled_for=scheduled_for,
            )
            messages.success(request, f'Meeting "{meeting.title}" created!')
            return redirect('meetings:room', code=meeting.code)

    return render(request, 'meetings/create.html')


@login_required
def room(request, code):
    meeting = get_object_or_404(Meeting.objects.select_related('host'), code=code)
    return render(request, 'meetings/room.html', {'meeting': meeting})


@login_required
def toggle_meeting(request, code):
    meeting = get_object_or_404(Meeting, code=code)
    if request.method == 'POST' and (request.user == meeting.host or request.user.is_staff):
        meeting.is_active = not meeting.is_active
        meeting.save(update_fields=['is_active'])
        messages.info(request, f'Meeting marked as {"active" if meeting.is_active else "ended"}.')
    return redirect('meetings:index')


@login_required
def delete_meeting(request, code):
    """Remove a hosted meeting from history (host or staff only)."""
    meeting = get_object_or_404(Meeting, code=code)
    if request.method == 'POST' and (request.user == meeting.host or request.user.is_staff):
        title = meeting.title
        meeting.delete()
        messages.success(request, f'Deleted meeting "{title}".')
    return redirect('meetings:index')
