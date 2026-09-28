from datetime import datetime, time, timedelta
from django.utils import timezone
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from .models import Service
from .selectors import session_catalog
from .serializers import ServiceSerializer, SessionSerializer


class SessionFilters(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Service.Kind.choices, required=False)
    date = serializers.DateField(required=False)


class SessionListView(ListAPIView):
    serializer_class = SessionSerializer

    def get_queryset(self):
        filters = SessionFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        qs = session_catalog(self.request.user).filter(status="published", starts_at__gt=timezone.now())
        if "kind" in values:
            qs = qs.filter(service__kind=values["kind"])
        if "date" in values:
            start = timezone.make_aware(datetime.combine(values["date"], time.min))
            qs = qs.filter(starts_at__gte=start, starts_at__lt=start + timedelta(days=1))
        return qs.order_by("starts_at", "id")


class ServiceListView(ListAPIView):
    serializer_class = ServiceSerializer
    queryset = Service.objects.order_by("id")
