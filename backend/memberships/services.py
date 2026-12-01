from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from config.exceptions import BusinessError
from .models import Membership, MembershipPlan


def require_admin(actor):
    if not actor.is_authenticated or not actor.is_active or not actor.is_staff or not (actor.is_superuser or actor.role == User.Role.ADMIN):
        raise BusinessError("permission_denied", "仅管理员可以管理会员资格。", 403)


@transaction.atomic
def grant_membership(*, actor, member_id, plan_id, starts_at, renewed_from_id=None):
    require_admin(actor)
    member = User.objects.select_for_update().get(pk=member_id)
    if member.role != User.Role.MEMBER or not member.is_active:
        raise BusinessError("member_required", "请选择启用的会员账户。", 400)
    if timezone.is_naive(starts_at):
        raise BusinessError("invalid_membership_time", "开始时间必须包含时区。", 400)
    if renewed_from_id:
        previous = Membership.objects.get(pk=renewed_from_id, member=member)
        existing = Membership.objects.filter(renewed_from=previous).first()
        if existing:
            return existing
        if previous.status == Membership.Status.REVOKED:
            raise BusinessError("membership_revoked", "已撤销资格不能直接续期，请重新开通。")
        starts_at = max(timezone.now(), previous.ends_at)
    plan = MembershipPlan.objects.select_for_update().get(pk=plan_id)
    if not plan.is_active or not plan.services.exists():
        raise BusinessError("plan_unavailable", "套餐已停用或未配置服务，不能开通。")
    if not plan.sealed_at:
        MembershipPlan.objects.filter(pk=plan.pk).update(sealed_at=timezone.now())
    return Membership.objects.create(
        member=member, plan=plan, starts_at=starts_at,
        ends_at=starts_at + timedelta(days=plan.duration_days),
        created_by=actor, renewed_from_id=renewed_from_id,
    )


@transaction.atomic
def renew_membership(*, actor, membership_id):
    require_admin(actor)
    previous = Membership.objects.get(pk=membership_id)
    return grant_membership(actor=actor, member_id=previous.member_id, plan_id=previous.plan_id,
                            starts_at=previous.ends_at, renewed_from_id=previous.pk)


@transaction.atomic
def revoke_membership(*, actor, membership_id, reason):
    require_admin(actor)
    reason = reason.strip()
    if not reason or len(reason) > 200:
        raise BusinessError("invalid_revocation_reason", "请填写 1 至 200 字的撤销原因。", 400)
    reference = Membership.objects.get(pk=membership_id)
    User.objects.select_for_update().get(pk=reference.member_id)
    membership = Membership.objects.select_for_update().get(pk=membership_id)
    if membership.status == Membership.Status.REVOKED:
        return membership
    Membership.objects.filter(pk=membership_id).update(status=Membership.Status.REVOKED,
        revoked_at=timezone.now(), revoked_by=actor, revocation_reason=reason)
    membership.refresh_from_db()
    return membership


@dataclass(frozen=True)
class EligibilityResult:
    allowed: bool
    code: str
    message: str
    membership_id: int | None = None


def check_membership_eligibility(*, member_id, service_id, starts_at, ends_at):
    """Read-only. Atomic booking/rescheduling must lock User first (same as writes above).

    Qualification covers [starts_at, ends_at); never concatenate separate records.
    Disabling a plan blocks issuance, not previously granted rights.
    """
    if (timezone.is_naive(starts_at) or timezone.is_naive(ends_at) or ends_at <= starts_at):
        return EligibilityResult(False, "invalid_membership_time", "课程必须使用合法的带时区时间区间。")
    if not User.objects.filter(pk=member_id, role="member", is_active=True).exists():
        return EligibilityResult(False, "member_required", "仅有效的会员账户可以预约。")
    active = Membership.objects.filter(member_id=member_id, status=Membership.Status.ACTIVE)
    if not active.exists():
        return EligibilityResult(False, "membership_required", "暂无可用会员资格，请联系管理员开通。")
    covering = active.filter(starts_at__lte=starts_at, ends_at__gte=ends_at)
    if not covering.exists():
        return EligibilityResult(False, "membership_time_not_covered", "会员资格未覆盖整节课，请检查有效期或续期。")
    matched = covering.filter(plan__service_links__service_id=service_id).order_by("ends_at", "id").first()
    if not matched:
        return EligibilityResult(False, "membership_service_not_included", "套餐不包含这项服务。")
    return EligibilityResult(True, "eligible", "资格校验通过。", matched.pk)


def require_eligible_membership(**kwargs):
    result = check_membership_eligibility(**kwargs)
    if not result.allowed:
        raise BusinessError(result.code, result.message, 403 if result.code == "member_required" else 409)
    return result.membership_id
