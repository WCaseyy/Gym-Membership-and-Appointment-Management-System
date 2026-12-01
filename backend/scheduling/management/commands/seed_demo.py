from datetime import datetime, time, timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from bookings.services import book_session
from scheduling.models import Room, Service, Session, TrainerAvailability, TrainerQualification
from scheduling.services import validate_session


class Command(BaseCommand):
    help = "Create local demo accounts and a rolling seven-day schedule without deleting data."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo 仅允许在 DJANGO_DEBUG=True 的本地演示环境执行。")
        users, created_sessions = self._seed_schedule()
        self._seed_memberships(users)
        # One real fully booked private slot demonstrates the unavailable state.
        private_slot = Session.objects.filter(
            service__kind="personal", status=Session.Status.PUBLISHED, starts_at__gt=timezone.now(),
        ).order_by("starts_at").first()
        if private_slot and not private_slot.bookings.filter(status="confirmed").exists():
            book_session(member_id=users["member2"].pk, session_id=private_slot.pk)
        self.stdout.write(self.style.SUCCESS(f"新增 {created_sessions} 个场次；已有账户、密码及预约保持不变。"))
        self.stdout.write("初次创建的演示账户：member / member2 / trainer / admin；密码：GymDemo123!")

    @transaction.atomic
    def _seed_schedule(self):
        users = {}
        for username, name, role in [
            ("member", "林同学", "member"), ("member2", "陈同学", "member"),
            ("trainer", "林教练", "trainer"), ("trainer2", "周教练", "trainer"),
            ("admin", "课程管理员", "admin"),
        ]:
            user, created = User.objects.get_or_create(username=username, defaults={"display_name": name, "role": role, "is_staff": role == "admin", "is_superuser": role == "admin"})
            if created:
                user.set_password("GymDemo123!")
                user.save()
            users[username] = user
        room_a, _ = Room.objects.get_or_create(name="A 馆 · 团课空间", defaults={"capacity": 16})
        room_b, _ = Room.objects.get_or_create(name="B 馆 · 力量空间", defaults={"capacity": 12})
        room_c, _ = Room.objects.get_or_create(name="C 馆 · 私教空间", defaults={"capacity": 1})
        definitions = [
            ("舒展瑜伽", "group", "舒缓呼吸，唤醒身体。在一呼一吸之间，找回属于自己的节奏。", "入门友好", 9, room_a, "trainer", 12),
            ("全身力量", "group", "从基础动作出发，练习稳定与控制，让每一次发力更有力量。", "中等强度", 12, room_b, "trainer2", 10),
            ("燃脂循环", "group", "结合有氧与功能训练，在循序渐进的节奏里，感受运动的快乐。", "进阶挑战", 18, room_a, "trainer", 16),
            ("一对一体能", "personal", "与教练一起建立适合你的训练节奏，专注动作、目标与每一次进步。", "个性训练", 15, room_c, "trainer2", 1),
        ]
        # Match the scheduler's lock order before holding multiple resource locks.
        list(User.objects.select_for_update(no_key=True).filter(
            pk__in=[users["trainer"].pk, users["trainer2"].pk],
        ).order_by("pk"))
        created_sessions = 0
        for name, kind, description, level, hour, room, trainer, capacity in definitions:
            service, _ = Service.objects.get_or_create(name=name, defaults={"kind": kind, "description": description, "level": level})
            for offset in range(1, 8):
                start = timezone.make_aware(datetime.combine(timezone.localdate() + timedelta(days=offset), time(hour)))
                if Session.objects.filter(service=service, starts_at=start).exists():
                    continue
                ends_at = start + timedelta(hours=1)
                coach = users[trainer]
                qualification, _ = TrainerQualification.objects.get_or_create(trainer=coach, service=service)
                availability, _ = TrainerAvailability.objects.get_or_create(
                    trainer=coach, starts_at=start, ends_at=ends_at,
                )
                if not qualification.is_active or not availability.is_active:
                    continue
                session = Session(
                    service=service, trainer=coach, room=room, starts_at=start,
                    ends_at=ends_at, capacity=capacity,
                )
                validate_session(session)
                session.save()
                created_sessions += 1
        return users, created_sessions

    @transaction.atomic
    def _seed_memberships(self, users):
        from memberships.models import Membership, MembershipPlan, PlanService
        from memberships.services import grant_membership
        plan, _ = MembershipPlan.objects.get_or_create(
            name="演示全服务30天 v1", defaults={"duration_days": 30})
        if not plan.sealed_at:
            for service in Service.objects.all():
                PlanService.objects.get_or_create(plan=plan, service=service)
        for name in ("member", "member2"):
            if not Membership.objects.filter(member=users[name]).exists():
                grant_membership(actor=users["admin"], member_id=users[name].pk,
                    plan_id=plan.pk, starts_at=timezone.now() - timedelta(days=1))
