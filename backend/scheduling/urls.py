from django.urls import path
from .views import ServiceListView, SessionListView

urlpatterns = [path("sessions/", SessionListView.as_view()), path("services/", ServiceListView.as_view())]
