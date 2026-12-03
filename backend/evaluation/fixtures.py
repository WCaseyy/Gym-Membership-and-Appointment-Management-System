from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from memberships.models import MembershipPlan, PlanService
from memberships.services import grant_membership
from scheduling.models import Room, Service, Session, TrainerAvailability, TrainerQualification
from scheduling.services import validate_session

PASSWORD = 'F-Local-Test-Only-5003!'


class Scenario:
    def __init__(self, count=8):
        self.admin = User.objects.create_superuser('f_admin',password=PASSWORD,role='admin')
        self.coach = User.objects.create_user('f_coach',password=PASSWORD,role='trainer')
        self.other_coach = User.objects.create_user('f_other_coach',password=PASSWORD,role='trainer')
        self.members = [User.objects.create_user(f'f_user_{i}',password=PASSWORD,role='member') for i in range(count)]
        self.service=Service.objects.create(name='F test group',kind='group')
        self.room=Room.objects.create(name='F test room',capacity=20)
        self.plan=MembershipPlan.objects.create(name='F test rights',duration_days=365)
        PlanService.objects.create(plan=self.plan,service=self.service)
        TrainerQualification.objects.create(trainer=self.coach,service=self.service)
        self.start=timezone.localtime().replace(hour=12,minute=0,second=0,microsecond=0)+timedelta(days=3)

    def grant(self, member, starts=None):
        return grant_membership(actor=self.admin,member_id=member.pk,plan_id=self.plan.pk,
                                starts_at=starts or timezone.now()-timedelta(days=7))

    def session(self, offset=0,capacity=2,past=False):
        start=self.start+timedelta(hours=offset)
        if past:
            start=timezone.now()-timedelta(days=2)+timedelta(hours=offset)
        end=start+timedelta(hours=1)
        TrainerAvailability.objects.get_or_create(trainer=self.coach,starts_at=start,ends_at=end)
        session=Session(service=self.service,trainer=self.coach,room=self.room,
                        starts_at=start,ends_at=end,capacity=capacity)
        if not past:
            with transaction.atomic():
                validate_session(session)
                session.save()
        else:
            session.save()
        return session
