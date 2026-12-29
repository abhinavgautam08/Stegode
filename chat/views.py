"""
1-to-1 Messaging views for Stegode.

Routes (see chat/urls.py):
- /chat/                     -> Inbox listing conversations & friends
- /chat/with/<username>/     -> Open or create a chat with another user
- /chat/<id>/                -> Full conversation page + send message/file (POST)
- /chat/<id>/messages/       -> JSON polling endpoint for new messages, online & typing
- /chat/<id>/typing/         -> Tiny cache-only ping when a user is typing
"""

import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.cache import cache
from django.db.models import Q, Count, OuterRef, Subquery
from django.http import JsonResponse, Http404
from django.utils import timezone

from accounts.models import CustomUser
from .models import Conversation, Message

# Simple safety limits for chat file uploads
MAX_CHAT_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_CHAT_EXTENSIONS = {
    '.png', '.jpg', '.jpeg', '.gif', '.webp',
    '.pdf', '.txt', '.md', '.zip', '.csv', '.json',
}


def _online_key(user_id):
    # DSA: Hash Map cache key for O(1) online presence lookup (no DB write).
    return f'chat_online:{user_id}'


def _typing_key(convo_id, user_id):
    # DSA: Hash Map cache key that auto-expires after 5 seconds.
    return f'chat_typing:{convo_id}:{user_id}'


def _serialize_message(msg, current_user_id):
    """Turn a Message model into a simple dictionary for JavaScript."""
    return {
        'id': msg.id,
        'sender': msg.sender.username,
        'body': msg.body,
        'attachment_url': msg.attachment.url if msg.attachment else '',
        'attachment_name': msg.attachment_name(),
        'is_image': msg.is_image_attachment(),
        'is_mine': msg.sender_id == current_user_id,
        'is_read': msg.is_read,
        'created_at': msg.created_at.strftime('%H:%M'),
    }


@login_required
def inbox(request):
    # DSA Optimization: Eliminate the N+1 query loop.
    # Instead of running 2 extra SQL queries per conversation (2N + 1 total),
    # we fetch the newest message text/time and unread count in ONE query using Subquery + Count.
    latest_msg_qs = Message.objects.filter(conversation=OuterRef('pk')).order_by('-created_at')
    conversations = (
        Conversation.objects.filter(Q(user1=request.user) | Q(user2=request.user))
        .select_related('user1', 'user2')
        .annotate(
            unread_count=Count(
                'messages',
                filter=Q(messages__is_read=False) & ~Q(messages__sender=request.user),
            ),
            last_msg_body=Subquery(latest_msg_qs.values('body')[:1]),
            last_msg_attachment=Subquery(latest_msg_qs.values('attachment')[:1]),
            last_msg_time=Subquery(latest_msg_qs.values('created_at')[:1]),
            last_msg_sender_id=Subquery(latest_msg_qs.values('sender_id')[:1]),
        )
    )

    convo_items = []
    for convo in conversations:
        other = convo.other_user(request.user)
        # Keep the same shape inbox.html expects without hitting the database again.
        last_msg = None
        if convo.last_msg_time is not None:
            last_msg = {
                'body': convo.last_msg_body or (convo.last_msg_attachment.split('/')[-1] if convo.last_msg_attachment else ''),
                'created_at': convo.last_msg_time,
                'sender_id': convo.last_msg_sender_id,
            }
        convo_items.append({
            'conversation': convo,
            'other': other,
            'last_message': last_msg,
            'unread': convo.unread_count,
            'is_online': bool(cache.get(_online_key(other.id))),
        })

    friends = request.user.friends.all()
    return render(request, 'chat/inbox.html', {
        'convo_items': convo_items,
        'friends': friends,
    })


@login_required
def start_conversation(request, username):
    target = get_object_or_404(CustomUser, username=username)
    if target == request.user:
        messages.info(request, "You cannot message yourself.")
        return redirect('chat:inbox')
    convo, _ = Conversation.get_or_create_between(request.user, target)
    return redirect('chat:conversation_detail', pk=convo.pk)


@login_required
def conversation_detail(request, pk):
    convo = get_object_or_404(Conversation.objects.select_related('user1', 'user2'), pk=pk)
    if request.user.id not in (convo.user1_id, convo.user2_id):
        raise Http404("Conversation not found")

    other = convo.other_user(request.user)
    # Mark this user as online in cache for 60 seconds (no database write needed).
    cache.set(_online_key(request.user.id), True, timeout=60)

    if request.method == 'POST':
        body = request.POST.get('body', '').strip()
        uploaded = request.FILES.get('attachment')
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        # Validate optional file upload so unsafe or huge files are rejected early.
        if uploaded:
            ext = os.path.splitext(uploaded.name)[1].lower()
            if ext not in ALLOWED_CHAT_EXTENSIONS:
                err = 'That file type is not allowed in chat.'
                if is_ajax:
                    return JsonResponse({'error': err}, status=400)
                messages.error(request, err)
                return redirect('chat:conversation_detail', pk=convo.pk)
            if uploaded.size > MAX_CHAT_FILE_SIZE:
                err = 'File is too large. Maximum size is 5 MB.'
                if is_ajax:
                    return JsonResponse({'error': err}, status=400)
                messages.error(request, err)
                return redirect('chat:conversation_detail', pk=convo.pk)

        if body or uploaded:
            msg = Message.objects.create(
                conversation=convo,
                sender=request.user,
                body=body[:2000],
                attachment=uploaded,
            )
            # Clear typing status right after sending a message.
            cache.delete(_typing_key(convo.pk, request.user.id))
            convo.updated_at = timezone.now()
            convo.save(update_fields=['updated_at'])
            if is_ajax:
                return JsonResponse(_serialize_message(msg, request.user.id))
        return redirect('chat:conversation_detail', pk=convo.pk)

    # Mark incoming messages as read
    convo.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)
    msgs = convo.messages.select_related('sender').all()

    return render(request, 'chat/conversation.html', {
        'conversation': convo,
        'other': other,
        'messages_list': msgs,
        'other_online': bool(cache.get(_online_key(other.id))),
    })


@login_required
def typing_api(request, pk):
    """Save a tiny 5-second cache flag so the other person sees 'typing...'."""
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)

    convo = get_object_or_404(Conversation, pk=pk)
    if request.user.id not in (convo.user1_id, convo.user2_id):
        return JsonResponse({'error': 'Forbidden'}, status=403)

    cache.set(_online_key(request.user.id), True, timeout=60)
    cache.set(_typing_key(convo.pk, request.user.id), True, timeout=5)
    return JsonResponse({'ok': True})


@login_required
def messages_api(request, pk):
    convo = get_object_or_404(Conversation, pk=pk)
    if request.user.id not in (convo.user1_id, convo.user2_id):
        return JsonResponse({'error': 'Forbidden'}, status=403)

    other = convo.other_user(request.user)
    cache.set(_online_key(request.user.id), True, timeout=60)

    after_id = request.GET.get('after', '0')
    try:
        after_id = int(after_id)
    except ValueError:
        after_id = 0

    # DSA: Cursor-based fetch — only ask the database for messages newer than `after_id`
    # instead of re-downloading the entire chat history on every poll.
    new_msgs = convo.messages.select_related('sender').filter(id__gt=after_id)
    # Mark fetched incoming messages as read
    new_msgs.exclude(sender=request.user).filter(is_read=False).update(is_read=True)

    # Also return IDs of my messages that the other person has read (for ✓✓).
    read_ids = list(
        convo.messages.filter(sender=request.user, is_read=True).values_list('id', flat=True)[:200]
    )

    return JsonResponse({
        'messages': [_serialize_message(m, request.user.id) for m in new_msgs],
        'read_ids': read_ids,
        'other_online': bool(cache.get(_online_key(other.id))),
        'other_typing': bool(cache.get(_typing_key(convo.pk, other.id))),
    })
