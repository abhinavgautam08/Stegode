"""
1-to-1 Messaging views for Stegode.

Routes (see chat/urls.py):
- /chat/                     -> Inbox listing conversations & friends
- /chat/with/<username>/     -> Open or create a chat with another user
- /chat/<id>/                -> Full conversation page + send message (POST)
- /chat/<id>/messages/       -> JSON polling endpoint for new messages
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse, Http404
from django.utils import timezone

from accounts.models import CustomUser
from .models import Conversation, Message


@login_required
def inbox(request):
    conversations = Conversation.objects.filter(
        Q(user1=request.user) | Q(user2=request.user)
    ).select_related('user1', 'user2')

    convo_items = []
    for convo in conversations:
        other = convo.other_user(request.user)
        last_msg = convo.messages.order_by('-created_at').first()
        unread = convo.messages.filter(is_read=False).exclude(sender=request.user).count()
        convo_items.append({
            'conversation': convo,
            'other': other,
            'last_message': last_msg,
            'unread': unread,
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

    if request.method == 'POST':
        body = request.POST.get('body', '').strip()
        if body:
            msg = Message.objects.create(conversation=convo, sender=request.user, body=body[:2000])
            convo.updated_at = timezone.now()
            convo.save(update_fields=['updated_at'])
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'id': msg.id,
                    'sender': msg.sender.username,
                    'body': msg.body,
                    'is_mine': True,
                    'created_at': msg.created_at.strftime('%H:%M'),
                })
        return redirect('chat:conversation_detail', pk=convo.pk)

    # Mark incoming messages as read
    convo.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)
    msgs = convo.messages.select_related('sender').all()

    return render(request, 'chat/conversation.html', {
        'conversation': convo,
        'other': other,
        'messages_list': msgs,
    })


@login_required
def messages_api(request, pk):
    convo = get_object_or_404(Conversation, pk=pk)
    if request.user.id not in (convo.user1_id, convo.user2_id):
        return JsonResponse({'error': 'Forbidden'}, status=403)

    after_id = request.GET.get('after', '0')
    try:
        after_id = int(after_id)
    except ValueError:
        after_id = 0

    new_msgs = convo.messages.select_related('sender').filter(id__gt=after_id)
    # Mark fetched incoming messages as read
    new_msgs.exclude(sender=request.user).filter(is_read=False).update(is_read=True)

    data = [
        {
            'id': m.id,
            'sender': m.sender.username,
            'body': m.body,
            'is_mine': m.sender_id == request.user.id,
            'created_at': m.created_at.strftime('%H:%M'),
        }
        for m in new_msgs
    ]
    return JsonResponse({'messages': data})
