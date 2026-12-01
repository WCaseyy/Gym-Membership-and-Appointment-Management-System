from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.services import book_session
from bookings.tests.test_booking import make_fixture
from config.exceptions import BusinessError
from scheduling.models import Session
from memberships.tests.helpers import grant_fixture


class RescheduleTests(TestCase):
    def setUp(self):
        self.member, trainer, room, service, self.source = make_fixture()
        self.target = Session.objects.create(service=service, trainer=trainer, room=room,
            starts_at=self.source.ends_at, ends_at=self.source.ends_at + timedelta(hours=1), capacity=1)
        self.original, _ = book_session(member_id=self.member.pk, session_id=self.source.pk)
        self.url = f"/api/bookings/{self.original.pk}/reschedule/"
        self.client = APIClient()
        self.client.force_authenticate(self.member)

    def move(self):
        return self.client.post(self.url, {"session_id": self.target.pk})

    def assert_original_retained(self):
        self.original.refresh_from_db()
        self.assertEqual(self.original.status, "confirmed")
        self.assertIsNone(self.original.cancelled_at)
        self.assertFalse(Booking.objects.filter(previous=self.original).exists())

    def test_move_and_retry(self):
        response = self.move()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["previous"], self.original.pk)
        self.assertEqual(self.move().status_code, 200)
        self.original.refresh_from_db()
        self.assertEqual(self.original.cancel_reason, "reschedule")
        self.assertEqual(list(Booking.objects.filter(status="confirmed").values_list("session_id", flat=True)), [self.target.pk])

    def test_full_rolls_back(self):
        other = User.objects.create_user(username="other")
        grant_fixture(other, self.target.service)
        book_session(member_id=other.pk, session_id=self.target.pk)
        self.assertEqual(self.move().data["error"]["code"], "session_full")
        self.assert_original_retained()

    def test_conflict_rolls_back(self):
        from scheduling.models import Room
        other_room = Room.objects.create(name="other", capacity=1)
        coach = User.objects.create_user(username="coach2", role="trainer")
        conflict = Session.objects.create(service=self.target.service, trainer=coach, room=other_room,
            starts_at=self.target.starts_at, ends_at=self.target.ends_at, capacity=1)
        book_session(member_id=self.member.pk, session_id=conflict.pk)
        self.assertEqual(self.move().data["error"]["code"], "member_time_conflict")
        self.assert_original_retained()

    def test_owner_required(self):
        self.client.force_authenticate(User.objects.create_user(username="other"))
        self.assertEqual(self.move().status_code, 404)
        self.assert_original_retained()

    def test_booking_policy_rejection_rolls_back(self):
        with patch("bookings.services.book_session", side_effect=BusinessError("ineligible", "权益不足")):
            self.assertEqual(self.move().data["error"]["code"], "ineligible")
        self.assert_original_retained()
