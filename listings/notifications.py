from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import Comment, Interest


def recent_notifications(user):
    since = timezone.now() - timedelta(days=20)
    interests = Interest.objects.filter(listing__owner=user, created_at__gte=since).exclude(renter=user)
    comments = Comment.objects.filter(
        Q(parent__isnull=True, listing__owner=user) | Q(parent__author=user),
        created_at__gte=since,
    ).exclude(author=user)
    return interests, comments


def notification_list(user, unread_only=False):
    interests, comments = recent_notifications(user)
    if unread_only:
        interests = interests.filter(is_read=False)
        comments = comments.filter(is_read=False)

    notices = []
    for interest in interests.select_related('renter', 'listing'):
        notices.append({'kind': 'interest', 'item': interest, 'actor': interest.renter,
                        'action': 'showed interest in'})
    for comment in comments.select_related('author', 'listing'):
        action = 'replied to your comment on' if comment.parent_id else 'commented on'
        notices.append({'kind': 'comment', 'item': comment, 'actor': comment.author, 'action': action})
    return sorted(notices, key=lambda notice: notice['item'].created_at, reverse=True)
