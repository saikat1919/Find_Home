from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from chat.inbox import conversations
from listings.notifications import notification_list, recent_notifications


PANEL_TEMPLATES = {
    'chats': 'chat/chats.html',
    'notifications': 'accounts/inbox/notifications.html',
    'dashboard': 'accounts/inbox/dashboard.html',
}


def has_inbox(user):
    profile = getattr(user, 'userprofile', None)
    return profile is not None and profile.user_type in ('owner', 'renter')


def inbox_counts(request):
    if not has_inbox(request.user):
        return {}
    interests, comments = recent_notifications(request.user)
    return {
        'has_inbox': True,
        'unread_chats': request.user.received_messages.filter(is_read=False).count(),
        'unread_notifications': interests.filter(is_read=False).count() + comments.filter(is_read=False).count(),
    }


def panel_context(user, panel):
    if panel == 'chats':
        return {'chats': conversations(user)}
    if panel == 'notifications':
        return {'notices': notification_list(user)}
    return {'chats': conversations(user, unread_only=True), 'notices': notification_list(user, unread_only=True)}


@login_required
@never_cache
def inbox_page(request, panel):
    if not has_inbox(request.user):
        raise PermissionDenied
    context = panel_context(request.user, panel)
    context['panel'] = panel
    context['panel_template'] = PANEL_TEMPLATES[panel]
    return render(request, 'accounts/inbox/page.html', context)


@login_required
@never_cache
def activity(request):
    if not has_inbox(request.user):
        raise PermissionDenied
    data = inbox_counts(request)
    panel = request.GET.get('panel')
    if panel in PANEL_TEMPLATES:
        data['html'] = render_to_string(PANEL_TEMPLATES[panel], panel_context(request.user, panel))
    return JsonResponse(data)


@login_required
@require_POST
def open_notification(request, kind, pk):
    if not has_inbox(request.user):
        raise PermissionDenied
    interests, comments = recent_notifications(request.user)
    if kind == 'interest':
        item = get_object_or_404(interests, pk=pk)
        destination = reverse('chat_view', args=[item.listing_id]) + f'?renter_id={item.renter_id}'
    elif kind == 'comment':
        item = get_object_or_404(comments, pk=pk)
        destination = reverse('listing_detail', args=[item.listing_id]) + f'#comment-{item.pk}'
    else:
        raise Http404
    item.is_read = True
    item.save(update_fields=['is_read'])
    return redirect(destination)


@login_required
@require_POST
def mark_notifications_read(request):
    if not has_inbox(request.user):
        raise PermissionDenied
    with transaction.atomic():
        for notices in recent_notifications(request.user):
            notices.filter(is_read=False).update(is_read=True)
    return redirect('notifications')
