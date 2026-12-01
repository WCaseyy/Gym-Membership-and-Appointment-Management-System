from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from .forms import AvailabilityForm, CancelSessionForm, QualificationForm, SessionForm
from .models import Room, Service, Session, TrainerAvailability, TrainerQualification
from .services import cancel_session


class NoDeletionAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False


class CreateAndViewAdmin(NoDeletionAdmin):
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Service)
class ServiceAdmin(CreateAndViewAdmin):
    list_display = ("name", "kind", "level")


@admin.register(Room)
class RoomAdmin(CreateAndViewAdmin):
    list_display = ("name", "capacity")


@admin.register(TrainerQualification)
class QualificationAdmin(NoDeletionAdmin):
    form = QualificationForm
    list_display = ("trainer", "service", "is_active")
    list_filter = ("trainer", "service", "is_active")
    list_select_related = ("trainer", "service")

    def get_readonly_fields(self, request, obj=None):
        return ("trainer", "service") if obj else ()


@admin.register(TrainerAvailability)
class AvailabilityAdmin(NoDeletionAdmin):
    form = AvailabilityForm
    list_display = ("trainer", "starts_at", "ends_at", "is_active")
    list_filter = ("trainer", "is_active")
    list_select_related = ("trainer",)

    def get_readonly_fields(self, request, obj=None):
        return ("trainer",) if obj else ()


@admin.register(Session)
class SessionAdmin(NoDeletionAdmin):
    form = SessionForm
    list_display = ("service", "trainer", "room", "starts_at", "capacity", "status")
    list_filter = ("trainer", "service__kind", "status")
    list_select_related = ("service", "trainer", "room")
    readonly_fields = ("status", "cancel_reason", "cancelled_at", "cancel_link")
    fields = (*SessionForm.Meta.fields, *readonly_fields)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (
            obj is None or (obj.status == Session.Status.PUBLISHED and obj.starts_at > timezone.now())
        )

    @admin.display(description="取消操作")
    def cancel_link(self, obj):
        if obj and obj.pk and obj.status == Session.Status.PUBLISHED and obj.starts_at > timezone.now():
            return format_html('<a href="{}">取消此场次</a>', reverse("admin:scheduling_session_cancel", args=[obj.pk]))
        return "—"

    def get_urls(self):
        return [
            path("<int:object_id>/cancel/", self.admin_site.admin_view(self.cancel_view),
                 name="scheduling_session_cancel"),
        ] + super().get_urls()

    def cancel_view(self, request, object_id):
        obj = self.get_object(request, str(object_id))
        if obj is None:
            return self._get_obj_does_not_exist_redirect(request, self.opts, object_id)
        # Permit an authorized repeat submission after the first cancellation.
        if not super().has_change_permission(request, obj):
            raise PermissionDenied
        form = CancelSessionForm(request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            try:
                obj, count = cancel_session(session_id=obj.pk, reason=form.cleaned_data["reason"])
            except ValidationError as error:
                form.add_error(None, error)
            else:
                self.message_user(request, f"场次已取消，本次同步取消 {count} 条有效预约。", messages.SUCCESS)
                return HttpResponseRedirect(reverse("admin:scheduling_session_change", args=[obj.pk]))
        return TemplateResponse(request, "admin/scheduling/session/cancel.html", {
            **self.admin_site.each_context(request), "opts": self.opts, "original": obj,
            "title": "取消课程场次", "form": form,
            "can_cancel": obj.status == Session.Status.PUBLISHED and obj.starts_at > timezone.now(),
        })
