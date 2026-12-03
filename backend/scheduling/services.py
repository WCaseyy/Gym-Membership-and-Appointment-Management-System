from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from accounts.models import User
from bookings.models import Booking

from .models import Room, Session, TrainerAvailability, TrainerQualification


def _lock_trainer(trainer_id):
    trainer = User.objects.select_for_update(no_key=True).get(pk=trainer_id)
    if trainer.role != User.Role.TRAINER:
        raise ValidationError({"trainer": "请选择教练账户。"})


def _future_sessions(trainer_id):
    return Session.objects.filter(
        trainer_id=trainer_id, status=Session.Status.PUBLISHED, starts_at__gt=timezone.now(),
    )


def validate_qualification(qualification):
    """Validate under the trainer lock held by the admin's write transaction."""
    _lock_trainer(qualification.trainer_id)
    if not qualification.is_active and _future_sessions(qualification.trainer_id).filter(
        service_id=qualification.service_id,
    ).exists():
        raise ValidationError({"is_active": "该资格还有已发布的未来场次，请先调整或取消场次。"})


def validate_availability(window):
    _lock_trainer(window.trainer_id)
    if window._state.adding:
        return
    other_windows = TrainerAvailability.objects.filter(
        trainer_id=window.trainer_id, is_active=True,
        starts_at__lte=OuterRef("starts_at"), ends_at__gte=OuterRef("ends_at"),
    ).exclude(pk=window.pk)
    # Inspect only sessions covered by the interval before this edit.
    original = TrainerAvailability.objects.get(pk=window.pk)
    if not original.is_active:
        return
    affected = _future_sessions(window.trainer_id).filter(
        starts_at__gte=original.starts_at, ends_at__lte=original.ends_at,
    ).filter(~Exists(other_windows))
    if window.is_active:
        affected = affected.exclude(starts_at__gte=window.starts_at, ends_at__lte=window.ends_at)
    if affected.exists():
        raise ValidationError("此修改会使未来场次失去有效的教练可用时间，请先调整或取消场次。")


def validate_session(session):
    """Validate an admin form while holding locks through the subsequent save."""
    # Take resource locks before the session lock. NO KEY UPDATE permits normal FK checks.
    _lock_trainer(session.trainer_id)
    room = Room.objects.select_for_update(no_key=True).get(pk=session.room_id)
    session.room = room
    session.clean()
    now = timezone.now()
    if not session._state.adding:
        current = Session.objects.select_for_update().get(pk=session.pk)
        if current.status != Session.Status.PUBLISHED or current.starts_at <= now:
            raise ValidationError("只有尚未开始且已发布的场次可以编辑。")
        occupied = current.bookings.filter(status=Booking.Status.CONFIRMED).count()
        protected_fields = ("starts_at", "ends_at", "trainer_id", "service_id")
        if occupied and any(getattr(current, field) != getattr(session, field) for field in protected_fields):
            raise ValidationError("已有有效预约，不能修改时间、教练或服务。请取消场次后重新排课。")
        if session.capacity < occupied:
            raise ValidationError({"capacity": f"容量不能低于当前有效预约人数（{occupied} 人）。"})
    if session.starts_at <= now:
        raise ValidationError({"starts_at": "请安排尚未开始的场次。"})
    if not TrainerQualification.objects.filter(
        trainer_id=session.trainer_id, service_id=session.service_id, is_active=True,
    ).exists():
        raise ValidationError({"trainer": "该教练没有这项服务的有效授课资格。"})
    if not TrainerAvailability.objects.filter(
        trainer_id=session.trainer_id, is_active=True,
        starts_at__lte=session.starts_at, ends_at__gte=session.ends_at,
    ).exists():
        raise ValidationError({"trainer": "整节课必须落在教练的一条有效可用时间内。"})
    overlapping = Session.objects.filter(
        status=Session.Status.PUBLISHED, starts_at__lt=session.ends_at, ends_at__gt=session.starts_at,
    ).exclude(pk=session.pk)
    if overlapping.filter(trainer_id=session.trainer_id).exists():
        raise ValidationError({"trainer": "教练在该时段已有场次。"})
    if overlapping.filter(room_id=session.room_id).exists():
        raise ValidationError({"room": "场地在该时段已有场次。"})


@transaction.atomic
def cancel_session(*, session_id, reason):
    reason = reason.strip()
    if not reason or len(reason) > 240:
        raise ValidationError("请输入 1 至 240 个字符的取消原因。")
    session = Session.objects.select_for_update().get(pk=session_id)
    if session.status == Session.Status.CANCELLED:
        return session, 0
    cancelled_at = timezone.now()
    if session.starts_at <= cancelled_at:
        raise ValidationError("已开始的场次不能取消。")
    session.status = Session.Status.CANCELLED
    session.cancel_reason = reason
    session.cancelled_at = cancelled_at
    session.save(update_fields=["status", "cancel_reason", "cancelled_at"])
    affected = session.bookings.filter(status=Booking.Status.CONFIRMED).update(
        status=Booking.Status.CANCELLED, cancelled_at=cancelled_at, cancel_reason="session",
    )
    return session, affected
