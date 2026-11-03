from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "status", "operator", "operated_at", "corrected_by")
    list_filter = ("status",)
    search_fields = ("booking__member__username", "booking__session__service__name")
    readonly_fields = ("operated_at",)
