from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase, tag
from rest_framework.test import APIClient
from bookings.models import Booking
from bookings.services import book_session
from memberships.services import revoke_membership
from scheduling.services import cancel_session
from evaluation.fixtures import Scenario


@tag('member_f')
class CrossModuleTests(TestCase):
    def setUp(self):
        self.f=Scenario(count=5)
        self.session=self.f.session(capacity=5)
        self.client=APIClient()
        self.client.force_authenticate(self.f.members[0])

    def test_grant_then_book_and_owner_permissions(self):
        denied=self.client.post('/api/bookings/',{'session_id':self.session.pk},format='json')
        self.assertEqual(denied.status_code,409)
        self.f.grant(self.f.members[0])
        response=self.client.post('/api/bookings/',{'session_id':self.session.pk},format='json')
        self.assertEqual(response.status_code,201)
        self.client.force_authenticate(self.f.members[1])
        self.assertEqual(self.client.get('/api/bookings/').data['count'],0)
        self.assertEqual(self.client.post(f"/api/bookings/{response.data['id']}/cancel/").status_code,404)
        self.assertEqual(self.client.post('/api/memberships/',{}).status_code,405)

    def test_expired_rights_and_failed_reschedule_roll_back(self):
        self.f.grant(self.f.members[0])
        source,_=book_session(member_id=self.f.members[0].pk,session_id=self.session.pk)
        target=self.f.session(offset=2)
        other=self.f.members[1]
        self.f.grant(other)
        book_session(member_id=other.pk,session_id=target.pk)
        self.f.grant(self.f.members[2])
        book_session(member_id=self.f.members[2].pk,session_id=target.pk)
        response=self.client.post(f'/api/bookings/{source.pk}/reschedule/',{'session_id':target.pk},format='json')
        self.assertEqual(response.status_code,409)
        source.refresh_from_db()
        self.assertEqual(source.status,'confirmed')
        self.assertFalse(Booking.objects.filter(previous=source).exists())
        # A separate member holds a genuinely expired interval; no service mocks.
        self.f.grant(self.f.members[3],starts=self.session.starts_at-timedelta(days=370))
        self.client.force_authenticate(self.f.members[3])
        self.assertEqual(self.client.post('/api/bookings/',{'session_id':target.pk}).status_code,409)

    def test_ineligible_reschedule_and_expired_cancellation(self):
        membership=self.f.grant(self.f.members[0])
        source,_=book_session(member_id=self.f.members[0].pk,session_id=self.session.pk)
        target=self.f.session(offset=2)
        revoke_membership(actor=self.f.admin,membership_id=membership.pk,reason='test revocation')
        self.assertEqual(self.client.post(f'/api/bookings/{source.pk}/reschedule/',{'session_id':target.pk}).status_code,409)
        source.refresh_from_db();self.assertEqual(source.status,'confirmed')
        self.assertEqual(self.client.post(f'/api/bookings/{source.pk}/cancel/').status_code,200)

    def test_course_cancellation_reaches_booking_and_report(self):
        self.f.grant(self.f.members[0])
        booking,_=book_session(member_id=self.f.members[0].pk,session_id=self.session.pk)
        cancel_session(session_id=self.session.pk,reason='F integration')
        booking.refresh_from_db();self.assertEqual(booking.cancel_reason,'session')
        self.assertEqual(self.client.get('/api/reports/sessions/').status_code, 403)
        self.client.force_authenticate(None)
        self.client.force_login(self.f.admin)
        rows=self.client.get('/api/reports/sessions/').json()['results']
        row=next(r for r in rows if r['session_id']==self.session.pk)
        self.assertEqual((row['expected_count'],row['cancelled_count'],row['fill_rate']),(0,1,None))

    def test_attendance_pipeline_manual_oracle_and_coach_permission(self):
        past=self.f.session(offset=0,capacity=5,past=True)
        bookings=[]
        for member in self.f.members:
            self.f.grant(member)
            with patch('bookings.services.timezone.now',return_value=past.starts_at-timedelta(hours=1)):
                bookings.append(book_session(member_id=member.pk,session_id=past.pk)[0])
        self.client.force_authenticate(self.f.other_coach)
        url=f'/api/attendance/sessions/{past.pk}/attendance/'
        self.assertEqual(self.client.post(url,{'booking_id':bookings[0].pk,'status':'attended'}).status_code,403)
        self.client.force_authenticate(self.f.coach)
        for booking,status in zip(bookings[:3],['attended','attended','absent']):
            self.assertIn(self.client.post(url,{'booking_id':booking.pk,'status':status}).status_code,[200,201])
        self.assertEqual(self.client.post(url,{'booking_id':bookings[0].pk,'status':'attended'}).status_code,200)
        # Two unrecorded bookings remain unrecorded, never implicitly absent.
        self.client.force_authenticate(None);self.client.force_login(self.f.admin)
        row=next(r for r in self.client.get('/api/reports/attendance/').json()['results'] if r['session_id']==past.pk)
        self.assertEqual((row['attended_count'],row['absent_count'],row['recorded_count']),(2,1,3))
        self.assertEqual(row['unrecorded_count'], 2)
        self.assertAlmostEqual(row['attendance_rate'],round(2/3,4))
        workload=self.client.get('/api/reports/trainers/').json()['results'][0]
        self.assertEqual(workload['planned_hours'],2.0)
