from uuid import UUID, uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.models import UserProfile
from listings.models import HouseListing
from .models import ChatMessage


def chat_partner(user, listing, renter_id):
    profile = get_object_or_404(UserProfile, user=user)
    if profile.user_type == 'renter' and user.pk != listing.owner_id:
        return listing.owner
    if profile.user_type == 'owner' and user.pk == listing.owner_id:
        if renter_id and str(renter_id).isdecimal():
            return get_object_or_404(User, pk=renter_id, userprofile__user_type='renter')
    raise PermissionDenied


@login_required
@never_cache
def chat_view(request, pk):
    """Chat between renter and owner"""
    listing = get_object_or_404(HouseListing, pk=pk)
    renter_id = request.GET.get('renter_id')
    if request.user.pk == listing.owner_id and not renter_id:
        messages.error(request, 'Renter not specified.')
        return redirect('listing_detail', pk=pk)

    other_user = chat_partner(request.user, listing, renter_id)
    history = ChatMessage.objects.filter(
        Q(sender=request.user, receiver=other_user) | Q(sender=other_user, receiver=request.user),
        listing=listing,
    ).order_by('pk')
    after = request.GET.get('after')
    if after is not None:
        try:
            cursor = int(after)
            if not 0 <= cursor <= 2**63 - 1:
                raise ValueError
        except ValueError:
            return JsonResponse({'error': 'Invalid message number.'}, status=400)
        history = history.filter(pk__gt=cursor)[:100]

    chat_messages = list(history)
    unread = [msg.pk for msg in chat_messages if msg.receiver_id == request.user.pk and not msg.is_read]
    if unread:
        ChatMessage.objects.filter(pk__in=unread).update(is_read=True)
    if after is not None:
        html = render_to_string('chat/messages.html', {'chat_messages': chat_messages, 'user': request.user})
        return JsonResponse({'html': html})

    context = {
        'listing': listing,
        'other_user': other_user,
        'chat_messages': chat_messages,
        'client_id': uuid4(),
    }

    return render(request, 'chat/chat.html', context)


@login_required
@require_POST
def send_message(request, pk):
    """Send chat message"""
    listing = get_object_or_404(HouseListing, pk=pk)
    receiver_id = request.POST.get('receiver_id')
    content = request.POST.get('message', '').strip()
    if not receiver_id or not content:
        return JsonResponse({'success': False})
    receiver = chat_partner(request.user, listing, receiver_id)
    if str(receiver.pk) != receiver_id:
        raise PermissionDenied
    try:
        token = UUID(request.POST['client_id']) if 'client_id' in request.POST else uuid4()
    except ValueError:
        return JsonResponse({'success': False}, status=400)
    message, created = ChatMessage.objects.get_or_create(
        sender=request.user, client_id=token,
        defaults={'listing': listing, 'receiver': receiver, 'message': content},
    )
    if not created and (message.listing_id != pk or message.receiver_id != receiver.pk or message.message != content):
        return JsonResponse({'success': False}, status=409)
    return JsonResponse({'success': True, 'next_client_id': uuid4()})
