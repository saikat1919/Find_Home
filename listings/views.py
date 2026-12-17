from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import UserProfile
from .forms import CommentForm, HouseListingForm, ReportForm, RoomCountsForm, SearchForm
from .models import Comment, HouseImage, HouseListing, Interest, Report, SavedListing
from .recommendations import similar_homes


def home(request):
    """Homepage with search functionality"""
    form = SearchForm(request.GET)
    listings = HouseListing.objects.filter(status='available', is_reported=False).order_by("-created_at")

    if form.is_valid():
        query = form.cleaned_data.get('query')
        house_type = form.cleaned_data.get('house_type')
        min_rent = form.cleaned_data.get('min_rent')
        max_rent = form.cleaned_data.get('max_rent')

        if query:
            listings = listings.filter(
                Q(area__icontains=query) |
                Q(address__icontains=query) |
                Q(title__icontains=query)
            )

        if house_type:
            listings = listings.filter(house_type=house_type)

        if min_rent:
            listings = listings.filter(rent__gte=min_rent)

        if max_rent:
            listings = listings.filter(rent__lte=max_rent)

    paginator = Paginator(listings, 12)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'listings/home.html', {'form': form, 'listings': page})


@login_required
def create_listing(request):
    """Create new house listing (Owner only)"""
    profile = get_object_or_404(UserProfile, user=request.user)
    if profile.user_type != 'owner':
        messages.error(request, 'Only owners can create listings.')
        return redirect('home')

    if request.method == 'POST':
        form = HouseListingForm(request.POST)
        images = request.FILES.getlist('images')

        if form.is_valid():
            listing = form.save(commit=False)
            listing.owner = request.user
            listing.save()

            for image in images:
                HouseImage.objects.create(listing=listing, image=image)

            messages.success(request, 'Listing created successfully!')
            return redirect('dashboard')
    else:
        form = HouseListingForm()

    return render(request, 'listings/create.html', {'form': form})


def listing_detail(request, pk):
    """Detailed view of a house listing"""
    listing = get_object_or_404(HouseListing, pk=pk)
    can_edit_rooms = (
        request.user.pk == listing.owner_id
        and UserProfile.objects.filter(user=request.user, user_type='owner').exists()
    )
    room_form = None
    if request.method == 'POST':
        if not can_edit_rooms:
            raise PermissionDenied
        room_form = RoomCountsForm(request.POST, instance=listing)
        if room_form.is_valid():
            listing.save(update_fields=RoomCountsForm.Meta.fields + ['updated_at'])
            messages.success(request, 'Room counts updated.')
            return redirect(listing)
    elif can_edit_rooms:
        room_form = RoomCountsForm(instance=listing)

    return render_listing_detail(request, listing, room_form)


def render_listing_detail(request, listing, room_form):
    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedListing.objects.filter(user=request.user, listing=listing).exists()

    context = {
        'listing': listing,
        'comments': listing.comments.filter(parent=None),
        'room_form': room_form,
        'is_saved': is_saved,
        'comment_form': CommentForm(),
        'report_form': ReportForm(),
    }
    profile = getattr(request.user, 'userprofile', None)
    if profile and profile.user_type == 'renter':
        context['similar_homes'] = similar_homes(listing)

    return render(request, 'listings/detail.html', context)


@login_required
@require_POST
def save_listing(request, pk):
    """Save/unsave a listing"""
    listing = get_object_or_404(HouseListing, pk=pk)
    saved, created = SavedListing.objects.get_or_create(user=request.user, listing=listing)

    if not created:
        saved.delete()
    return JsonResponse({'saved': created})


@login_required
@require_POST
def show_interest(request, pk):
    """Show interest in a listing"""
    listing = get_object_or_404(HouseListing, pk=pk)
    profile = get_object_or_404(UserProfile, user=request.user)

    if profile.user_type != 'renter':
        return JsonResponse({'error': 'Only renters can show interest'})

    _, created = Interest.objects.get_or_create(
        renter=request.user,
        listing=listing,
        defaults={'message': f'{request.user.get_full_name()} is interested in visiting your property.'}
    )

    if created:
        return JsonResponse({'success': True, 'message': 'Interest shown successfully!'})
    return JsonResponse({'success': False, 'message': 'You have already shown interest in this property.'})


@login_required
@require_POST
def add_comment(request, pk):
    """Add comment to a listing"""
    listing = get_object_or_404(HouseListing, pk=pk)
    form = CommentForm(request.POST)

    if not form.is_valid():
        return JsonResponse({'success': False})

    comment = form.save(commit=False)
    comment.listing = listing
    comment.author = request.user
    parent_id = request.POST.get('parent_id')
    if parent_id:
        comment.parent = get_object_or_404(Comment, pk=parent_id, listing=listing)

    comment.save()
    return JsonResponse({'success': True})


@login_required
def update_listing_status(request, pk):
    """Update listing status (Owner only)"""
    listing = get_object_or_404(HouseListing, pk=pk, owner=request.user)

    if request.method == 'POST':
        status = request.POST.get('status')
        if status in ['available', 'booked']:
            listing.status = status
            listing.save()
            messages.success(request, f'Listing status updated to {status}.')

    return redirect('dashboard')


@login_required
@require_POST
def report_listing(request, pk):
    """Report a false advertisement"""
    listing = get_object_or_404(HouseListing, pk=pk)
    form = ReportForm(request.POST)

    if form.is_valid():
        report = form.save(commit=False)
        report.listing = listing
        report.reporter = request.user
        report.save()

        return JsonResponse({'success': True, 'message': 'Report submitted successfully.'})

    return JsonResponse({'success': False, 'message': 'Please provide a valid reason for reporting.'})


@login_required
def admin_resolve_report(request, pk):
    """Admin resolves a report"""
    profile = get_object_or_404(UserProfile, user=request.user)
    if profile.user_type != 'admin':
        messages.error(request, 'Unauthorized access.')
        return redirect('home')

    report = get_object_or_404(Report, pk=pk)

    if request.method == 'POST':
        action = request.POST.get('action', 'dismiss')
        if action == 'remove':
            report.listing.delete()
            messages.success(request, 'False advertisement removed.')
        elif action == 'dismiss':
            report.is_resolved = True
            report.save(update_fields=['is_resolved'])
            messages.success(request, 'Report marked as resolved.')

    return redirect('dashboard')
