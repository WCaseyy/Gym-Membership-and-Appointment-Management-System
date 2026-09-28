from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q, Func, Value


class Service(models.Model):
    class Kind(models.TextChoices):
        GROUP = "group", "团体课程"
        PERSONAL = "personal", "私教训练"

    name = models.CharField("服务名称", max_length=80, unique=True)
    kind = models.CharField("类型", max_length=12, choices=Kind.choices)
    description = models.TextField("介绍", blank=True)
    level = models.CharField("强度", max_length=30, default="适合所有人")

    class Meta:
        verbose_name = "服务"
        verbose_name_plural = "服务"
        constraints = [models.CheckConstraint(condition=Q(kind__in=["group", "personal"]), name="valid_service_kind")]

    def __str__(self):
        return self.name


class Room(models.Model):
    name = models.CharField("场地名称", max_length=80, unique=True)
    capacity = models.PositiveIntegerField("场地容量")

    class Meta:
        verbose_name = "场地"
        verbose_name_plural = "场地"
        constraints = [models.CheckConstraint(condition=Q(capacity__gte=1), name="room_positive_capacity")]

    def __str__(self):
        return self.name


class Session(models.Model):
    class Status(models.TextChoices):
        PUBLISHED = "published", "已发布"
        CANCELLED = "cancelled", "已取消"

    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="sessions", verbose_name="服务")
    trainer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="teaching_sessions", limit_choices_to={"role": "trainer"}, verbose_name="教练")
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="sessions", verbose_name="场地")
    starts_at = models.DateTimeField("开始时间")
    ends_at = models.DateTimeField("结束时间")
    capacity = models.PositiveIntegerField("预约容量")
    status = models.CharField("状态", max_length=12, choices=Status.choices, default=Status.PUBLISHED)

    class Meta:
        ordering = ["starts_at", "id"]
        verbose_name = "课程场次"
        verbose_name_plural = "课程场次"
        indexes = [models.Index(fields=["status", "starts_at"], name="session_status_start_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="session_positive_duration"),
            models.CheckConstraint(condition=Q(capacity__gte=1), name="session_positive_capacity"),
            models.CheckConstraint(condition=Q(status__in=["published", "cancelled"]), name="valid_session_status"),
            ExclusionConstraint(
                name="no_trainer_overlap",
                expressions=[("trainer", RangeOperators.EQUAL), (Func("starts_at", "ends_at", Value("[)"), function="TSTZRANGE", output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)],
                condition=Q(status="published"),
            ),
            ExclusionConstraint(
                name="no_room_overlap",
                expressions=[("room", RangeOperators.EQUAL), (Func("starts_at", "ends_at", Value("[)"), function="TSTZRANGE", output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)],
                condition=Q(status="published"),
            ),
        ]

    def clean(self):
        errors = {}
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            errors["ends_at"] = "结束时间必须晚于开始时间。"
        if self.trainer_id and self.trainer.role != "trainer":
            errors["trainer"] = "请选择教练账户。"
        if self.room_id and self.capacity is not None and self.capacity > self.room.capacity:
            errors["capacity"] = "场次容量不能超过场地容量。"
        if self.service_id and self.service.kind == "personal" and self.capacity != 1:
            errors["capacity"] = "私教场次容量必须为 1。"
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        # Cross-table rules are model validation; SQL constraints protect overlaps.
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.service.name} · {self.starts_at:%Y-%m-%d %H:%M}"
