from django.db import transaction
from django.utils import timezone
from accounts.models import User
from config.exceptions import BusinessError
from scheduling.models import Session
from memberships.services import require_eligible_membership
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
    require_eligible_membership(member_id=member_id, service_id=session.service_id,
                                starts_at=session.starts_at, ends_at=session.ends_at)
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
    booking.cancel_reason = "member"
    booking.save(update_fields=["status", "cancelled_at", "cancel_reason"])
    return booking


@transaction.atomic
def reschedule_booking(*, member_id, booking_id, session_id):
    _lock_member(member_id)
    original = Booking.objects.filter(pk=booking_id, member_id=member_id).first()
    if original is None:
        raise BusinessError("booking_not_found", "预约不存在。", 404)
    if original.session_id == session_id:
        raise BusinessError("same_session", "请选择其他场次。")
    sessions = {s.pk: s for s in Session.objects.select_for_update().filter(
        pk__in=[original.session_id, session_id]).order_by("pk")}
    original = Booking.objects.select_for_update().get(pk=booking_id)
    replacement = Booking.objects.filter(previous=original).first()
    if replacement and replacement.session_id == session_id:
        return replacement, False
    source = sessions[original.session_id]
    if (original.status != Booking.Status.CONFIRMED or source.status != Session.Status.PUBLISHED
            or source.starts_at <= timezone.now()):
        raise BusinessError("reschedule_closed", "原预约已取消或课程已开始。")
    # Release the old seat inside this transaction so overlapping alternatives work.
    original.status = Booking.Status.CANCELLED
    original.cancel_reason = "reschedule"
    original.cancelled_at = timezone.now()
    original.save(update_fields=["status", "cancel_reason", "cancelled_at"])
    replacement, created = book_session(member_id=member_id, session_id=session_id)
    if not created:
        raise BusinessError("already_booked", "你已预约目标场次。")
    replacement.previous = original
    replacement.save(update_fields=["previous"])
    return replacement, True
