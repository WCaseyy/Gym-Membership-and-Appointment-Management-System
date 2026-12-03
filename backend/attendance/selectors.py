"""出勤模块查询：教练日程与场次名单。"""
from django.db.models import Count, Q

from accounts.models import User
from bookings.models import Booking
from scheduling.models import Session


def trainer_sessions(user, date_str=None):
    """教练本人的课程日程；管理员可看全部场次。"""
    qs = Session.objects.select_related("service", "room")
    if user.role != User.Role.ADMIN and not user.is_staff:
        qs = qs.filter(trainer=user)
    if date_str:
        qs = qs.filter(starts_at__date=date_str)
    return qs.annotate(
        reserved_count=Count(
            "bookings", filter=Q(bookings__status=Booking.Status.CONFIRMED), distinct=True
        ),
        recorded_count=Count("bookings__attendance", distinct=True),
    ).order_by("starts_at", "id")


def session_roster(session):
    """场次名单：每条预约一项，未登记的 attendance_status 为 unrecorded（不自动算缺席）。"""
    items = []
    bookings = session.bookings.select_related("member", "attendance").order_by("pk")
    for booking in bookings:
        attendance = getattr(booking, "attendance", None)
        items.append(
            {
                "booking_id": booking.pk,
                "member_id": booking.member_id,
                "member_name": str(booking.member),
                "is_valid": booking.status == Booking.Status.CONFIRMED,
                "attendance_status": attendance.status if attendance else "unrecorded",
            }
        )
    return items
