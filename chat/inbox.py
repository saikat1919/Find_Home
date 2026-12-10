from django.db.models import Case, Count, F, Max, Q, When
from django.urls import reverse

from .models import ChatMessage


def conversations(user, unread_only=False):
    messages = ChatMessage.objects.filter(Q(sender=user) | Q(receiver=user))
    if unread_only:
        messages = messages.filter(receiver=user, is_read=False)

    groups = messages.annotate(
        partner_id=Case(When(sender=user, then=F('receiver_id')), default=F('sender_id')),
    ).values('listing_id', 'partner_id').annotate(
        latest=Max('pk'),
        unread=Count('pk', filter=Q(receiver=user, is_read=False)),
    ).order_by('-latest')

    groups = list(groups)
    latest = ChatMessage.objects.select_related('listing', 'sender', 'receiver').in_bulk(
        [group['latest'] for group in groups]
    )
    chats = []
    for group in groups:
        message = latest.get(group['latest'])
        if message is None:
            continue
        partner = message.receiver if message.sender_id == user.pk else message.sender
        url = reverse('chat_view', args=[message.listing_id])
        if user.pk == message.listing.owner_id:
            url += f'?renter_id={partner.pk}'
        chats.append({'partner': partner, 'message': message, 'url': url, 'unread': group['unread']})
    return chats
