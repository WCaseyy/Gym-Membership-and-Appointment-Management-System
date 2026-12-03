from datetime import time, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from evaluation.fixtures import Scenario
from scheduling.models import RoomHours, Session


class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.f = Scenario(count=1)
        cls.slot = cls.f.session()

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.f.admin)
        day = self.f.start.date().isoformat()
        self.window = {"date_from": day, "date_to": day}

    def room(self, **filters):
        response = self.client.get("/api/reports/rooms/", {**self.window, **filters})
        self.assertEqual(response.status_code, 200)
        return response.json()["results"][0]

    def test_all_reports_require_admin(self):
        for user in (None, self.f.members[0], self.f.coach):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for report in ("sessions", "trainers", "attendance", "rooms", "options"):
                with self.subTest(user=user, report=report):
                    self.assertEqual(self.client.get(f"/api/reports/{report}/", self.window).status_code, 403)

    def test_room_clips_overnight_session_to_window_and_business_hours(self):
        RoomHours.objects.create(room=self.f.room, opens_at=time(8), closes_at=time(18))
        start = self.f.start.replace(hour=23) - timedelta(days=1)
        Session.objects.filter(pk=self.slot.pk).update(starts_at=start, ends_at=self.f.start)
        row = self.room()
        self.assertEqual((row["scheduled_hours"], row["available_hours"], row["utilization"]), (12, 10, 0.4))
        self.assertEqual(self.room(trainer_id=self.f.other_coach.pk)["utilization"], 0)
        self.assertEqual(self.room(service_id=self.f.service.pk + 1)["scheduled_hours"], 0)
        Session.objects.filter(pk=self.slot.pk).update(status="cancelled")
        self.assertEqual(self.room()["scheduled_hours"], 0)

    def test_room_without_opening_hours(self):
        row = self.room()
        self.assertEqual(row["scheduled_hours"], 1)
        self.assertIsNone(row["available_hours"])
        self.assertIsNone(row["utilization"])

    def test_invalid_filters(self):
        for params in ({"date_from": "bad"}, {"trainer_id": 0},
                       {"date_from": "2026-02-02", "date_to": "2026-02-01"}):
            self.assertEqual(self.client.get("/api/reports/sessions/", params).status_code, 400)
        self.assertEqual(self.client.get("/api/reports/rooms/").status_code, 400)

    def test_paginated_details_and_whole_window_totals(self):
        from bookings.models import Booking

        second = self.f.session(offset=2, capacity=5)
        cancelled = self.f.session(offset=4)
        Session.objects.filter(pk=cancelled.pk).update(status="cancelled")
        Booking.objects.create(member=self.f.members[0], session=second)
        self.f.session(offset=48)
        for report in ("sessions", "attendance"):
            url = f"/api/reports/{report}/"
            for page, slot in enumerate((self.slot, second, cancelled), start=1):
                data = self.client.get(url, {**self.window, "page_size": 1, "page": page}).json()
                self.assertEqual((data["count"], data["page"], data["pages"]), (3, page, 3))
                self.assertEqual([r["session_id"] for r in data["results"]], [slot.pk])
                if report == "sessions":
                    self.assertEqual(data["summary"], {"published_count": 2, "capacity": 7, "confirmed_count": 1})
            empty = self.client.get(url, {**self.window, "trainer_id": self.f.other_coach.pk, "page": 9}).json()
            self.assertEqual((empty["page"], empty["results"]), (1, []))
            last = self.client.get(url, {**self.window, "page_size": 1, "page": 99}).json()
            self.assertEqual(last["page"], 3)
            for params in ({"page_size": 101}, {"page": 0}):
                self.assertEqual(self.client.get(url, params).status_code, 400)
