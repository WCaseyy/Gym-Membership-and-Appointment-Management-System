"""出勤模块测试：覆盖分工文档成员 D 的四条验收红线。

1. 教练只能看到/操作本人课程（越权 403）
2. 已取消预约、已取消场次、未开课均不可登记（409）
3. 重复提交幂等返回同一记录，数据库层不产生重复行
4. 未登记 = 无记录（unrecorded），不自动算缺席
另覆盖：管理员权限、更正处理、教练日程过滤。
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from scheduling.models import Room, Service, Session

from ..models import Attendance


def _make_user(username, role):
    return User.objects.create(username=username, display_name=username, role=role)


class AttendanceFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.trainer = _make_user("trainer1", User.Role.TRAINER)
        self.other_trainer = _make_user("trainer2", User.Role.TRAINER)
        self.admin = _make_user("admin1", User.Role.ADMIN)
        self.m1 = _make_user("member1", User.Role.MEMBER)
        self.m2 = _make_user("member2", User.Role.MEMBER)
        self.m3 = _make_user("member3", User.Role.MEMBER)
        self.m4 = _make_user("member4", User.Role.MEMBER)

        now = timezone.now()
        self.service = Service.objects.create(name="瑜伽", kind=Service.Kind.GROUP)
        self.room = Room.objects.create(name="A教室", capacity=20)
        self.session1 = Session.objects.create(  # 进行中
            service=self.service, trainer=self.trainer, room=self.room,
            starts_at=now - timedelta(minutes=10), ends_at=now + timedelta(minutes=50), capacity=10,
        )
        self.session_cancelled = Session.objects.create(  # 已取消（已过开课时间）
            service=self.service, trainer=self.trainer, room=self.room,
            starts_at=now - timedelta(minutes=10), ends_at=now + timedelta(minutes=50),
            capacity=10, status=Session.Status.CANCELLED,
        )
        self.session_future = Session.objects.create(  # 未开课
            service=self.service, trainer=self.trainer, room=self.room,
            starts_at=now + timedelta(hours=2), ends_at=now + timedelta(hours=3), capacity=10,
        )
        self.b1 = Booking.objects.create(member=self.m1, session=self.session1)  # 可登记
        self.b2 = Booking.objects.create(  # 已取消预约
            member=self.m2, session=self.session1, status=Booking.Status.CANCELLED,
            cancelled_at=now,
        )
        self.b3 = Booking.objects.create(member=self.m3, session=self.session1)  # 重复提交
        self.b4 = Booking.objects.create(member=self.m4, session=self.session_cancelled)
        self.b5 = Booking.objects.create(member=self.m1, session=self.session_future)  # 未开课

    def _auth(self, user):
        self.client.force_authenticate(user)

    def _record(self, session, booking, status="attended", user=None):
        self._auth(user or self.trainer)
        return self.client.post(
            f"/api/attendance/sessions/{session.pk}/attendance/",
            {"booking_id": booking.pk, "status": status},
        )

    # ---------- 红线 1：越权 ----------
    def test_other_trainer_cannot_view_roster_or_record(self):
        resp = self.client.get(f"/api/attendance/sessions/{self.session1.pk}/roster/")
        self.assertEqual(resp.status_code, 403)
        resp = self._record(self.session1, self.b1, user=self.other_trainer)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Attendance.objects.count(), 0)

    def test_admin_can_manage_any_session(self):
        resp = self._record(self.session1, self.b1, user=self.admin)
        self.assertEqual(resp.status_code, 201)

    def test_trainer_session_list_only_own(self):
        other_room = Room.objects.create(name="B教室", capacity=20)
        other_session = Session.objects.create(
            service=self.service, trainer=self.other_trainer, room=other_room,
            starts_at=timezone.now(), ends_at=timezone.now() + timedelta(hours=1), capacity=10,
        )
        self._auth(self.trainer)
        resp = self.client.get("/api/attendance/")
        returned = [item["id"] for item in resp.json()["results"]]
        self.assertIn(self.session1.pk, returned)
        self.assertNotIn(other_session.pk, returned)

    # ---------- 红线 2：取消/未开课不可登记 ----------
    def test_cancelled_booking_rejected(self):
        resp = self._record(self.session1, self.b2)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error"]["code"], "booking_cancelled")

    def test_cancelled_session_rejected(self):
        resp = self._record(self.session_cancelled, self.b4)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error"]["code"], "session_cancelled")

    def test_not_started_session_rejected(self):
        resp = self._record(self.session_future, self.b5)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error"]["code"], "session_not_started")

    def test_invalid_status_rejected(self):
        resp = self._record(self.session1, self.b1, status="late")
        self.assertEqual(resp.status_code, 409)

    def test_booking_of_other_session_rejected(self):
        resp = self._record(self.session1, self.b5)  # b5 属于未来场次
        self.assertEqual(resp.status_code, 404)

    # ---------- 红线 3：重复提交 ----------
    def test_duplicate_submit_returns_same_record_single_row(self):
        first = self._record(self.session1, self.b3)
        self.assertEqual(first.status_code, 201)
        second = self._record(self.session1, self.b3)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(Attendance.objects.filter(booking=self.b3).count(), 1)

    # ---------- 红线 4：未登记 ≠ 缺席 ----------
    def test_unrecorded_is_not_absent(self):
        self._auth(self.trainer)
        resp = self.client.get(f"/api/attendance/sessions/{self.session1.pk}/roster/")
        roster = {item["booking_id"]: item for item in resp.json()["roster"]}
        self.assertEqual(roster[self.b1.pk]["attendance_status"], "unrecorded")
        self.assertTrue(roster[self.b1.pk]["is_valid"])
        self.assertFalse(roster[self.b2.pk]["is_valid"])

    # ---------- 更正 ----------
    def test_correction_updates_status_and_recorder(self):
        first = self._record(self.session1, self.b1, status="attended")
        self._auth(self.admin)
        resp = self.client.post(
            f"/api/attendance/sessions/{self.session1.pk}/attendance/{self.b1.pk}/correct/",
            {"status": "absent"},
        )
        self.assertEqual(resp.status_code, 200)
        record = Attendance.objects.get(pk=first.json()["id"])
        self.assertEqual(record.status, "absent")
        self.assertEqual(record.corrected_by, self.admin)
        self.assertIsNotNone(record.corrected_at)

    def test_correction_requires_existing_record(self):
        self._auth(self.trainer)
        resp = self.client.post(
            f"/api/attendance/sessions/{self.session1.pk}/attendance/{self.b1.pk}/correct/",
            {"status": "absent"},
        )
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["error"]["code"], "attendance_not_found")

    # ---------- 名单访问 ----------
    def test_trainer_can_view_own_roster(self):
        self._auth(self.trainer)
        resp = self.client.get(f"/api/attendance/sessions/{self.session1.pk}/roster/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()["roster"]), 3)

    def test_django_admin_is_read_only_even_for_superuser(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/")
        self.admin.is_staff = self.admin.is_superuser = True
        request.user = self.admin
        model_admin = admin.site.get_model_admin(Attendance)
        self.assertTrue(model_admin.has_view_permission(request))
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))

    def test_correction_checks_session_and_booking_state(self):
        self._auth(self.trainer)
        for booking, code in [(self.b2, "booking_cancelled"), (self.b4, "session_cancelled"),
                              (self.b5, "session_not_started")]:
            with self.subTest(code=code):
                record = Attendance.objects.create(booking=booking, operator=self.trainer, status="absent")
                result = self.client.post(
                    f"/api/attendance/sessions/{booking.session_id}/attendance/{booking.pk}/correct/",
                    {"status": "attended"},
                )
                self.assertEqual(result.status_code, 409)
                self.assertEqual(result.json()["error"]["code"], code)
                record.refresh_from_db()
                self.assertEqual(record.status, "absent")
                self.assertIsNone(record.corrected_by_id)
