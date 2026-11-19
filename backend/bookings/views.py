from django.db.models import Prefetch
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from scheduling.selectors import session_catalog
from .models import Booking
from .serializers import BookingInputSerializer, BookingSerializer
from .services import book_session, cancel_booking, reschedule_booking


def booking_queryset(user):
    return Booking.objects.filter(member=user).prefetch_related(Prefetch("session", queryset=session_catalog(user)))


class BookingListView(ListAPIView):
    serializer_class = BookingSerializer

    def get_queryset(self):
        qs = booking_queryset(self.request.user)
        status = self.request.query_params.get("status")
        if status:
            if status not in Booking.Status.values:
                raise serializers.ValidationError({"status": "无效的预约状态。"})
            qs = qs.filter(status=status)
        return qs

    def post(self, request):
        serializer = BookingInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, created = book_session(member_id=request.user.pk, **serializer.validated_data)
        return Response(BookingSerializer(booking_queryset(request.user).get(pk=booking.pk)).data, status=201 if created else 200)


class BookingCancelView(APIView):
    def post(self, request, pk):
        booking = cancel_booking(member_id=request.user.pk, booking_id=pk)
        return Response(BookingSerializer(booking_queryset(request.user).get(pk=booking.pk)).data)


class BookingRescheduleView(APIView):
    def post(self, request, pk):
        serializer = BookingInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, created = reschedule_booking(member_id=request.user.pk, booking_id=pk, **serializer.validated_data)
        return Response(BookingSerializer(booking_queryset(request.user).get(pk=booking.pk)).data,
                        status=201 if created else 200)
