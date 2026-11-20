from django.urls import path
from .views import BookingCancelView, BookingListView, CoachBookingListView

urlpatterns = [path("", BookingListView.as_view()), path("coach/", CoachBookingListView.as_view()), path("<int:pk>/cancel/", BookingCancelView.as_view())]
