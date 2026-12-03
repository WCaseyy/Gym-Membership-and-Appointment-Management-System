from datetime import datetime, time, timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import User
from attendance.models import Attendance
from attendance.services import record_attendance
from bookings.models import Booking
from bookings.services import book_session
from memberships.services import check_membership_eligibility
from scheduling.models import Room, RoomHours, Service, Session, TrainerAvailability, TrainerQualification
from scheduling.services import validate_session


class Command(BaseCommand):
    help = "Create local demo accounts and a rolling seven-day schedule without deleting data."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo 仅允许在 DJANGO_DEBUG=True 的本地演示环境执行。")
        users, created_sessions, demo_services = self._seed_schedule()
        self._seed_memberships(users, demo_services)
        self._seed_attendance(users, demo_services[0])
        # One real fully booked private slot demonstrates the unavailable state.
        private_slot = Session.objects.filter(
            service__in=demo_services, service__kind="personal", status=Session.Status.PUBLISHED, starts_at__gt=timezone.now(),
        ).order_by("starts_at").first()
        if (private_slot and not private_slot.bookings.filter(status="confirmed").exists()
                and check_membership_eligibility(
                    member_id=users["member2"].pk, service_id=private_slot.service_id,
                    starts_at=private_slot.starts_at, ends_at=private_slot.ends_at,
                ).allowed):
            book_session(member_id=users["member2"].pk, session_id=private_slot.pk)
        self.stdout.write(self.style.SUCCESS(f"新增 {created_sessions} 个未来场次；已有账户、密码及预约保持不变。"))
        self.stdout.write("初次创建的演示账户：member / member2 / trainer / admin；密码：GymDemo123!")

    @transaction.atomic
    def _seed_schedule(self):
        users = {}
        for username, name, role in [
            ("member", "林同学", "member"), ("member2", "陈同学", "member"),
            ("demo_attended", "演示会员·小林", "member"),
            ("demo_absent", "演示会员·小周", "member"),
            ("demo_pending", "演示会员·小陈", "member"),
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
        for room in (room_a, room_b, room_c):
            RoomHours.objects.get_or_create(room=room, defaults={"opens_at": time(8), "closes_at": time(21)})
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
        demo_services = []
        created_sessions = 0
        for name, kind, description, level, hour, room, trainer, capacity in definitions:
            service, _ = Service.objects.get_or_create(name=name, defaults={"kind": kind, "description": description, "level": level})
            demo_services.append(service)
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
        return users, created_sessions, demo_services

    @transaction.atomic
    def _seed_memberships(self, users, demo_services):
        from memberships.models import Membership, MembershipPlan, PlanService
        from memberships.services import grant_membership
        plan, _ = MembershipPlan.objects.get_or_create(
            name="演示全服务30天 v1", defaults={"duration_days": 30, "description": "演示套餐：包含团课与私教服务。"})
        if not plan.sealed_at:
            for service in demo_services:
                PlanService.objects.get_or_create(plan=plan, service=service)
        for name in ("member", "member2", "demo_attended", "demo_absent", "demo_pending"):
            if not Membership.objects.filter(member=users[name]).exists():
                grant_membership(actor=users["admin"], member_id=users[name].pk,
                    plan_id=plan.pk, starts_at=timezone.now() - timedelta(days=1))

    @transaction.atomic
    def _seed_attendance(self, users, service):
        # Import a completed demo class with a historical booking timestamp. Live
        # bookings continue to use book_session, which rejects past classes.
        now = timezone.localtime()
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if now < day + timedelta(minutes=1):
            day -= timedelta(days=1)
        start = day + timedelta(hours=8)
        end = start + timedelta(minutes=30)
        if end > now:
            start, end = day, day + timedelta(minutes=1)

        members = [users[name] for name in ("demo_attended", "demo_absent", "demo_pending")]
        coach = users["trainer"]
        list(User.objects.select_for_update(no_key=True).filter(
            pk__in=[coach.pk, *(m.pk for m in members)]).order_by("pk"))
        room, _ = Room.objects.get_or_create(name="出勤演示室", defaults={"capacity": 3})
        Room.objects.select_for_update(no_key=True).get(pk=room.pk)
        existing = Session.objects.filter(room=room, trainer=coach, service=service,
                                          starts_at__date=day.date()).first()
        if existing:
            self.stdout.write(f"出勤演示场次 #{existing.pk} 已存在，保留现场登记结果。")
            return
        overlaps = Session.objects.filter(status="published", starts_at__lt=end, ends_at__gt=start)
        if (room.capacity < 3 or coach.role != User.Role.TRAINER or not coach.is_active
                or not TrainerQualification.objects.filter(trainer=coach, service=service, is_active=True).exists()
                or overlaps.filter(Q(room=room) | Q(trainer=coach)).exists()
                or Booking.objects.filter(session__in=overlaps, member__in=members, status="confirmed").exists()):
            self.stdout.write(self.style.WARNING("演示资源条件不满足，已跳过历史出勤场次。"))
            return
        for member in members:
            eligibility = check_membership_eligibility(member_id=member.pk, service_id=service.pk,
                                                       starts_at=start, ends_at=end)
            if not eligibility.allowed:
                self.stdout.write(self.style.WARNING(f"{member.username} 资格未覆盖演示课程，已跳过该场次。"))
                return
        availability, _ = TrainerAvailability.objects.get_or_create(trainer=coach, starts_at=start, ends_at=end)
        if not availability.is_active:
            self.stdout.write(self.style.WARNING("教练在演示时段的可用性已停用，已跳过该场次。"))
            return
        slot = Session.objects.create(service=service, trainer=coach, room=room,
                                      starts_at=start, ends_at=end, capacity=3)
        for member, status in zip(members, (Attendance.Status.ATTENDED, Attendance.Status.ABSENT, None)):
            booking = Booking.objects.create(member=member, session=slot)
            Booking.objects.filter(pk=booking.pk).update(created_at=start - timedelta(minutes=5))
            if status:
                record_attendance(operator_id=coach.pk, session_id=slot.pk, booking_id=booking.pk, status=status)
        self.stdout.write(f"出勤演示场次 #{slot.pk}：{day.date()} {start:%H:%M}，出勤演示室。")
