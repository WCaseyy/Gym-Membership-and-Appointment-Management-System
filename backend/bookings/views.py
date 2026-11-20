from django.db.models import Prefetch
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import User
from scheduling.selectors import session_catalog
from .models import Booking
from .serializers import BookingInputSerializer, BookingSerializer
from .services import book_session, cancel_booking


def booking_queryset(user):
    return Booking.objects.filter(member=user).prefetch_related(Prefetch("session", queryset=session_catalog(user)))


def coach_booking_queryset(user):
    return (
        Booking.objects.filter(session__trainer=user)
        .select_related("member")
        .prefetch_related(Prefetch("session", queryset=session_catalog(user)))
    )


def apply_status_filter(queryset, request):
    status = request.query_params.get("status")
    if status:
        if status not in Booking.Status.values:
            raise serializers.ValidationError({"status": "无效的预约状态。"})
        return queryset.filter(status=status)
    return queryset


class BookingListView(ListAPIView):
    serializer_class = BookingSerializer

    def get_queryset(self):
        return apply_status_filter(booking_queryset(self.request.user), self.request)

    def post(self, request):
        serializer = BookingInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, created = book_session(member_id=request.user.pk, **serializer.validated_data)
        return Response(BookingSerializer(booking_queryset(request.user).get(pk=booking.pk)).data, status=201 if created else 200)


class CoachBookingListView(ListAPIView):
    """教练视角：列出我的课程收到的学员预约。"""

    serializer_class = BookingSerializer

    def get_queryset(self):
        if self.request.user.role != User.Role.TRAINER:
            raise PermissionDenied("仅教练可查看课程预约。")
        return apply_status_filter(coach_booking_queryset(self.request.user), self.request)


class BookingCancelView(APIView):
    def post(self, request, pk):
        booking = cancel_booking(member_id=request.user.pk, booking_id=pk)
        return Response(BookingSerializer(booking_queryset(request.user).get(pk=booking.pk)).data)
