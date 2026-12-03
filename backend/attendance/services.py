from django.db import IntegrityError, transaction
from django.utils import timezone
from accounts.models import User
from bookings.models import Booking
from config.exceptions import BusinessError
from scheduling.models import Session

from .models import Attendance


def _manageable_session(session, operator):
    """登记权限：该场次的教练本人，或管理员。"""
    if operator.role == User.Role.TRAINER and session.trainer_id == operator.pk:
        return
    if operator.role == User.Role.ADMIN or operator.is_staff:
        return
    raise BusinessError("attendance_forbidden", "无权访问或操作非本人课程。", 403)


def _recordable_session(session):
    if session.status != Session.Status.PUBLISHED:
        raise BusinessError("session_cancelled", "该场次已取消，不能登记出勤。")
    if session.starts_at > timezone.now():
        raise BusinessError("session_not_started", "课程尚未开始，不能登记出勤。")


def _validated_status(status):
    if status not in Attendance.Status.values:
        raise BusinessError("invalid_status", "出勤状态必须为 attended 或 absent。")
    return status


@transaction.atomic
def record_attendance(*, operator_id, session_id, booking_id, status):
    """登记出勤。重复提交返回已有记录（幂等），数据库 UNIQUE 约束兜底并发。"""
    operator = User.objects.get(pk=operator_id)
    try:
        session = Session.objects.select_for_update().get(pk=session_id)
    except Session.DoesNotExist:
        raise BusinessError("session_not_found", "场次不存在。", 404)
    _manageable_session(session, operator)
    _recordable_session(session)
    _validated_status(status)
    try:
        booking = Booking.objects.select_for_update().get(pk=booking_id, session=session)
    except Booking.DoesNotExist:
        raise BusinessError("booking_not_found", "预约不存在或不属于该场次。", 404)
    if booking.status != Booking.Status.CONFIRMED:
        raise BusinessError("booking_cancelled", "已取消的预约不能登记出勤。")
    try:
        with transaction.atomic():
            attendance = Attendance.objects.create(
                booking=booking, status=status, operator_id=operator_id
            )
    except IntegrityError:
        # UNIQUE 冲突：并发重复提交，回退为读取已有记录（保存点已回滚，事务仍可用）
        existing = Attendance.objects.filter(booking=booking).first()
        if existing is None:
            raise
        return existing, False
    return attendance, True


@transaction.atomic
def correct_attendance(*, operator_id, session_id, booking_id, status):
    """更正已有出勤记录：同一权限规则，记录更正人与更正时间。"""
    operator = User.objects.get(pk=operator_id)
    try:
        session = Session.objects.select_for_update().get(pk=session_id)
    except Session.DoesNotExist:
        raise BusinessError("session_not_found", "场次不存在。", 404)
    _manageable_session(session, operator)
    _recordable_session(session)
    _validated_status(status)
    attendance = (
        Attendance.objects.select_for_update()
        .select_related("booking")
        .filter(booking__session_id=session.pk, booking_id=booking_id)
        .first()
    )
    if attendance is None:
        raise BusinessError("attendance_not_found", "该预约尚未登记出勤，无记录可更正。", 404)
    if attendance.booking.status != Booking.Status.CONFIRMED:
        raise BusinessError("booking_cancelled", "已取消的预约不能更正出勤。")
    if attendance.status == status:
        return attendance
    attendance.status = status
    attendance.corrected_by_id = operator_id
    attendance.corrected_at = timezone.now()
    attendance.save(update_fields=["status", "corrected_by", "corrected_at"])
    return attendance
