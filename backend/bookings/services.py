from django.db import transaction
from django.utils import timezone
from accounts.models import User
from config.exceptions import BusinessError
from scheduling.models import Session
from .models import Booking


def _lock_member(member_id):
    member = User.objects.select_for_update().get(pk=member_id)
    if not member.is_active or member.role != User.Role.MEMBER:
        raise BusinessError("member_required", "仅有效的会员账户可以预约。", 403)
    return member


@transaction.atomic
def book_session(*, member_id, session_id):
    # Every write takes locks in this order: member -> session -> booking.
    # Member lock also serializes bookings of different sessions by one member.
    _lock_member(member_id)
    try:
        session = Session.objects.select_for_update().get(pk=session_id)
    except Session.DoesNotExist:
        raise BusinessError("session_not_found", "课程不存在。", 404)
    if session.status != Session.Status.PUBLISHED or session.starts_at <= timezone.now():
        raise BusinessError("session_unavailable", "该课程已开始或已取消，不能预约。")
    existing = Booking.objects.filter(member_id=member_id, session=session, status=Booking.Status.CONFIRMED).first()
    if existing:
        return existing, False
    if Booking.objects.filter(session=session, status=Booking.Status.CONFIRMED).count() >= session.capacity:
        raise BusinessError("session_full", "这节课已经满员，请选择其他场次。")
    if Booking.objects.filter(
        member_id=member_id, status=Booking.Status.CONFIRMED, session__status=Session.Status.PUBLISHED,
        session__starts_at__lt=session.ends_at, session__ends_at__gt=session.starts_at,
    ).exists():
        raise BusinessError("member_time_conflict", "你在这个时间段已有预约，请选择其他时间。")
    return Booking.objects.create(member_id=member_id, session=session), True


@transaction.atomic
def cancel_booking(*, member_id, booking_id):
    _lock_member(member_id)
    # Filter by owner before exposing existence; never accept member_id from the client.
    reference = Booking.objects.filter(pk=booking_id, member_id=member_id).values("session_id").first()
    if reference is None:
        raise BusinessError("booking_not_found", "预约不存在。", 404)
    session = Session.objects.select_for_update().get(pk=reference["session_id"])
    booking = Booking.objects.select_for_update().get(pk=booking_id, member_id=member_id)
    if booking.status == Booking.Status.CANCELLED:
        return booking
    if session.starts_at <= timezone.now():
        raise BusinessError("cancellation_closed", "课程已开始，不能取消预约。")
    booking.status = Booking.Status.CANCELLED
    booking.cancelled_at = timezone.now()
    booking.save(update_fields=["status", "cancelled_at"])
    return booking
