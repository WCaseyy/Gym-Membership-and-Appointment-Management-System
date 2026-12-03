from django.urls import path
from . import views

app_name = "reports"
urlpatterns = [
    path("sessions/", views.SessionReport.as_view(), name="session-report"),
    path("trainers/", views.TrainerReport.as_view(), name="trainer-workload-report"),
    path("attendance/", views.AttendanceReport.as_view(), name="attendance-report"),
    path("rooms/", views.RoomReport.as_view(), name="room-report"),
    path("options/", views.ReportOptions.as_view(), name="report-options"),
]
