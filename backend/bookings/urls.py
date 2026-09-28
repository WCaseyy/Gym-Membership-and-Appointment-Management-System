from django.urls import path
from .views import BookingCancelView, BookingListView

urlpatterns = [path("", BookingListView.as_view()), path("<int:pk>/cancel/", BookingCancelView.as_view())]
