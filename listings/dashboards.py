from django.contrib.auth.models import User
from django.shortcuts import render
from django.utils import timezone

from accounts.inbox import panel_context
from .models import HouseListing, Interest, Report, SavedListing


def renter_dashboard(request):
    saved_listings = SavedListing.objects.filter(user=request.user)
    interests = Interest.objects.filter(renter=request.user)
    context = {'saved_listings': saved_listings, 'interests': interests}
    context.update(panel_context(request.user, 'dashboard'))
    return render(request, 'listings/dashboard/renter.html', context)


def owner_dashboard(request):
    listings = HouseListing.objects.filter(owner=request.user)
    context = panel_context(request.user, 'dashboard')
    context['listings'] = listings
    return render(request, 'listings/dashboard/owner.html', context)


def admin_dashboard(request):
    today = timezone.now().date()

    total_listings = HouseListing.objects.count()
    total_users = User.objects.filter(userprofile__user_type__in=['renter', 'owner']).count()
    pending_reports = Report.objects.filter(is_resolved=False).count()
    new_listings_today = HouseListing.objects.filter(created_at__date=today).count()

    recent_listings = HouseListing.objects.select_related('owner').order_by('-created_at')[:10]
    reports = Report.objects.filter(is_resolved=False).select_related('listing', 'reporter').order_by('-created_at')
    recent_users = User.objects.filter(
        userprofile__user_type__in=['renter', 'owner']
    ).select_related('userprofile').order_by('-date_joined')[:10]

    context = {
        'total_listings': total_listings,
        'total_users': total_users,
        'pending_reports': pending_reports,
        'new_listings_today': new_listings_today,
        'recent_listings': recent_listings,
        'reports': reports,
        'recent_users': recent_users,
    }
    return render(request, 'listings/dashboard/admin.html', context)
