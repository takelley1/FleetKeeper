# Path: simplectl/simplectl_server/forms.py
# Description: Provide Django forms and validation logic for Simplectl entities.
"""All Django forms for the Simplectl server application."""

from __future__ import annotations

import json
from typing import Any, ClassVar

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.forms import ModelForm

from simplectl_server.models import Host, HostGroup

INPUT_BASE_CLASS = (
    "text-gray-100 bg-gray-900/60 p-2 border border-white/10 rounded-md "
    "focus:border-emerald-400 focus:outline-none focus:ring-2 "
    "focus:ring-emerald-400/40"
)
HALF_WIDTH_INPUT_CLASS = f"{INPUT_BASE_CLASS} w-1/2"
FULL_WIDTH_INPUT_CLASS = f"{INPUT_BASE_CLASS} w-full"


class PasswordMismatchError(ValidationError):
    """Raised when password confirmation does not match."""

    def __init__(self) -> None:
        """Initialize the exception with a default mismatch message."""
        super().__init__("The two password fields didn't match.")


class PasswordTooLongError(ValidationError):
    """Raised when a password exceeds the allowed length."""

    def __init__(self) -> None:
        """Initialize the exception with the password length message."""
        super().__init__("Password cannot be longer than 256 characters.")


class CurrentPasswordIncorrectError(ValidationError):
    """Raised when the current password is incorrect."""

    def __init__(self) -> None:
        """Initialize the exception with the current password message."""
        super().__init__("Current password is incorrect.")


class PrettyJSONTextarea(forms.Textarea):
    """Render JSON values with indentation while preserving invalid user input."""

    def format_value(self, value: Any) -> str:
        """Pretty-print JSON strings or mappings."""
        if value in (None, ""):
            return ""
        if isinstance(value, str):
            try:
                parsed_value = json.loads(value)
            except json.JSONDecodeError:
                return value
            return json.dumps(parsed_value, indent=2)
        try:
            return json.dumps(value, indent=2)
        except TypeError:
            return super().format_value(value)


class CustomUserCreationForm(UserCreationForm):
    """Present a customized user creation form with max length enforcement."""

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": HALF_WIDTH_INPUT_CLASS},
        ),
    )
    password2 = forms.CharField(
        label="Password confirmation",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": HALF_WIDTH_INPUT_CLASS},
        ),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"class": HALF_WIDTH_INPUT_CLASS},
        ),
    )

    class Meta:
        """Define model and fields for the signup form."""

        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        """Apply consistent styling to the username field."""
        super().__init__(*args, **kwargs)
        username_widget = self.fields["username"].widget
        existing_classes = username_widget.attrs.get("class", "")
        username_widget.attrs["class"] = (
            f"{HALF_WIDTH_INPUT_CLASS} {existing_classes}".strip()
        )

    def clean_password2(self) -> str:
        """Validate matching passwords and enforce max length.

        Returns:
            str: The cleaned password2 value.

        Raises:
            ValidationError: If passwords don't match, exceed allowed length, or fail
                validators.

        """
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise PasswordMismatchError
        if password1 and len(password1) > 256:
            raise PasswordTooLongError
        if password2:
            try:
                password_validation.validate_password(password2, self.instance)
            except ValidationError as exc:
                raise ValidationError(exc.messages) from exc
        return password2


class AccountEmailForm(forms.Form):
    """Collect updated email addresses for account settings."""

    new_email = forms.EmailField(
        label="New email",
        widget=forms.EmailInput(
            attrs={"class": FULL_WIDTH_INPUT_CLASS},
        ),
    )


class AccountPasswordForm(forms.Form):
    """Collect password updates for account settings."""

    current_password = forms.CharField(
        label="Current password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": FULL_WIDTH_INPUT_CLASS},
        ),
    )
    new_password1 = forms.CharField(
        label="New password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": FULL_WIDTH_INPUT_CLASS},
        ),
    )
    new_password2 = forms.CharField(
        label="Confirm new password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": FULL_WIDTH_INPUT_CLASS},
        ),
    )

    def __init__(self, *args, user: User | None = None, **kwargs) -> None:
        """Initialize the form with the requesting user.

        Args:
            *args: Positional arguments for the base form.
            user (User | None): User owning the account being updated.
            **kwargs: Keyword arguments for the base form.

        """
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_current_password(self) -> str:
        """Validate that the current password matches the user record.

        Returns:
            str: The current password.

        Raises:
            ValidationError: If the current password does not match.

        """
        current_password = self.cleaned_data.get("current_password")
        if not self.user or not self.user.check_password(current_password):
            raise CurrentPasswordIncorrectError
        return current_password

    def clean_new_password2(self) -> str:
        """Validate the new password confirmation and strength.

        Returns:
            str: The confirmed new password.

        Raises:
            ValidationError: If the new passwords do not match or fail validation.

        """
        new_password1 = self.cleaned_data.get("new_password1")
        new_password2 = self.cleaned_data.get("new_password2")
        if new_password1 and new_password2 and new_password1 != new_password2:
            raise PasswordMismatchError
        if new_password1 and len(new_password1) > 256:
            raise PasswordTooLongError
        if new_password2:
            try:
                password_validation.validate_password(new_password2, self.user)
            except ValidationError as exc:
                raise ValidationError(exc.messages) from exc
        return new_password2


class HostForm(ModelForm):
    """Collect host metadata for host inventory."""

    class Meta:
        """Define model and fields for the host form."""

        model = Host
        fields = (
            "environment",
            "tags",
            "status",
        )
        widgets: ClassVar[dict[str, forms.Widget]] = {
            "tags": PrettyJSONTextarea(
                attrs={
                    "class": (
                        "text-gray-100 bg-gray-900/60 p-2 "
                        "border border-white/10 focus:border-emerald-400 "
                        "focus:outline-none focus:ring-2 focus:ring-emerald-400/40"
                    )
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        """Apply consistent styling to form fields."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            classes = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = (
                "text-gray-100 bg-gray-900/60 p-2 border border-white/10 "
                "rounded-md focus:border-emerald-400 focus:outline-none "
                f"focus:ring-2 focus:ring-emerald-400/40 {classes}".strip()
            )


class HostGroupForm(ModelForm):
    """Configure host groups for host targeting."""

    hosts = forms.ModelMultipleChoiceField(
        queryset=Host.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )

    class Meta:
        """Define model and fields for host group forms."""

        model = HostGroup
        fields = ("name", "description", "hosts")

    def __init__(self, *args, **kwargs):
        """Scope host selection to the current user."""
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["hosts"].queryset = Host.objects.filter(user=user)
        for name, field in self.fields.items():
            if name != "hosts":
                classes = field.widget.attrs.get("class", "")
                field.widget.attrs["class"] = (
                    "text-gray-200 bg-gray-900/70 p-2 border border-white/10 "
                    f"rounded {classes}".strip()
                )


class HostCommandForm(forms.Form):
    """Collect a shell command for a host action."""

    command = forms.CharField(
        max_length=512,
        widget=forms.TextInput(
            attrs={
                "class": (
                    "text-gray-200 bg-gray-900/70 p-2 border border-white/10 "
                    "rounded w-full"
                ),
                "placeholder": "uname -a",
            }
        ),
    )
