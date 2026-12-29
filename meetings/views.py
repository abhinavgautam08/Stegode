"""
Video Meetings views for Stegode.

Routes (see meetings/urls.py):
- /meetings/               -> Join a room by code & manage hosted meetings
- /meetings/new/           -> Create and optionally schedule a meeting room
- /meetings/<code>/        -> Meeting room with browser camera/mic/screen preview
- /meetings/<code>/toggle/ -> End or reopen a meeting room (host/staff only)
- /meetings/<code>/delete/ -> Delete a meeting from history (host/staff only)
"""

import json
import time

from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.dateparse import parse_datetime

from .models import Meeting

PEER_TTL = 30  # seconds before an inactive peer drops out
INBOX_TTL = 30  # seconds before unclaimed WebRTC messages expire


def _peers_key(code):
    return f'meeting_peers:{code}'


def _inbox_key(code, peer_id):
    return f'meeting_inbox:{code}:{peer_id}'


def _active_peers(code):
    now = time.time()
    peers = cache.get(_peers_key(code), {})
    return {pid: info for pid, info in peers.items() if now - info.get('ts', 0) < PEER_TTL}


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


@login_required
def signal_api(request, code):
    """
    Lightweight WebRTC signaling relay using LocMemCache (no Redis/Channels needed).

    - GET  ?peer=<id> -> heartbeat, list active peers, and pop your pending signals
    - POST JSON {action, peer, to?, data?} -> join, leave, or relay offer/answer/ice
    """
    get_object_or_404(Meeting, code=code)

    if request.method == 'GET':
        peer_id = request.GET.get('peer', '').strip()
        if not peer_id:
            return JsonResponse({'error': 'peer required'}, status=400)

        peers = _active_peers(code)
        peers[peer_id] = {
            'username': request.user.username,
            'name': request.user.full_name or request.user.username,
            'ts': time.time(),
        }
        cache.set(_peers_key(code), peers, timeout=PEER_TTL * 2)

        inbox_k = _inbox_key(code, peer_id)
        signals = cache.get(inbox_k, [])
        if signals:
            cache.delete(inbox_k)

        others = [
            {'id': pid, 'username': info['username'], 'name': info['name']}
            for pid, info in peers.items()
            if pid != peer_id
        ]
        return JsonResponse({'peers': others, 'signals': signals})

    if request.method == 'POST':
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({'error': 'invalid json'}, status=400)

        action = payload.get('action', '')
        peer_id = str(payload.get('peer', '')).strip()
        if not peer_id:
            return JsonResponse({'error': 'peer required'}, status=400)

        peers = _active_peers(code)

        if action == 'leave':
            peers.pop(peer_id, None)
            cache.set(_peers_key(code), peers, timeout=PEER_TTL * 2)
            cache.delete(_inbox_key(code, peer_id))
            return JsonResponse({'ok': True})

        if action == 'join':
            peers[peer_id] = {
                'username': request.user.username,
                'name': request.user.full_name or request.user.username,
                'ts': time.time(),
            }
            cache.set(_peers_key(code), peers, timeout=PEER_TTL * 2)
            return JsonResponse({
                'ok': True,
                'peers': [
                    {'id': pid, 'username': info['username'], 'name': info['name']}
                    for pid, info in peers.items()
                    if pid != peer_id
                ],
            })

        if action in ('offer', 'answer', 'ice'):
            target = str(payload.get('to', '')).strip()
            if not target or target not in peers:
                return JsonResponse({'ok': False, 'error': 'peer not found'}, status=404)
            inbox_k = _inbox_key(code, target)
            box = cache.get(inbox_k, [])
            box.append({
                'type': action,
                'from': peer_id,
                'name': request.user.full_name or request.user.username,
                'data': payload.get('data'),
            })
            cache.set(inbox_k, box[-50:], timeout=INBOX_TTL)
            return JsonResponse({'ok': True})

        return JsonResponse({'error': 'unknown action'}, status=400)

    return JsonResponse({'error': 'method not allowed'}, status=405)
