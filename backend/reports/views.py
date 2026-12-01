from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.models import User
from scheduling.models import Session

try:
    from attendance.models import Attendance
    HAS_ATTENDANCE = True
except ModuleNotFoundError:
    HAS_ATTENDANCE = False

    class Attendance:
        class Status:
            ATTENDED = "attended"
            ABSENT = "absent"


@require_GET
def session_report(request):
    """课程统计报表：保留无人预约场次，区分有效预约与取消预约，防除零。"""
    sessions = (
        Session.objects.select_related("service", "trainer", "room")
        .annotate(
            expected_count=Count(
                "bookings",
                filter=~Q(status="cancelled") & Q(bookings__status="confirmed"),
                distinct=True,
            ),
            cancelled_count=Count(
                "bookings",
                filter=Q(bookings__status="cancelled"),
                distinct=True,
            ),
        )
        .order_by("starts_at", "id")
    )

    items = []
    for s in sessions:
        expected = s.expected_count
        cancelled = s.cancelled_count
        capacity = s.capacity or 0
        total_requests = expected + cancelled

        fill_rate = (
            None
            if s.status == "cancelled" or capacity == 0
            else round(expected / capacity, 4)
        )
        cancel_rate = (
            None
            if total_requests == 0
            else round(cancelled / total_requests, 4)
        )

        items.append(
            {
                "session_id": s.id,
                "starts_at": s.starts_at.isoformat() if s.starts_at else None,
                "service_name": getattr(s.service, "name", None),
                "trainer_name": getattr(s.trainer, "display_name", None)
                or getattr(s.trainer, "username", None),
                "room_name": getattr(s.room, "name", None),
                "capacity": capacity,
                "expected_count": expected,
                "cancelled_count": cancelled,
                "fill_rate": fill_rate,
                "cancel_rate": cancel_rate,
                "status": s.status,
            }
        )

    return JsonResponse({"results": items})


@require_GET
def trainer_workload_report(request):
    """教练工作量统计：按场次聚合，避免团课人数倍增时长。"""
    trainers = (
        User.objects.filter(role="trainer")
        .prefetch_related("teaching_sessions")
        .order_by("id")
    )

    items = []
    for trainer in trainers:
        all_sessions = list(trainer.teaching_sessions.all())
        active_sessions = [
            sess for sess in all_sessions if getattr(sess, "status", None) != "cancelled"
        ]
        planned_hours = 0.0
        for sess in active_sessions:
            if sess.starts_at and sess.ends_at:
                delta_hours = (sess.ends_at - sess.starts_at).total_seconds() / 3600.0
                if delta_hours > 0:
                    planned_hours += delta_hours

        items.append(
            {
                "trainer_id": trainer.id,
                "trainer_name": trainer.display_name or trainer.username,
                "session_count": len(all_sessions),
                "planned_hours": round(planned_hours, 2),
            }
        )

    items.sort(key=lambda x: (-x["planned_hours"], x["trainer_id"]))
    return JsonResponse({"results": items})


@require_GET
def attendance_report(request):
    """出勤统计报表：基于已登记的 Attendance 记录，未登记不自动算缺勤。"""
    queryset = Session.objects.select_related("service").prefetch_related(
        "bookings__attendance" if HAS_ATTENDANCE else "bookings"
    )
    sessions = queryset.order_by("starts_at", "id")

    items = []
    for s in sessions:
        attended_count = 0
        absent_count = 0
        if HAS_ATTENDANCE:
            for booking in s.bookings.all():
                att = getattr(booking, "attendance", None)
                if att is not None:
                    if att.status == Attendance.Status.ATTENDED:
                        attended_count += 1
                    elif att.status == Attendance.Status.ABSENT:
                        absent_count += 1

        recorded_count = attended_count + absent_count
        attendance_rate = (
            None if recorded_count == 0 else round(attended_count / recorded_count, 4)
        )

        items.append(
            {
                "session_id": s.id,
                "starts_at": s.starts_at.isoformat() if s.starts_at else None,
                "service_name": getattr(s.service, "name", None),
                "attended_count": attended_count,
                "absent_count": absent_count,
                "recorded_count": recorded_count,
                "attendance_rate": attendance_rate,
            }
        )

    return JsonResponse({"results": items})