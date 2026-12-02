from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


def verifier_required(view_func):
    """Restrict access to Admin / Verifier users; render 403 access_denied page otherwise."""

    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_verifier:
            return render(request, 'accounts/access_denied.html', status=403)
        return view_func(request, *args, **kwargs)

    return _wrapped
