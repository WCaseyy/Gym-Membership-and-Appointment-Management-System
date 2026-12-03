from django.contrib import admin
from config.admin_filters import TodayBookings
from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "member", "session", "status", "created_at")
    search_fields = ("member__username", "member__display_name", "session__service__name")
    search_help_text = "按会员账号、姓名或课程搜索"
    date_hierarchy = "created_at"
    list_filter = (TodayBookings, "status")
    list_select_related = ("member", "session__service")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
