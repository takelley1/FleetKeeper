# Path: simplectl/simplectl_server/views/account.py
# Description: Provide Simplectl account signup and profile views.
"""Provide account views for Simplectl authentication flows."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.messages import get_messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from simplectl_server.forms import (
    AccountEmailForm,
    AccountPasswordForm,
    CustomUserCreationForm,
)
from simplectl_server.services import enrollment_tokens


def _pop_success_message(request: HttpRequest) -> str:
    """Return the first success message for the account page.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        str: The success message text or an empty string.

    """
    for message in get_messages(request):
        if message.level == messages.SUCCESS:
            return message.message
    return ""


def _build_account_context(
    request: HttpRequest,
    email_form: AccountEmailForm | None = None,
    password_form: AccountPasswordForm | None = None,
) -> dict[str, object]:
    """Build the account page context.

    Args:
        request (HttpRequest): Incoming request.
        email_form (AccountEmailForm | None): Email update form instance.
        password_form (AccountPasswordForm | None): Password update form instance.

    Returns:
        dict[str, object]: Context values for the account template.

    """
    token_record = enrollment_tokens.get_or_create_enrollment_token(user=request.user)
    if email_form is None:
        email_form = AccountEmailForm(initial={"new_email": request.user.email or ""})
    if password_form is None:
        password_form = AccountPasswordForm(user=request.user)
    return {
        "token_prefix": getattr(token_record, "token_prefix", ""),
        "token_value": token_record.token_value,
        "email_form": email_form,
        "password_form": password_form,
        "success_message": _pop_success_message(request),
    }


@login_required
def account(request: HttpRequest) -> HttpResponse:
    """Render the account profile page.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Rendered account page.

    """
    context = _build_account_context(request)
    return render(request, "account.html", context)


@login_required
@require_POST
def rotate_enrollment_token(request: HttpRequest) -> HttpResponse:
    """Rotate the enrollment token for the current user.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Redirect response to the account page.

    """
    enrollment_tokens.create_enrollment_token(user=request.user)
    messages.success(request, "Enrollment token rotated.")
    return redirect("account")


@login_required
def update_email(request: HttpRequest) -> HttpResponse:
    """Update the account email address.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Redirect or render response for the account page.

    """
    if request.method != "POST":
        return redirect("account")
    form = AccountEmailForm(request.POST)
    if form.is_valid():
        request.user.email = form.cleaned_data["new_email"]
        request.user.save(update_fields=["email"])
        messages.success(request, "Email updated.")
        return redirect("account")
    context = _build_account_context(request, email_form=form)
    return render(request, "account.html", context)


@login_required
def update_password(request: HttpRequest) -> HttpResponse:
    """Update the account password.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Redirect or render response for the account page.

    """
    if request.method != "POST":
        return redirect("account")
    form = AccountPasswordForm(request.POST, user=request.user)
    if form.is_valid():
        new_password = form.cleaned_data["new_password2"]
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)
        messages.success(request, "Password updated.")
        return redirect("account")
    context = _build_account_context(request, password_form=form)
    return render(request, "account.html", context)


@login_required
def delete_account(request: HttpRequest) -> HttpResponse:
    """Delete the current account.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Redirect response after deleting the account.

    """
    if request.method != "POST":
        return redirect("account")
    user = request.user
    logout(request)
    user.delete()
    return redirect("landing")


def signup(request: HttpRequest) -> HttpResponse:
    """Create a new Simplectl account and sign the user in.

    Args:
        request (HttpRequest): Incoming request.

    Returns:
        HttpResponse: Redirect or render response for the signup flow.

    """
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            enrollment_tokens.create_enrollment_token(user=user)
            login(request, user)
            messages.success(request, "Account created.")
            return redirect("home")
    else:
        form = CustomUserCreationForm()
    return render(request, "signup.html", {"form": form})
