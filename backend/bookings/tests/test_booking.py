from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from config.exceptions import BusinessError
from scheduling.models import Room, Service, Session
from bookings.models import Booking
from bookings.services import book_session, cancel_booking


def make_fixture():
    member = User.objects.create_user(username="alice", password="TestPass123!", display_name="测试会员")
    trainer = User.objects.create_user(username="coach", role="trainer")
    room = Room.objects.create(name="测试场地", capacity=10)
    service = Service.objects.create(name="测试团课", kind="group")
    start = timezone.now() + timedelta(days=2)
    session = Session.objects.create(service=service, trainer=trainer, room=room, starts_at=start, ends_at=start + timedelta(hours=1), capacity=2)
    return member, trainer, room, service, session


class BookingTests(TestCase):
    def setUp(self):
        self.member, self.trainer, self.room, self.service, self.session = make_fixture()
        self.client = APIClient()
        self.client.force_authenticate(self.member)

    def test_anonymous_cannot_read_or_book(self):
        client = APIClient()
        for url in ("/api/sessions/", "/api/bookings/"):
            self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(client.post("/api/bookings/", {"session_id": self.session.pk}).status_code, 403)

    def test_create_repeat_cancel_and_rebook_preserves_history(self):
        response = self.client.post("/api/bookings/", {"session_id": self.session.pk}, format="json")
        self.assertEqual(response.status_code, 201)
        booking_id = response.data["id"]
        again = self.client.post("/api/bookings/", {"session_id": self.session.pk}, format="json")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.data["id"], booking_id)
        catalog = self.client.get("/api/sessions/").data["results"][0]
        self.assertEqual(catalog["remaining"], 1)
        self.assertEqual(catalog["my_booking_id"], booking_id)
        self.assertEqual(self.client.post(f"/api/bookings/{booking_id}/cancel/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/bookings/{booking_id}/cancel/").status_code, 200)
        rebook = self.client.post("/api/bookings/", {"session_id": self.session.pk}, format="json")
        self.assertEqual(rebook.status_code, 201)
        self.assertNotEqual(rebook.data["id"], booking_id)
        self.assertEqual(Booking.objects.filter(member=self.member).count(), 2)
        self.assertEqual(Booking.objects.filter(status="confirmed").count(), 1)

    def test_other_members_cannot_see_or_cancel(self):
        other = User.objects.create_user(username="other")
        booking, _ = book_session(member_id=other.pk, session_id=self.session.pk)
        self.assertEqual(self.client.get("/api/bookings/").data["count"], 0)
        response = self.client.post(f"/api/bookings/{booking.pk}/cancel/")
        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")

    def test_coach_sees_member_bookings_for_own_sessions(self):
        book_session(member_id=self.member.pk, session_id=self.session.pk)
        coach_client = APIClient()
        coach_client.force_authenticate(self.trainer)
        response = coach_client.get("/api/bookings/coach/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        result = response.data["results"][0]
        self.assertEqual(result["member_name"], "测试会员")
        self.assertEqual(result["session"]["id"], self.session.pk)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(coach_client.get("/api/bookings/coach/?status=cancelled").data["count"], 0)
        self.assertEqual(coach_client.get("/api/bookings/coach/?status=confirmed").data["count"], 1)
        # 会员不能访问教练接口
        self.assertEqual(self.client.get("/api/bookings/coach/").status_code, 403)

    def test_coach_cannot_see_other_trainers_bookings(self):
        book_session(member_id=self.member.pk, session_id=self.session.pk)
        other_trainer = User.objects.create_user(username="coach2", role="trainer")
        other_room = Room.objects.create(name="别的场地", capacity=10)
        other_session = Session.objects.create(
            service=self.service, trainer=other_trainer, room=other_room,
            starts_at=self.session.starts_at + timedelta(days=3),
            ends_at=self.session.starts_at + timedelta(days=3, hours=1), capacity=5,
        )
        other_member = User.objects.create_user(username="bob", display_name="另一会员")
        book_session(member_id=other_member.pk, session_id=other_session.pk)
        coach_client = APIClient()
        coach_client.force_authenticate(self.trainer)
        response = coach_client.get("/api/bookings/coach/")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["member_name"], "测试会员")
        # 教练视角下自己的会员列表也看不到别人的预约
        member_client = APIClient()
        member_client.force_authenticate(other_member)
        self.assertEqual(member_client.get("/api/bookings/").data["count"], 1)

    def test_client_cannot_choose_booking_owner(self):
        response = self.client.post("/api/bookings/", {"session_id": self.session.pk, "member_id": self.trainer.pk}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Booking.objects.get(pk=response.data["id"]).member_id, self.member.pk)

    def test_full_session_and_released_seat(self):
        users = [User.objects.create_user(username=f"u{i}") for i in range(2)]
        for user in users:
            book_session(member_id=user.pk, session_id=self.session.pk)
        response = self.client.post("/api/bookings/", {"session_id": self.session.pk}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "session_full")
        booking = Booking.objects.get(member=users[0])
        cancel_booking(member_id=users[0].pk, booking_id=booking.pk)
        self.assertEqual(self.client.post("/api/bookings/", {"session_id": self.session.pk}).status_code, 201)

    def test_started_session_rejects_booking_and_cancellation(self):
        booking, _ = book_session(member_id=self.member.pk, session_id=self.session.pk)
        Session.objects.filter(pk=self.session.pk).update(starts_at=timezone.now() - timedelta(minutes=10))
        self.assertEqual(self.client.post(f"/api/bookings/{booking.pk}/cancel/").status_code, 409)
        self.assertEqual(self.client.post("/api/bookings/", {"session_id": self.session.pk}).status_code, 409)

    def test_cancelled_session_cannot_be_booked(self):
        Session.objects.filter(pk=self.session.pk).update(status="cancelled")
        response = self.client.post("/api/bookings/", {"session_id": self.session.pk})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get("/api/sessions/").data["count"], 0)

    def test_trainer_and_inactive_member_rejected(self):
        with self.assertRaises(BusinessError) as result:
            book_session(member_id=self.trainer.pk, session_id=self.session.pk)
        self.assertEqual(result.exception.status_code, 403)
        self.member.is_active = False
        self.member.save()
        with self.assertRaises(BusinessError):
            book_session(member_id=self.member.pk, session_id=self.session.pk)

    def test_member_time_conflict(self):
        book_session(member_id=self.member.pk, session_id=self.session.pk)
        trainer = User.objects.create_user(username="coach2", role="trainer")
        room = Room.objects.create(name="另一场地", capacity=10)
        overlapping = Session.objects.create(service=self.service, trainer=trainer, room=room, starts_at=self.session.starts_at, ends_at=self.session.ends_at, capacity=5)
        response = self.client.post("/api/bookings/", {"session_id": overlapping.pk})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "member_time_conflict")

    def test_invalid_requests_have_structured_errors(self):
        for payload in ({}, {"session_id": -1}, {"session_id": "oops"}):
            response = self.client.post("/api/bookings/", payload, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.data)
        self.assertEqual(self.client.post("/api/bookings/", {"session_id": 999999}).status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/?date=bad").status_code, 400)
        self.assertEqual(self.client.get("/api/sessions/?kind=bad").status_code, 400)

    def test_date_kind_and_booking_filters(self):
        date = timezone.localtime(self.session.starts_at).date().isoformat()
        self.assertEqual(self.client.get(f"/api/sessions/?date={date}&kind=group").data["count"], 1)
        self.assertEqual(self.client.get("/api/sessions/?kind=personal").data["count"], 0)
        booking, _ = book_session(member_id=self.member.pk, session_id=self.session.pk)
        cancel_booking(member_id=self.member.pk, booking_id=booking.pk)
        self.assertEqual(self.client.get("/api/bookings/?status=confirmed").data["count"], 0)
        self.assertEqual(self.client.get("/api/bookings/?status=cancelled").data["count"], 1)

    def test_database_rejects_duplicate_active_booking(self):
        book_session(member_id=self.member.pk, session_id=self.session.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.create(member=self.member, session=self.session)

    def test_database_rejects_trainer_and_room_overlap(self):
        other_room = Room.objects.create(name="第二场地", capacity=10)
        other_trainer = User.objects.create_user(username="coach3", role="trainer")
        for trainer, room in ((self.trainer, other_room), (other_trainer, self.room)):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Session.objects.create(service=self.service, trainer=trainer, room=room, starts_at=self.session.starts_at, ends_at=self.session.ends_at, capacity=2)

    def test_adjacent_sessions_allowed_and_capacity_rules(self):
        adjacent = Session.objects.create(service=self.service, trainer=self.trainer, room=self.room, starts_at=self.session.ends_at, ends_at=self.session.ends_at + timedelta(hours=1), capacity=2)
        self.assertIsNotNone(adjacent.pk)
        adjacent.capacity = 11
        with self.assertRaises(ValidationError):
            adjacent.save()
        personal = Service.objects.create(name="私教", kind="personal")
        adjacent.service, adjacent.capacity = personal, 2
        with self.assertRaises(ValidationError):
            adjacent.save()

    def test_admin_cannot_bypass_booking_rules(self):
        admin = User.objects.create_superuser(username="root", password="TestPass123!")
        self.client.force_authenticate(user=None)
        self.client.force_login(admin)
        self.assertEqual(self.client.post("/admin/bookings/booking/add/", {}).status_code, 403)
        self.assertEqual(self.client.post(f"/admin/scheduling/session/{self.session.pk}/change/", {"capacity": 0}).status_code, 403)


@override_settings(DEBUG=True)
class AuthAndSeedTests(TestCase):
    def test_login_csrf_logout_and_bad_credentials(self):
        User.objects.create_user(username="member", password="TestPass123!")
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.post("/api/auth/login/", {"username": "member", "password": "TestPass123!"}).status_code, 403)
        token = client.get("/api/auth/csrf/").data["csrfToken"]
        bad = client.post("/api/auth/login/", {"username": "member", "password": "wrong"}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(bad.status_code, 400)
        response = client.post("/api/auth/login/", {"username": "member", "password": "TestPass123!"}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get("/api/auth/me/").data["username"], "member")
        self.assertEqual(client.post("/api/bookings/", {"session_id": 1}).status_code, 403)
        self.assertEqual(client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=response.data["csrfToken"]).status_code, 200)
        self.assertEqual(client.get("/api/auth/me/").status_code, 403)

    def test_seed_is_repeatable_without_resetting_passwords_or_bookings(self):
        call_command("seed_demo", stdout=StringIO())
        member = User.objects.get(username="member")
        member.set_password("Changed123!")
        member.save()
        session_count, booking_count = Session.objects.count(), Booking.objects.count()
        call_command("seed_demo", stdout=StringIO())
        member.refresh_from_db()
        self.assertTrue(member.check_password("Changed123!"))
        self.assertEqual(Session.objects.count(), session_count)
        self.assertEqual(Booking.objects.count(), booking_count)


class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.member, self.trainer, self.room, self.service, self.session = make_fixture()

    def run_parallel(self, jobs):
        barrier = Barrier(len(jobs), timeout=15)

        def worker(job):
            close_old_connections()
            try:
                barrier.wait()
                booking, created = book_session(**job)
                return ("created" if created else "existing", booking.pk)
            except BusinessError as error:
                return (error.get_codes(), None)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return list(pool.map(worker, jobs))

    def test_eight_members_compete_for_two_seats(self):
        users = [User.objects.create_user(username=f"parallel{i}") for i in range(8)]
        results = self.run_parallel([{"member_id": u.pk, "session_id": self.session.pk} for u in users])
        self.assertEqual(sum(code == "created" for code, _ in results), 2, results)
        self.assertEqual(sum(code == "session_full" for code, _ in results), 6, results)
        self.assertEqual(Booking.objects.filter(status="confirmed").count(), 2)

    def test_repeated_concurrent_requests_have_one_booking(self):
        results = self.run_parallel([{"member_id": self.member.pk, "session_id": self.session.pk}] * 6)
        self.assertEqual(sum(code == "created" for code, _ in results), 1, results)
        self.assertEqual(len({pk for _, pk in results}), 1, results)
        self.assertEqual(Booking.objects.count(), 1)

    def test_one_member_cannot_book_two_simultaneous_sessions(self):
        trainer = User.objects.create_user(username="other_coach", role="trainer")
        room = Room.objects.create(name="并发场地", capacity=10)
        other = Session.objects.create(service=self.service, trainer=trainer, room=room, starts_at=self.session.starts_at, ends_at=self.session.ends_at, capacity=2)
        results = self.run_parallel([{"member_id": self.member.pk, "session_id": s.pk} for s in (self.session, other)])
        self.assertEqual(sorted(code for code, _ in results), ["created", "member_time_conflict"])
