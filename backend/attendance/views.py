from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from config.exceptions import BusinessError
from scheduling.models import Session

from .selectors import session_roster, trainer_sessions
from .serializers import AttendanceSerializer, TrainerSessionSerializer
from .services import correct_attendance, record_attendance


def _validated_date(value):
    if value is None:
        return None
    try:
        serializers.DateField().to_internal_value(value)
    except serializers.ValidationError:
        raise serializers.ValidationError({"date": "日期格式必须为 YYYY-MM-DD。"})
    return value


class TrainerSessionListView(ListAPIView):
    """GET /api/attendance/?date=YYYY-MM-DD —— 教练本人（或管理员）按日期的课程日程。"""

    serializer_class = TrainerSessionSerializer

    def get_queryset(self):
        date_str = _validated_date(self.request.query_params.get("date"))
        return trainer_sessions(self.request.user, date_str)


class SessionRosterView(APIView):
    """GET /api/attendance/sessions/<pk>/roster/ —— 场次预约名单（含出勤状态）。"""

    def get(self, request, pk):
        try:
            session = Session.objects.get(pk=pk)
        except Session.DoesNotExist:
            raise BusinessError("session_not_found", "场次不存在。", 404)
        is_admin = request.user.role == User.Role.ADMIN or request.user.is_staff
        if session.trainer_id != request.user.pk and not is_admin:
            raise BusinessError("attendance_forbidden", "无权访问非本人课程。", 403)
        return Response(
            {
                "session_id": session.pk,
                "session_status": session.status,
                "starts_at": session.starts_at,
                "roster": session_roster(session),
            }
        )


class AttendanceRecordView(APIView):
    """POST /api/attendance/sessions/<pk>/attendance/ —— 登记出勤（重复提交幂等返回已有记录）。"""

    def post(self, request, pk):
        attendance, created = record_attendance(
            operator_id=request.user.pk,
            session_id=pk,
            booking_id=request.data.get("booking_id"),
            status=request.data.get("status"),
        )
        return Response(
            AttendanceSerializer(attendance).data, status=201 if created else 200
        )


class AttendanceCorrectView(APIView):
    """POST /api/attendance/sessions/<pk>/attendance/<booking_id>/correct/ —— 更正出勤记录。"""

    def post(self, request, pk, booking_id):
        attendance = correct_attendance(
            operator_id=request.user.pk,
            session_id=pk,
            booking_id=booking_id,
            status=request.data.get("status"),
        )
        return Response(AttendanceSerializer(attendance).data)
