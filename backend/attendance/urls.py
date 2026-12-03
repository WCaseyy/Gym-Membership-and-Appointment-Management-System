from django.urls import path

from .views import AttendanceCorrectView, AttendanceRecordView, SessionRosterView, TrainerSessionListView

urlpatterns = [
    path("", TrainerSessionListView.as_view()),
    path("sessions/<int:pk>/roster/", SessionRosterView.as_view()),
    path("sessions/<int:pk>/attendance/", AttendanceRecordView.as_view()),
    path("sessions/<int:pk>/attendance/<int:booking_id>/correct/", AttendanceCorrectView.as_view()),
]
