from rest_framework import serializers
from scheduling.serializers import SessionSerializer
from .models import Booking


class BookingInputSerializer(serializers.Serializer):
    session_id = serializers.IntegerField(min_value=1)


class BookingSerializer(serializers.ModelSerializer):
    session = SessionSerializer(read_only=True)
    member_name = serializers.CharField(source="member.__str__", read_only=True)

    class Meta:
        model = Booking
        fields = ("id", "status", "created_at", "cancelled_at", "cancel_reason", "previous", "member_name", "session")
