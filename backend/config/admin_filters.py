"""Worklists shared by the admin dashboard and its filtered lists."""
from datetime import datetime, time, timedelta

from django.contrib import admin
from django.utils import timezone


def today_window():
    today = timezone.localdate()
    return (timezone.make_aware(datetime.combine(today, time.min)),
            timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min)))


class WorklistFilter(admin.SimpleListFilter):
    parameter_name = "worklist"
    title = "快捷筛选"

    def lookups(self, request, model_admin):
        return [(self.key, self.label)]

    def queryset(self, request, queryset):
        return self.match(queryset) if self.value() == self.key else queryset


class TodaySessions(WorklistFilter):
    key = "today"
    label = "今日已发布场次"

    @staticmethod
    def match(queryset):
        start, end = today_window()
        return queryset.filter(status="published", starts_at__gte=start, starts_at__lt=end)


class TodayBookings(WorklistFilter):
    key = "today"
    label = "今日课程有效预约"

    @staticmethod
    def match(queryset):
        start, end = today_window()
        return queryset.filter(status="confirmed", session__status="published",
                               session__starts_at__gte=start, session__starts_at__lt=end)


class ExpiringMemberships(WorklistFilter):
    key = "expiring"
    label = "7 天内到期资格"

    @staticmethod
    def match(queryset):
        now = timezone.now()
        return queryset.filter(status="active", starts_at__lte=now, ends_at__gt=now,
                               ends_at__lte=now + timedelta(days=7))
