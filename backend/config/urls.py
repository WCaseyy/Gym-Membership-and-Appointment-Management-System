from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("scheduling.urls")),
    path("api/bookings/", include("bookings.urls")),
    path("api/attendance/", include("attendance.urls")),
    path("api/memberships/", include("memberships.urls")),
    path("api/reports/", include("reports.urls")),
]
admin.site.site_header = "原力健身 · 课程管理"
admin.site.index_title = "管理工作台"
admin.site.site_title = "原力健身管理后台"
