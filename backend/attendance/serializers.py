from rest_framework import serializers

from scheduling.models import Session

from .models import Attendance


class TrainerSessionSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    reserved_count = serializers.IntegerField(read_only=True)
    recorded_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Session
        fields = [
            "id", "service_name", "room_name", "starts_at", "ends_at",
            "status", "reserved_count", "recorded_count",
        ]
        read_only_fields = fields


class AttendanceSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source="booking.member.__str__", read_only=True)
    service_name = serializers.CharField(source="booking.session.service.name", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id", "booking", "status", "member_name", "service_name",
            "operator", "operated_at", "corrected_by", "corrected_at",
        ]
        read_only_fields = fields
