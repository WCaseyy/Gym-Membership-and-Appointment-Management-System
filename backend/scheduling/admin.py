from django.contrib import admin
from .models import Room, Service, Session


class CreateAndViewAdmin(admin.ModelAdmin):
    """V1: adding is supported; existing schedules/resources are immutable in admin.

    This avoids changing capacity or time behind the reservation transaction.
    A future scheduling service will explicitly handle edits and cancellations.
    """

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Service)
class ServiceAdmin(CreateAndViewAdmin):
    list_display = ("name", "kind", "level")


@admin.register(Room)
class RoomAdmin(CreateAndViewAdmin):
    list_display = ("name", "capacity")


@admin.register(Session)
class SessionAdmin(CreateAndViewAdmin):
    list_display = ("service", "trainer", "room", "starts_at", "capacity", "status")
    list_filter = ("service__kind", "status")
    list_select_related = ("service", "trainer", "room")
