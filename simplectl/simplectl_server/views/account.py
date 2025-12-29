# Path: simplectl/simplectl_server/views/account.py
# Description: Provide Simplectl account signup and profile views.
"""Account views for Simplectl authentication flows."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from simplectl_server.forms import CustomUserCreationForm
from simplectl_server.models import EnrollmentToken
from simplectl_server.services import enrollment_tokens


@login_required
def account(request):
    """Render the account profile page."""
    token_record = EnrollmentToken.objects.filter(user=request.user).first()
    token_value = request.session.pop("enrollment_token_plaintext", None)
    if token_record is None:
        token_value, token_record = enrollment_tokens.create_enrollment_token(
            user=request.user
        )
        request.session["enrollment_token_plaintext"] = token_value
    context = {
        "token_prefix": getattr(token_record, "token_prefix", ""),
        "token_value": token_value,
    }
    return render(request, "account.html", context)


@login_required
@require_POST
def rotate_enrollment_token(request):
    """Rotate the enrollment token for the current user."""
    token_value, _token_record = enrollment_tokens.create_enrollment_token(
        user=request.user
    )
    request.session["enrollment_token_plaintext"] = token_value
    messages.success(request, "Enrollment token rotated.")
    return redirect("account")


def signup(request):
    """Create a new Simplectl account and sign the user in."""
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            token_value, _token_record = enrollment_tokens.create_enrollment_token(
                user=user
            )
            login(request, user)
            request.session["enrollment_token_plaintext"] = token_value
            messages.success(request, "Account created.")
            return redirect("home")
    else:
        form = CustomUserCreationForm()
    return render(request, "signup.html", {"form": form})
