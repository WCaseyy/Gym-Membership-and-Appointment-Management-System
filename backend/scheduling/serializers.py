from rest_framework import serializers
from .models import Service, Session


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ("id", "name", "kind", "description", "level")


class SessionSerializer(serializers.ModelSerializer):
    service = ServiceSerializer(read_only=True)
    trainer_name = serializers.CharField(source="trainer.__str__", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    confirmed_count = serializers.IntegerField(read_only=True)
    remaining = serializers.SerializerMethodField()
    my_booking_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Session
        fields = ("id", "service", "trainer_name", "room_name", "starts_at", "ends_at", "capacity", "confirmed_count", "remaining", "status", "my_booking_id")

    def get_remaining(self, obj):
        return max(0, obj.capacity - obj.confirmed_count)
