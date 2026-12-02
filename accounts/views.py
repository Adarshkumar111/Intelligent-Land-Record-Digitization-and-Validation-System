from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import UserLoginForm, UserRegistrationForm


def _redirect_for_user(user):
    """Redirect authenticated user to their role-appropriate dashboard."""
    if user.is_verifier:
        return redirect('dashboard:admin_dashboard')
    return redirect('documents:dashboard')


def register_view(request):
    """Register a new Normal User account and redirect to the login page."""
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Registration successful! Please sign in with your new account.',
            )
            return redirect('accounts:login')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    """Authenticate a user by username or email and redirect to their dashboard."""
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if not form.cleaned_data.get('remember_me'):
                request.session.set_expiry(0)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return _redirect_for_user(user)
    else:
        form = UserLoginForm(request)

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """Log out the current user on POST and redirect to the login page."""
    if request.method == 'POST':
        logout(request)
        messages.info(request, 'You have been logged out successfully.')
    return redirect('accounts:login')


@login_required
def profile_view(request):
    """Display the logged-in user's profile and role."""
    return render(request, 'accounts/profile.html')
