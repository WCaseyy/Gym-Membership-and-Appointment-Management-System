from django.db.models import Count, OuterRef, Q, Subquery
from bookings.models import Booking
from .models import Session


def session_catalog(user):
    mine = Booking.objects.filter(member=user, session_id=OuterRef("pk"), status="confirmed")
    return Session.objects.select_related("service", "trainer", "room").annotate(
        confirmed_count=Count("bookings", filter=Q(bookings__status="confirmed")),
        my_booking_id=Subquery(mine.values("id")[:1]),
    )
