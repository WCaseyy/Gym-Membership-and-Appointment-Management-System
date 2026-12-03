from collections import defaultdict
from datetime import date, datetime, time, timedelta

from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from bookings.models import Booking
from scheduling.models import Room, Service, Session


class ReportPermission(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == User.Role.ADMIN


class Filters(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    service_id = serializers.IntegerField(min_value=1, required=False)
    trainer_id = serializers.IntegerField(min_value=1, required=False)

    def validate(self, data):
        start, end = data.get("date_from"), data.get("date_to")
        if end == date.max or (start and end and start > end):
            raise serializers.ValidationError("请选择有效的起止日期。")
        return data


def midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))


class Report(APIView):
    permission_classes = [ReportPermission]

    filter_class = Filters

    def get(self, request):
        filters = self.filter_class(data=request.query_params)
        filters.is_valid(raise_exception=True)
        params = filters.validated_data
        sessions = Session.objects.filter(**{
            key: params[key] for key in ("service_id", "trainer_id") if key in params
        })
        return Response(self.payload(sessions, params))

    def payload(self, sessions, params):
        return {"results": self.rows(sessions, params)}

    def by_start(self, sessions, params):
        if "date_from" in params:
            sessions = sessions.filter(starts_at__gte=midnight(params["date_from"]))
        if "date_to" in params:
            sessions = sessions.filter(starts_at__lt=midnight(params["date_to"] + timedelta(days=1)))
        return sessions


class DetailFilters(Filters):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)


class DetailReport(Report):
    filter_class = DetailFilters

    def totals(self, sessions):
        return {"count": sessions.count()}

    def payload(self, sessions, params):
        sessions = self.by_start(sessions, params)
        result = self.totals(sessions)
        size = params["page_size"]
        pages = max(1, (result["count"] + size - 1) // size)
        page = min(params["page"], pages)
        offset = (page - 1) * size
        # Select the page before joining bookings and attendance for its details.
        ids = list(sessions.order_by("starts_at", "id").values_list("id", flat=True)[offset:offset + size])
        details = sessions.filter(pk__in=ids).order_by("starts_at", "id")
        result.update(page=page, pages=pages, page_size=size, results=self.rows(details, params))
        return result


class SessionReport(DetailReport):
    def totals(self, sessions):
        published = Q(status="published")
        totals = sessions.aggregate(
            count=Count("id"), published_count=Count("id", filter=published),
            capacity=Sum("capacity", filter=published, default=0),
        )
        # Sum capacity at session granularity so multiple bookings cannot multiply it.
        confirmed = Booking.objects.filter(session__in=sessions.filter(published), status="confirmed").count()
        return {"count": totals["count"], "summary": {
            "published_count": totals["published_count"], "confirmed_count": confirmed,
            "capacity": totals["capacity"],
        }}

    def rows(self, sessions, params):
        rows = sessions.select_related("trainer", "service", "room").annotate(
            expected=Count("bookings", filter=Q(bookings__status="confirmed")),
            cancelled=Count("bookings", filter=Q(bookings__status="cancelled")),
        )
        results = []
        for s in rows:
            total = s.expected + s.cancelled
            results.append({
                "session_id": s.id, "starts_at": s.starts_at, "service_name": s.service.name,
                "trainer_name": s.trainer.display_name or s.trainer.username, "room_name": s.room.name,
                "status": s.status, "capacity": s.capacity, "expected_count": s.expected,
                "cancelled_count": s.cancelled,
                "fill_rate": round(s.expected / s.capacity, 4) if s.status == "published" and s.capacity else None,
                "cancel_rate": round(s.cancelled / total, 4) if total else None,
            })
        return results


class TrainerReport(Report):
    def rows(self, sessions, params):
        totals = self.by_start(sessions, params).filter(status="published").order_by().values("trainer_id").annotate(
            count=Count("pk"), duration=Sum(F("ends_at") - F("starts_at")),
        )
        by_trainer = {row["trainer_id"]: row for row in totals}
        coaches = User.objects.filter(role=User.Role.TRAINER)
        if "trainer_id" in params:
            coaches = coaches.filter(pk=params["trainer_id"])
        results = []
        for coach in coaches:
            row = by_trainer.get(coach.pk)
            results.append({
                "trainer_id": coach.pk, "trainer_name": coach.display_name or coach.username,
                "session_count": row["count"] if row else 0,
                "planned_hours": round(row["duration"].total_seconds() / 3600, 2) if row else 0,
            })
        return sorted(results, key=lambda row: (-row["planned_hours"], row["trainer_id"]))


class AttendanceReport(DetailReport):
    def rows(self, sessions, params):
        valid = Q(bookings__status="confirmed")
        rows = sessions.select_related("service", "room").annotate(
            expected=Count("bookings", filter=valid),
            attended=Count("bookings", filter=valid & Q(bookings__attendance__status="attended")),
            absent=Count("bookings", filter=valid & Q(bookings__attendance__status="absent")),
        )
        results = []
        for s in rows:
            recorded = s.attended + s.absent
            results.append({
                "session_id": s.id, "starts_at": s.starts_at, "service_name": s.service.name,
                "room_name": s.room.name, "attended_count": s.attended, "absent_count": s.absent, "recorded_count": recorded,
                "unrecorded_count": s.expected - recorded,
                "attendance_rate": round(s.attended / recorded, 4) if recorded else None,
            })
        return results


def open_seconds_before(moment, hours, first_day):
    # Shanghai business days use a fixed UTC offset. Count full days plus today's open interval.
    local = timezone.localtime(moment).replace(tzinfo=None)
    opens = datetime.combine(local.date(), hours.opens_at)
    closes = datetime.combine(local.date(), hours.closes_at)
    daily = (closes - opens).total_seconds()
    elapsed = max(0, (min(local, closes) - opens).total_seconds())
    return (local.date() - first_day).days * daily + elapsed


class RoomReport(Report):
    def rows(self, sessions, params):
        start_day = params.get("date_from")
        end_day = params.get("date_to")
        if not start_day or not end_day:
            raise serializers.ValidationError("场地使用率需要起止日期。")
        start, end = midnight(start_day), midnight(end_day + timedelta(days=1))
        rooms = list(Room.objects.select_related("opening_hours").order_by("name"))
        schedules = {r.pk: getattr(r, "opening_hours", None) for r in rooms}
        used, within = defaultdict(float), defaultdict(float)
        slots = sessions.filter(status="published", starts_at__lt=end, ends_at__gt=start)
        for room_id, begins, finishes in slots.order_by().values_list("room_id", "starts_at", "ends_at").iterator():
            begins, finishes = max(begins, start), min(finishes, end)
            used[room_id] += (finishes - begins).total_seconds()
            hours = schedules[room_id]
            if hours:
                within[room_id] += open_seconds_before(finishes, hours, start_day) - open_seconds_before(begins, hours, start_day)
        results = []
        for room in rooms:
            hours = schedules[room.pk]
            available = open_seconds_before(end, hours, start_day) if hours else None
            results.append({
                "room_id": room.pk, "room_name": room.name, "scheduled_hours": round(used[room.pk] / 3600, 2),
                "available_hours": round(available / 3600, 2) if available else None,
                "utilization": round(within[room.pk] / available, 4) if available else None,
            })
        return results


class ReportOptions(APIView):
    permission_classes = [ReportPermission]

    def get(self, request):
        return Response({
            "services": Service.objects.order_by("name").values("id", "name"),
            "trainers": [{"id": u.pk, "name": u.display_name or u.username}
                         for u in User.objects.filter(role=User.Role.TRAINER).order_by("username")],
        })
