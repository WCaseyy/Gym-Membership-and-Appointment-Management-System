"""Explicit red acceptance checks for upstream defects; run separately, never silently skip.

python backend/manage.py test evaluation.contracts
Owners fix the production module; F preserves the reproducer and original evidence.
"""
from django.test import TestCase
from rest_framework.test import APIClient
from evaluation.fixtures import Scenario
from scheduling.services import cancel_session


class ReportingAcceptanceTests(TestCase):
    def setUp(self):
        self.f=Scenario(count=1)
        self.s=self.f.session()
        self.client=APIClient()

    def test_anonymous_cannot_read_operational_reports(self):
        self.assertIn(self.client.get('/api/reports/sessions/').status_code,[401,403])

    def test_member_cannot_read_operational_reports(self):
        self.client.force_login(self.f.members[0])
        self.assertEqual(self.client.get('/api/reports/sessions/').status_code,403)

    def test_cancelled_trainer_session_count_matches_sql_definition(self):
        cancel_session(session_id=self.s.pk,reason='F report oracle')
        self.client.force_login(self.f.admin)
        row=next(r for r in self.client.get('/api/reports/trainers/').json()['results'] if r['trainer_id']==self.f.coach.pk)
        self.assertEqual(row['session_count'],0)

    def test_unrecorded_attendance_has_explicit_count(self):
        self.client.force_login(self.f.admin)
        row=self.client.get('/api/reports/attendance/').json()['results'][0]
        self.assertIn('unrecorded_count',row)

    def test_report_date_filter_excludes_other_dates(self):
        self.client.force_login(self.f.admin)
        response=self.client.get('/api/reports/sessions/?date_from=2000-01-01&date_to=2000-01-02')
        self.assertEqual(response.json()['results'],[])
