from datetime import timedelta
from django.utils import timezone
from accounts.models import User
from memberships.models import MembershipPlan, PlanService
from memberships.services import grant_membership


def grant_fixture(member, service, starts_at=None):
    actor, _ = User.objects.get_or_create(username='membership_test_admin', defaults={'role': 'admin', 'is_staff': True})
    plan, _ = MembershipPlan.objects.get_or_create(name=f'Test plan {service.pk}', defaults={'duration_days': 30})
    if not plan.sealed_at:
        PlanService.objects.get_or_create(plan=plan, service=service)
    return grant_membership(actor=actor, member_id=member.pk, plan_id=plan.pk,
                            starts_at=starts_at or timezone.now() - timedelta(days=1))
