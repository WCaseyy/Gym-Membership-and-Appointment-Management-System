from django.urls import path
from .views import SessionCalendarView, ServiceListView, SessionListView

urlpatterns = [path("sessions/calendar/", SessionCalendarView.as_view()), path("sessions/", SessionListView.as_view()), path("services/", ServiceListView.as_view())]
