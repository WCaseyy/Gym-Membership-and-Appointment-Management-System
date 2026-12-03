from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import close_old_connections, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from scheduling.models import Room, Service, Session, TrainerAvailability, TrainerQualification
from memberships.tests.helpers import grant_fixture


def admin_url(name, *args):
    return reverse(f"admin:scheduling_{name}", args=args)


def resources():
    admin = User.objects.create_superuser("scheduler", password=None, role=User.Role.ADMIN)
    coach = User.objects.create_user("coach", role=User.Role.TRAINER)
    other_coach = User.objects.create_user("coach2", role=User.Role.TRAINER)
    room = Room.objects.create(name="Studio", capacity=8)
    service = Service.objects.create(name="Yoga", kind=Service.Kind.GROUP)
    starts = timezone.localtime().replace(minute=0, second=0, microsecond=0) + timedelta(days=2)
    return admin, coach, other_coach, room, service, starts


def schedule_data(service, coach, room, starts, ends, capacity=8, **extra):
    data = {"service": service.pk, "trainer": coach.pk, "room": room.pk, "capacity": capacity}
    for name, when in (("starts_at", starts), ("ends_at", ends)):
        data[f"{name}_0"] = when.strftime("%Y-%m-%d")
        data[f"{name}_1"] = when.strftime("%H:%M:%S")
    return {**data, **extra}


def allow(coach, service, starts, ends):
    TrainerQualification.objects.get_or_create(trainer=coach, service=service)
    return TrainerAvailability.objects.create(trainer=coach, starts_at=starts, ends_at=ends)


class SchedulingAdminTests(TestCase):
    def setUp(self):
        admin, self.coach, self.other, self.room, self.service, self.start = resources()
        self.end = self.start + timedelta(hours=1)
        self.client.force_login(admin)

    def test_dashboard_worklists_and_booking_drilldown(self):
        starts = timezone.localtime().replace(hour=9, minute=0, second=0, microsecond=0)
        today = Session.objects.create(service=self.service, trainer=self.coach, room=self.room,
                                       starts_at=starts, ends_at=starts + timedelta(hours=1), capacity=8)
        other = Session.objects.create(service=self.service, trainer=self.coach, room=self.room,
                                       starts_at=self.start, ends_at=self.end, capacity=8)
        member = User.objects.create_user("member", role="member")
        booking = Booking.objects.create(member=member, session=today)
        Booking.objects.create(member=member, session=other)
        Booking.objects.create(member=member, session=today, status="cancelled", cancelled_at=timezone.now())
        membership = grant_fixture(member, self.service, starts_at=timezone.now() - timedelta(days=27))
        for model, key, expected in [
            ("scheduling_session", "today", today),
            ("bookings_booking", "today", booking),
            ("memberships_membership", "expiring", membership),
        ]:
            url = reverse(f"admin:{model}_changelist") + f"?worklist={key}"
            self.assertContains(self.client.get(reverse("admin:index")), url)
            page = self.client.get(url)
            self.assertEqual(list(page.context["cl"].result_list), [expected])
        page = self.client.get(admin_url("session_changelist"))
        self.assertContains(page, "1/8 · 查看预约")
        drilldown = self.client.get(reverse("admin:bookings_booking_changelist"),
                                    {"session__id__exact": today.pk, "status__exact": "confirmed"})
        self.assertEqual(list(drilldown.context["cl"].result_list), [booking])
        self.assertContains(self.client.get(admin_url("session_cancel", other.pk)), "<strong>1</strong>")

    def test_read_only_scheduler_only_sees_authorized_dashboard_data(self):
        from django.contrib.auth.models import Permission
        staff = User.objects.create_user("schedule_reader", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(content_type__app_label="scheduling", codename="view_session"))
        self.client.force_login(staff)
        index = self.client.get(reverse("admin:index"))
        self.assertContains(index, "今日已发布场次")
        self.assertNotContains(index, "今日课程有效预约")
        self.assertNotContains(index, "7 天内到期资格")
        self.assertNotContains(self.client.get(admin_url("session_changelist")), "有效预约")

    def add_session(self, **extra):
        return self.client.post(admin_url("session_add"), schedule_data(
            self.service, self.coach, self.room, self.start, self.end, **extra,
        ))

    def test_requires_qualification_and_full_availability_then_publishes(self):
        self.assertContains(self.add_session(), "有效授课资格")
        window = allow(self.coach, self.service, self.start, self.end - timedelta(minutes=1))
        self.assertContains(self.add_session(), "一条有效可用时间")
        window.ends_at = self.end
        window.save(update_fields=["ends_at"])
        self.assertEqual(self.add_session().status_code, 302)
        self.assertEqual(Session.objects.get().status, Session.Status.PUBLISHED)

    def test_admin_can_create_qualification_and_availability(self):
        self.assertEqual(self.client.post(admin_url("trainerqualification_add"), {
            "trainer": self.coach.pk, "service": self.service.pk, "is_active": "on",
        }).status_code, 302)
        self.assertEqual(self.client.post(admin_url("traineravailability_add"), {
            "trainer": self.coach.pk, "is_active": "on",
            "starts_at_0": self.start.strftime("%Y-%m-%d"), "starts_at_1": self.start.strftime("%H:%M:%S"),
            "ends_at_0": self.end.strftime("%Y-%m-%d"), "ends_at_1": self.end.strftime("%H:%M:%S"),
        }).status_code, 302)
        self.assertEqual(self.add_session().status_code, 302)

    def test_rejects_coach_and_room_conflicts_and_accepts_adjacent_session(self):
        later = self.end + timedelta(hours=1)
        allow(self.coach, self.service, self.start, later)
        allow(self.other, self.service, self.start, later)
        self.assertEqual(self.add_session().status_code, 302)
        room2 = Room.objects.create(name="Annex", capacity=8)
        for coach, room, message in [
            (self.coach, room2, "教练在该时段已有场次"),
            (self.other, self.room, "场地在该时段已有场次"),
        ]:
            response = self.client.post(admin_url("session_add"), schedule_data(
                self.service, coach, room, self.start, self.end,
            ))
            self.assertContains(response, message)
        self.assertEqual(self.client.post(admin_url("session_add"), schedule_data(
            self.service, self.coach, self.room, self.end, later,
        )).status_code, 302)
        self.assertEqual(Session.objects.count(), 2)

    def test_room_and_personal_capacity(self):
        allow(self.coach, self.service, self.start, self.end)
        self.assertContains(self.add_session(capacity=9), "不能超过场地容量")
        self.service.kind = Service.Kind.PERSONAL
        self.service.save(update_fields=["kind"])
        self.assertContains(self.add_session(capacity=2), "容量必须为 1")
        self.assertEqual(self.add_session(capacity=1).status_code, 302)

    def test_future_session_blocks_revocation_or_shortening_of_required_availability(self):
        window = allow(self.coach, self.service, self.start, self.end)
        self.assertEqual(self.add_session().status_code, 302)
        change = admin_url("traineravailability_change", window.pk)
        data = {
            "starts_at_0": self.start.strftime("%Y-%m-%d"), "starts_at_1": self.start.strftime("%H:%M:%S"),
            "ends_at_0": self.end.strftime("%Y-%m-%d"), "ends_at_1": self.end.strftime("%H:%M:%S"),
        }
        self.assertContains(self.client.post(change, data), "会使未来场次失去")
        shortened = {**data, "ends_at_1": (self.end - timedelta(minutes=1)).strftime("%H:%M:%S"), "is_active": "on"}
        self.assertContains(self.client.post(change, shortened), "会使未来场次失去")
        TrainerAvailability.objects.create(
            trainer=self.coach, starts_at=self.start - timedelta(minutes=10), ends_at=self.end,
        )
        self.assertEqual(self.client.post(change, data).status_code, 302)
        window.refresh_from_db()
        self.assertFalse(window.is_active)

    def test_future_session_blocks_removing_trainer_qualification(self):
        allow(self.coach, self.service, self.start, self.end)
        self.assertEqual(self.add_session().status_code, 302)
        qualification = TrainerQualification.objects.get()
        change = admin_url("trainerqualification_change", qualification.pk)
        self.assertContains(self.client.post(change, {}), "还有已发布的未来场次")
        self.client.post(admin_url("session_cancel", Session.objects.get().pk), {"reason": "设备保养"})
        self.assertEqual(self.client.post(change, {}).status_code, 302)
        qualification.refresh_from_db()
        self.assertFalse(qualification.is_active)

    def test_occupied_session_capacity_and_protected_fields(self):
        later = self.end + timedelta(hours=1)
        allow(self.coach, self.service, self.start, later)
        allow(self.other, self.service, self.start, later)
        self.assertEqual(self.add_session().status_code, 302)
        session = Session.objects.get()
        for index in range(8):
            member = User.objects.create_user(f"member-{index}")
            Booking.objects.create(member=member, session=session)
        change = admin_url("session_change", session.pk)
        self.assertContains(self.client.post(change, schedule_data(
            self.service, self.coach, self.room, self.start, self.end, capacity=5,
        )), "当前有效预约人数（8 人）")
        for coach, starts, ends in [(self.other, self.start, self.end), (self.coach, self.end, later)]:
            self.assertContains(self.client.post(change, schedule_data(
                self.service, coach, self.room, starts, ends,
            )), "已有有效预约")
        session.refresh_from_db()
        self.assertEqual((session.capacity, session.trainer_id, session.starts_at), (8, self.coach.pk, self.start))

    def test_cancel_requires_reason_cascades_and_preserves_history(self):
        allow(self.coach, self.service, self.start, self.end)
        self.assertEqual(self.add_session().status_code, 302)
        session = Session.objects.get()
        member = User.objects.create_user("member")
        booking = Booking.objects.create(member=member, session=session)
        old = Booking.objects.create(
            member=member, session=session, status=Booking.Status.CANCELLED, cancel_reason="member",
            cancelled_at=timezone.now() - timedelta(hours=1),
        )
        url = admin_url("session_cancel", session.pk)
        self.assertContains(self.client.get(url), "确认取消")
        response = self.client.post(url, {"reason": "  "})
        self.assertEqual(response.status_code, 200)
        self.assertIn("reason", response.context["form"].errors)
        self.assertEqual(self.client.post(url, {"reason": "设备保养"}).status_code, 302)
        self.assertEqual(self.client.post(url, {"reason": "重复操作"}).status_code, 302)
        session.refresh_from_db()
        booking.refresh_from_db()
        old.refresh_from_db()
        self.assertEqual((session.status, session.cancel_reason), (Session.Status.CANCELLED, "设备保养"))
        self.assertEqual((booking.status, booking.cancel_reason, booking.cancelled_at),
                         (Booking.Status.CANCELLED, "session", session.cancelled_at))
        self.assertEqual(old.cancel_reason, "member")
        self.assertEqual(session.bookings.filter(status=Booking.Status.CONFIRMED).count(), 0)
        member_client = APIClient()
        member_client.force_login(member)
        self.assertEqual(member_client.get("/api/sessions/").json()["count"], 0)
        history = member_client.get("/api/bookings/").json()["results"]
        record = next(item for item in history if item["id"] == booking.pk)
        self.assertEqual((record["status"], record["cancel_reason"]), ("cancelled", "session"))
        self.assertEqual(self.add_session().status_code, 302)

    def test_staff_without_model_permission_cannot_cancel(self):
        allow(self.coach, self.service, self.start, self.end)
        self.assertEqual(self.add_session().status_code, 302)
        session = Session.objects.get()
        staff = User.objects.create_user("staff", is_staff=True, role=User.Role.TRAINER)
        self.client.force_login(staff)
        response = self.client.post(admin_url("session_cancel", session.pk), {"reason": "unauthorized"})
        self.assertEqual(response.status_code, 403)
        session.refresh_from_db()
        self.assertEqual(session.status, Session.Status.PUBLISHED)


class SchedulingConcurrencyTests(TransactionTestCase):
    def setUp(self):
        admin, self.coach, _, self.room, self.service, self.start = resources()
        self.end = self.start + timedelta(hours=1)
        allow(self.coach, self.service, self.start, self.end)
        self.session = Session.objects.create(
            trainer=self.coach, room=self.room, service=self.service, starts_at=self.start,
            ends_at=self.end, capacity=2,
        )
        self.member = User.objects.create_user("first-member")
        self.second = User.objects.create_user("second-member")
        grant_fixture(self.member, self.service)
        grant_fixture(self.second, self.service)
        self.admin_client = Client()
        self.admin_client.force_login(admin)
        self.member_client = APIClient()
        self.member_client.force_login(self.second)

    def race_with_booking(self, admin_path, data):
        ready = Barrier(2, timeout=10)

        def request(client, url, payload):
            close_old_connections()
            try:
                ready.wait()
                return client.post(url, payload).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            admin = pool.submit(request, self.admin_client, admin_path, data)
            member = pool.submit(request, self.member_client, "/api/bookings/", {"session_id": self.session.pk})
            return admin.result(timeout=15), member.result(timeout=15)

    def test_cancellation_racing_with_booking_leaves_no_confirmed_booking(self):
        admin, member = self.race_with_booking(
            admin_url("session_cancel", self.session.pk), {"reason": "设备保养"},
        )
        self.assertEqual(admin, 302)
        self.assertIn(member, (201, 409))
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, Session.Status.CANCELLED)
        self.assertFalse(self.session.bookings.filter(status=Booking.Status.CONFIRMED).exists())
        self.assertEqual(self.session.bookings.filter(cancel_reason="session").count(), int(member == 201))

    def test_capacity_reduction_racing_with_booking_never_exceeds_capacity(self):
        Booking.objects.create(member=self.member, session=self.session)
        admin, member = self.race_with_booking(
            admin_url("session_change", self.session.pk),
            schedule_data(self.service, self.coach, self.room, self.start, self.end, capacity=1),
        )
        self.assertIn((admin, member), ((302, 409), (200, 201)))
        self.session.refresh_from_db()
        self.assertEqual(self.session.bookings.filter(status=Booking.Status.CONFIRMED).count(), self.session.capacity)
