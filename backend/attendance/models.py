from django.conf import settings
from django.db import models
from django.db.models import Q

from bookings.models import Booking


class Attendance(models.Model):
    """出勤记录：一条有效预约最多一条记录，未登记即无记录（不自动算缺席）。"""

    class Status(models.TextChoices):
        ATTENDED = "attended", "已出勤"
        ABSENT = "absent", "缺席"

    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name="attendance",
        verbose_name="预约",
        help_text="OneToOne 约束在数据库层防止重复登记。",
    )
    status = models.CharField("出勤状态", max_length=10, choices=Status.choices)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendances_recorded",
        verbose_name="登记人",
    )
    operated_at = models.DateTimeField("登记时间", auto_now_add=True)
    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendances_corrected",
        verbose_name="更正人",
    )
    corrected_at = models.DateTimeField("更正时间", null=True, blank=True)

    class Meta:
        verbose_name = "出勤记录"
        verbose_name_plural = "出勤记录"
        constraints = [
            models.CheckConstraint(condition=Q(status__in=["attended", "absent"]), name="attendance_status_valid"),
        ]

    def __str__(self):
        return f"{self.booking} => {self.get_status_display()}"
