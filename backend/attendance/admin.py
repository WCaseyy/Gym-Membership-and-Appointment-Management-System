from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "status", "operator", "operated_at", "corrected_by")
    list_select_related = ("booking", "operator", "corrected_by")
    list_filter = ("status",)
    search_fields = ("booking__member__username", "booking__session__service__name")
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
