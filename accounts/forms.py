from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from .models import User


class UserRegistrationForm(UserCreationForm):
    """Registration form for new Normal User accounts with duplicate email and password checks."""

    full_name = forms.CharField(
        max_length=150,
        required=True,
        label='Full Name',
        widget=forms.TextInput(attrs={'placeholder': 'Enter your full name'}),
    )
    email = forms.EmailField(
        required=True,
        label='Email',
        widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'}),
    )

    class Meta:
        model = User
        fields = ('full_name', 'username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].label = 'Password'
        self.fields['password2'].label = 'Confirm Password'
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        full_name = self.cleaned_data.get('full_name', '').strip()
        parts = full_name.split(None, 1)
        user.first_name = parts[0] if parts else ''
        user.last_name = parts[1] if len(parts) > 1 else ''
        user.email = self.cleaned_data['email']
        # Public registration always creates a Normal User
        user.role = User.Role.USER
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
        return user


class UserLoginForm(forms.Form):
    """Login form supporting either Username or Email authentication."""

    identifier = forms.CharField(
        max_length=150,
        label='Username or Email',
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter username or email'}
        ),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(
            attrs={'class': 'form-control', 'placeholder': 'Enter password'}
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label='Remember me',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        identifier = cleaned_data.get('identifier', '').strip()
        password = cleaned_data.get('password')

        if identifier and password:
            username = identifier
            if '@' in identifier:
                matched_user = User.objects.filter(email__iexact=identifier).first()
                if matched_user:
                    username = matched_user.username

            self.user_cache = authenticate(self.request, username=username, password=password)
            if self.user_cache is None:
                raise ValidationError('Invalid username/email or password.')
            if not self.user_cache.is_active:
                raise ValidationError('This account is inactive.')

        return cleaned_data

    def get_user(self):
        return self.user_cache
