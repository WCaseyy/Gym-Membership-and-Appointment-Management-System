from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("sessions/", views.session_report, name="session-report"),
    path("trainers/", views.trainer_workload_report, name="trainer-workload-report"),
    path("attendance/", views.attendance_report, name="attendance-report"),
]