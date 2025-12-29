# Path: simplectl/simplectl_server/views/object_crud.py
# Description: Provide class-based CRUD views for Simplectl managed objects.
"""Expose Django generics that power Simplectl CRUD flows."""

from __future__ import annotations

import logging
from typing import ClassVar

from django import forms
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from simplectl_server.services import enrollment_tokens
from simplectl_server.utils import (
    get_model_form_config,
    get_object_pretty_name,
    get_object_table_config,
)

logger = logging.getLogger(__name__)

OBJECT_LIST_DESCRIPTIONS = {
    "Host": "Hosts are enrolled machines that report metrics and accept actions.",
    "Host Group": "Groups let you organize hosts for fast targeting.",
}


class ObjectViewMixin(LoginRequiredMixin):
    """Provide shared helpers for dynamic model configuration."""

    model_type_kwarg: ClassVar[str] = "model_type"
    model_type: str | None = None
    user_scoped_forms: ClassVar[set[str]] = {"host_group"}

    def get_model_type(self) -> str:
        """Return the model type parameter or raise a 404."""
        if not hasattr(self, "_model_type"):
            model_type = getattr(self, "model_type", None) or self.kwargs.get(
                self.model_type_kwarg,
            )
            if not model_type:
                raise Http404
            try:
                get_model_form_config(model_type)
            except KeyError as exc:
                raise Http404 from exc
            self._model_type = model_type
        return self._model_type

    def get_model_form_config(self) -> tuple[type, type]:
        """Return the model and form class mapped to the model type."""
        return get_model_form_config(self.get_model_type())

    def get_model(self) -> type:
        """Return the Django model associated with the current view."""
        model, _ = self.get_model_form_config()
        return model

    def get_form_class(self):
        """Return the Django form class associated with the current view."""
        _, form_class = self.get_model_form_config()
        return form_class

    def get_queryset(self):
        """Restrict queryset access to the authenticated user's objects."""
        model = self.get_model()
        if hasattr(model, "user"):
            return model.objects.filter(user=self.request.user)
        return model.objects.all()

    def get_success_url(self) -> str:
        """Redirect to the canonical list view for the model type."""
        return reverse(f"{self.get_model_type()}_list")


class ObjectFormMixin(ObjectViewMixin):
    """Extend CRUD form views with shared context and logging."""

    def get_context_data(self, **kwargs):
        """Include presentation metadata shared across CRUD forms."""
        context = super().get_context_data(**kwargs)
        model_type = self.get_model_type()
        instance = getattr(self, "object", None)
        context.setdefault("object_name_pretty", get_object_pretty_name(model_type))
        context.setdefault("object_name", model_type.replace("_", " ").title())
        context.setdefault("model_type", model_type)
        context.setdefault(
            "uuid",
            str(getattr(instance, "pk", "")) if getattr(instance, "pk", None) else None,
        )
        context.setdefault(
            "object_description",
            OBJECT_LIST_DESCRIPTIONS.get(context["object_name"], ""),
        )
        return context

    def get_form_kwargs(self):
        """Inject the current user into forms that need scoping."""
        kwargs = super().get_form_kwargs()
        if self.get_model_type() in self.user_scoped_forms:
            kwargs["user"] = self.request.user
        return kwargs

    def form_invalid(self, form):
        """Log invalid submissions for auditability."""
        logger.warning(
            "Invalid %s submission for user %s: %s",
            self.get_model_type(),
            getattr(self.request.user, "username", "anonymous"),
            form.errors.as_text(),
        )
        return super().form_invalid(form)


class ObjectCreateView(ObjectFormMixin, CreateView):
    """Create new Simplectl objects via a generic view."""

    template_name = "objects/add_object.html"

    def dispatch(self, request, *args, **kwargs):
        """Block manual host creation and unknown models."""
        if self.get_model_type() == "host":
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        """Handle custom token creation flows."""
        form.instance.user_id = self.request.user.id
        return super().form_valid(form)


class ObjectUpdateView(ObjectFormMixin, UpdateView):
    """Update existing Simplectl objects via a generic view."""

    template_name = "objects/edit_object.html"
    pk_url_kwarg = "uuid"


class ObjectDeleteView(ObjectFormMixin, DeleteView):
    """Delete Simplectl objects via a generic view."""

    template_name = "objects/delete_object.html"
    pk_url_kwarg = "uuid"

    def get_form_class(self):
        """Return an empty form for delete confirmations."""
        return forms.Form

    def get_form_kwargs(self):
        """Avoid injecting user context into the delete confirmation form."""
        kwargs = super().get_form_kwargs()
        kwargs.pop("user", None)
        return kwargs


class ObjectListView(ObjectViewMixin, ListView):
    """List Simplectl objects using a shared table view."""

    template_name = "objects/object_list.html"

    def get_context_data(self, **kwargs):
        """Include table configuration and descriptions."""
        context = super().get_context_data(**kwargs)
        model_type = self.get_model_type()
        table_config = get_object_table_config(model_type)
        context.update(
            {
                "object_name": table_config["object_name"],
                "object_description": OBJECT_LIST_DESCRIPTIONS.get(
                    table_config["object_name"],
                    "",
                ),
                "column_headers": table_config["column_headers"],
                "object_fields": table_config["object_fields"],
                "model_type": model_type,
                "detail_url_name": table_config.get("detail_url_name"),
            },
        )
        if model_type == "host":
            token_record = enrollment_tokens.get_or_create_enrollment_token(
                user=self.request.user
            )
            context["install_command"] = (
                f'curl https://simplectl.io/install.sh | bash "{token_record.token_value}"'
            )
        context.setdefault("output", context.get("object_list", []))
        return context

    def get_template_names(self):
        """Allow per-model template overrides."""
        model_type = self.get_model_type()
        config = get_object_table_config(model_type)
        template_override = config.get("template_name")
        return [template_override] if template_override else [self.template_name]
