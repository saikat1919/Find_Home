from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import UserProfile
from listings.models import HouseListing
from .models import ChatMessage


@login_required
def chat_view(request, pk):
    """Chat between renter and owner"""
    listing = get_object_or_404(HouseListing, pk=pk)
    profile = get_object_or_404(UserProfile, user=request.user)

    if profile.user_type == 'renter':
        other_user = listing.owner
    elif profile.user_type == 'owner' and listing.owner == request.user:
        renter_id = request.GET.get('renter_id')
        if renter_id:
            other_user = get_object_or_404(User, pk=renter_id)
        else:
            messages.error(request, 'Renter not specified.')
            return redirect('listing_detail', pk=pk)
    else:
        messages.error(request, 'Unauthorized access.')
        return redirect('listing_detail', pk=pk)

    messages_list = ChatMessage.objects.filter(
        listing=listing,
        sender__in=[request.user, other_user],
        receiver__in=[request.user, other_user]
    )

    ChatMessage.objects.filter(
        listing=listing,
        sender=other_user,
        receiver=request.user,
        is_read=False
    ).update(is_read=True)

    context = {
        'listing': listing,
        'other_user': other_user,
        'messages': messages_list,
    }

    return render(request, 'chat/chat.html', context)


@login_required
@require_POST
def send_message(request, pk):
    """Send chat message"""
    listing = get_object_or_404(HouseListing, pk=pk)
    receiver_id = request.POST.get('receiver_id')
    message_content = request.POST.get('message')

    if receiver_id and message_content:
        receiver = get_object_or_404(User, pk=receiver_id)

        ChatMessage.objects.create(
            listing=listing,
            sender=request.user,
            receiver=receiver,
            message=message_content
        )

        return JsonResponse({'success': True})

    return JsonResponse({'success': False})
