from django.conf import settings
from django.db import models
from django.db.models import Q


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "已预约"
        CANCELLED = "cancelled", "已取消"

    previous = models.OneToOneField("self", null=True, blank=True, related_name="replacement", on_delete=models.PROTECT)
    cancel_reason = models.CharField(max_length=12, blank=True, choices=[("member", "会员取消"), ("session", "场次取消"), ("reschedule", "改期")])
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings", verbose_name="会员")
    session = models.ForeignKey("scheduling.Session", on_delete=models.PROTECT, related_name="bookings", verbose_name="场次")
    status = models.CharField("状态", max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    cancelled_at = models.DateTimeField("取消时间", null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "预约记录"
        verbose_name_plural = "预约记录"
        indexes = [
            models.Index(fields=["member", "-created_at"], name="booking_member_created_idx"),
            models.Index(fields=["session"], condition=Q(status="confirmed"), name="booking_confirmed_session_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["member", "session"], condition=Q(status="confirmed"), name="one_active_booking_per_member_session"),
            models.CheckConstraint(condition=Q(status="confirmed", cancelled_at__isnull=True) | Q(status="cancelled", cancelled_at__isnull=False), name="booking_status_timestamp_consistent"),
        ]
