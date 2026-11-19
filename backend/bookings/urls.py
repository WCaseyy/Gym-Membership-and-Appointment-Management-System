from django.urls import path
from .views import BookingCancelView, BookingListView, BookingRescheduleView

urlpatterns = [path("<int:pk>/reschedule/", BookingRescheduleView.as_view()), path("", BookingListView.as_view()), path("<int:pk>/cancel/", BookingCancelView.as_view())]
