from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Q
from django.db.models.signals import m2m_changed, pre_delete
from django.dispatch import receiver
from django.utils import timezone


class MembershipPlan(models.Model):
    name = models.CharField("套餐名称（含版本）", max_length=100, unique=True)
    duration_days = models.PositiveIntegerField("有效天数")
    description = models.TextField("说明", blank=True)
    is_active = models.BooleanField("允许新开通", default=True)
    sealed_at = models.DateTimeField("权益锁定时间", null=True, editable=False)
    services = models.ManyToManyField("scheduling.Service", through="PlanService", related_name="membership_plans", verbose_name="包含服务")

    class Meta:
        verbose_name = "会员套餐"
        verbose_name_plural = "会员套餐"
        constraints = [models.CheckConstraint(condition=Q(duration_days__gte=1), name="plan_positive_days")]

    def __str__(self):
        return self.name

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.pk:
            old = type(self).objects.select_for_update().get(pk=self.pk)
            if old.sealed_at and any(getattr(old, f) != getattr(self, f) for f in ("name", "duration_days", "description", "sealed_at")):
                raise ValidationError("已发放套餐的权益已锁定，请创建新版本；仍可停用新开通。")
        self.full_clean()
        return super().save(*args, **kwargs)


class PlanService(models.Model):
    plan = models.ForeignKey(MembershipPlan, on_delete=models.CASCADE, related_name="service_links")
    service = models.ForeignKey("scheduling.Service", on_delete=models.PROTECT)

    class Meta:
        verbose_name = "套餐服务"
        verbose_name_plural = "套餐服务"
        constraints = [models.UniqueConstraint(fields=["plan", "service"], name="unique_plan_service")]

    @transaction.atomic
    def save(self, *args, **kwargs):
        plan_ids = {self.plan_id}
        if self.pk:
            plan_ids.add(type(self).objects.get(pk=self.pk).plan_id)
        if any(p.sealed_at for p in MembershipPlan.objects.select_for_update().filter(pk__in=plan_ids).order_by("pk")):
            raise ValidationError("已发放套餐的服务不可更改，请创建新版本。")
        self.full_clean()
        return super().save(*args, **kwargs)


@receiver(pre_delete, sender=PlanService)
def protect_issued_services(sender, instance, **kwargs):
    if any(p.sealed_at for p in MembershipPlan.objects.select_for_update().filter(pk=instance.plan_id)):
        raise ValidationError("已发放套餐的服务不可删除。")


@receiver(m2m_changed, sender=PlanService)
def protect_service_manager(sender, instance, action, reverse, pk_set, **kwargs):
    if action not in ("pre_add", "pre_remove", "pre_clear"):
        return
    if reverse:
        plans = MembershipPlan.objects.filter(pk__in=pk_set) if pk_set is not None else instance.membership_plans.all()
    else:
        plans = MembershipPlan.objects.filter(pk=instance.pk)
    # Evaluating all rows locks drafts too, serializing edits against issuance.
    if any(p.sealed_at for p in plans.select_for_update().order_by("pk")):
        raise ValidationError("已发放套餐的服务不可更改。")


class Membership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "未撤销"
        REVOKED = "revoked", "已撤销"

    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships", limit_choices_to={"role": "member"}, verbose_name="会员")
    plan = models.ForeignKey(MembershipPlan, on_delete=models.PROTECT, related_name="memberships", verbose_name="套餐")
    starts_at = models.DateTimeField("开始时间")
    ends_at = models.DateTimeField("结束时间")
    status = models.CharField("状态", max_length=12, choices=Status.choices, default=Status.ACTIVE)
    renewed_from = models.OneToOneField("self", on_delete=models.PROTECT, null=True, blank=True, related_name="renewal", verbose_name="续期来源")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_memberships", verbose_name="开通管理员")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="revoked_memberships", verbose_name="撤销管理员")
    revoked_at = models.DateTimeField("撤销时间", null=True, blank=True)
    revocation_reason = models.CharField("撤销原因", max_length=200, blank=True)

    class Meta:
        ordering = ["-starts_at", "-id"]
        verbose_name = "会员资格"
        verbose_name_plural = "会员资格"
        indexes = [models.Index(fields=["member", "status", "ends_at"], name="membership_lookup_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="membership_positive_duration"),
            models.CheckConstraint(condition=(Q(status="active", revoked_at__isnull=True, revoked_by__isnull=True, revocation_reason="") | (Q(status="revoked", revoked_at__isnull=False, revoked_by__isnull=False) & ~Q(revocation_reason=""))), name="membership_revoke_consistent"),
        ]

    def __str__(self):
        return f"{self.member} · {self.plan} · #{self.pk}"

    @property
    def effective_status(self):
        now = timezone.now()
        if self.status == self.Status.REVOKED:
            return "revoked"
        if self.starts_at > now:
            return "future"
        return "expired" if self.ends_at <= now else "current"

    def clean(self):
        if not self._state.adding:
            return
        if self.member_id and (self.member.role != "member" or not self.member.is_active):
            raise ValidationError({"member": "请选择启用的会员账户。"})
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "结束时间必须晚于开始时间。"})
        for value in (self.starts_at, self.ends_at):
            if value and timezone.is_naive(value):
                raise ValidationError("必须使用带时区的时间。")

    def save(self, *args, **kwargs):
        # All issuance/revocation goes through services; existing history is immutable.
        if not self._state.adding:
            raise ValidationError("资格历史不可直接编辑，请使用开通、续期或撤销操作。")
        self.full_clean()
        return super().save(*args, **kwargs)
