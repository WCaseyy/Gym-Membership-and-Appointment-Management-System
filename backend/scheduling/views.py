from datetime import datetime, time, timedelta
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Service, Session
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

class CalendarFilters(serializers.Serializer):
    month = serializers.DateField()
    kind = serializers.ChoiceField(choices=Service.Kind.choices, required=False)


class SessionCalendarView(APIView):
    def get(self, request):
        filters = CalendarFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        start = timezone.make_aware(datetime.combine(values["month"].replace(day=1), time.min))
        end = (start + timedelta(days=32)).replace(day=1)
        sessions = Session.objects.filter(status=Session.Status.PUBLISHED, starts_at__gt=timezone.now(),
                                          starts_at__gte=start, starts_at__lt=end)
        if "kind" in values:
            sessions = sessions.filter(service__kind=values["kind"])
        days = sessions.annotate(day=TruncDate("starts_at")).values("day").annotate(total=Count("id"))
        return Response({day["day"].isoformat(): day["total"] for day in days.order_by("day")})
