from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from listings.dashboards import admin_dashboard, owner_dashboard, renter_dashboard
from .forms import UserRegistrationForm
from .models import UserProfile


def register(request):
    """User registration"""
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(
                user=user,
                user_type=form.cleaned_data['user_type'],
                phone=form.cleaned_data['phone']
            )
            login(request, user)
            messages.success(request, 'Registration successful!')
            return redirect('dashboard')
    else:
        form = UserRegistrationForm()

    return render(request, 'registration/register.html', {'form': form})


def logout_view(request):
    """User logout"""
    if request.method == 'POST':
        logout(request)
        messages.success(request, 'You have been logged out successfully.')
        return redirect('home')
    else:
        logout(request)
        messages.success(request, 'You have been logged out successfully.')
        return redirect('home')


@login_required
def dashboard(request):
    profile = get_object_or_404(UserProfile, user=request.user)
    if profile.user_type == 'renter':
        return renter_dashboard(request)
    if profile.user_type == 'owner':
        return owner_dashboard(request)
    return admin_dashboard(request)


@login_required
def toggle_user_status(request, pk):
    """Toggle user active status (Admin only)"""
    profile = get_object_or_404(UserProfile, user=request.user)
    if profile.user_type != 'admin':
        messages.error(request, 'Unauthorized access.')
        return redirect('home')

    user = get_object_or_404(User, pk=pk)

    if request.method == 'POST':
        user.is_active = not user.is_active
        user.save()

        status = "activated" if user.is_active else "deactivated"
        messages.success(request, f'User {user.username} has been {status}.')

    return redirect('dashboard')
