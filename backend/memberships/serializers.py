from rest_framework import serializers
from scheduling.serializers import ServiceSerializer
from .models import Membership, MembershipPlan


class PlanSerializer(serializers.ModelSerializer):
    services = ServiceSerializer(many=True, read_only=True)

    class Meta:
        model = MembershipPlan
        fields = ("id", "name", "duration_days", "description", "services")


class MembershipSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    effective_status = serializers.SerializerMethodField()

    def get_effective_status(self, obj):
        now = self.context["as_of"]
        if obj.status == "revoked":
            return "revoked"
        if obj.starts_at > now:
            return "future"
        return "expired" if obj.ends_at <= now else "current"

    class Meta:
        model = Membership
        fields = ("id", "plan", "starts_at", "ends_at", "status", "effective_status",
                  "renewed_from", "created_at", "revoked_at", "revocation_reason")
