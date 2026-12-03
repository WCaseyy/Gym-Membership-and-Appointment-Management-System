from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as dt_timezone
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction, close_old_connections, connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.services import book_session, cancel_booking
from config.exceptions import BusinessError
from memberships.models import Membership, MembershipPlan, PlanService
from memberships.services import (check_membership_eligibility, grant_membership,
                                  renew_membership, revoke_membership)
from scheduling.models import Service, Session, Room


class MembershipTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='admin', role='admin', is_staff=True)
        self.member = User.objects.create_user(username='member')
        self.other = User.objects.create_user(username='other')
        self.trainer = User.objects.create_user(username='coach', role='trainer', is_staff=True)
        self.service = Service.objects.create(name='Yoga', kind='group')
        self.other_service = Service.objects.create(name='PT', kind='personal')
        self.plan = MembershipPlan.objects.create(name='Yoga v1', duration_days=30)
        PlanService.objects.create(plan=self.plan, service=self.service)
        self.start = timezone.now() + timedelta(days=2)
        self.end = self.start + timedelta(hours=1)
        self.session = Session.objects.create(service=self.service, trainer=self.trainer,
            room=Room.objects.create(name='A', capacity=10), starts_at=self.start, ends_at=self.end, capacity=10)
        self.client = APIClient()
        self.client.force_authenticate(self.member)

    def grant(self, starts_at=None, member=None, plan=None):
        return grant_membership(actor=self.admin, member_id=(member or self.member).pk,
            plan_id=(plan or self.plan).pk, starts_at=starts_at or self.start)

    def check(self, **kwargs):
        return check_membership_eligibility(**dict(member_id=self.member.pk,
            service_id=self.service.pk, starts_at=self.start, ends_at=self.end, **kwargs))

    def test_no_qualification_denied_by_real_booking_api(self):
        r = self.client.post('/api/bookings/', {'session_id': self.session.pk})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data['error']['code'], 'membership_required')
        self.assertFalse(Booking.objects.exists())

    def test_exact_start_and_exact_expiry_cover_whole_class(self):
        membership = self.grant()
        self.assertTrue(self.check().allowed)
        r = check_membership_eligibility(member_id=self.member.pk, service_id=self.service.pk,
            starts_at=membership.ends_at - timedelta(hours=1), ends_at=membership.ends_at)
        self.assertTrue(r.allowed)
        r = check_membership_eligibility(member_id=self.member.pk, service_id=self.service.pk,
            starts_at=membership.ends_at, ends_at=membership.ends_at + timedelta(hours=1))
        self.assertEqual(r.code, 'membership_time_not_covered')

    def test_future_qualification_allowed_for_future_class(self):
        membership = self.grant()
        self.assertEqual(membership.effective_status, 'future')
        self.assertEqual(self.client.post('/api/bookings/', {'session_id': self.session.pk}).status_code, 201)

    def test_only_partial_class_coverage_rejected(self):
        self.grant(starts_at=self.start - timedelta(days=30) + timedelta(minutes=30))
        self.assertEqual(self.check().code, 'membership_time_not_covered')

    def test_expired_and_not_yet_started_intervals_rejected(self):
        self.grant(starts_at=self.start - timedelta(days=31))
        self.grant(starts_at=self.start + timedelta(minutes=1))
        self.assertEqual(self.check().code, 'membership_time_not_covered')

    def test_current_card_does_not_cover_later_class(self):
        m = self.grant(starts_at=timezone.now() - timedelta(days=29))
        self.assertEqual(m.effective_status, 'current')
        self.assertEqual(self.check().code, 'membership_time_not_covered')

    def test_separate_records_cannot_be_stitched(self):
        self.grant(starts_at=self.start - timedelta(days=30) + timedelta(minutes=30))
        self.grant(starts_at=self.start + timedelta(minutes=30))
        self.assertFalse(self.check().allowed)

    def test_wrong_service_rejected(self):
        self.grant()
        r = check_membership_eligibility(member_id=self.member.pk, service_id=self.other_service.pk,
            starts_at=self.start, ends_at=self.end)
        self.assertEqual(r.code, 'membership_service_not_included')

    def test_invalid_time_and_non_member_rejected(self):
        r = check_membership_eligibility(member_id=self.member.pk, service_id=self.service.pk,
            starts_at=datetime(2026, 1, 1), ends_at=datetime(2026, 1, 2))
        self.assertEqual(r.code, 'invalid_membership_time')
        r = check_membership_eligibility(member_id=self.trainer.pk, service_id=self.service.pk,
            starts_at=self.start, ends_at=self.end)
        self.assertEqual(r.code, 'member_required')

    def test_equivalent_utc_time_is_accepted(self):
        self.grant()
        r = check_membership_eligibility(member_id=self.member.pk, service_id=self.service.pk,
            starts_at=self.start.astimezone(dt_timezone.utc), ends_at=self.end.astimezone(dt_timezone.utc))
        self.assertTrue(r.allowed)

    def test_revocation_preserves_booking_and_allows_cancellation(self):
        m = self.grant()
        booking, _ = book_session(member_id=self.member.pk, session_id=self.session.pk)
        revoke_membership(actor=self.admin, membership_id=m.pk, reason='取消资格')
        self.assertEqual(self.check().code, 'membership_required')
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'confirmed')
        # Repeated successful request returns the original reservation, no new booking.
        self.assertFalse(book_session(member_id=self.member.pk, session_id=self.session.pk)[1])
        cancel_booking(member_id=self.member.pk, booking_id=booking.pk)
        self.assertEqual(self.client.post('/api/bookings/', {'session_id': self.session.pk}).status_code, 409)
        m.refresh_from_db()
        first = m.revoked_at
        revoke_membership(actor=self.admin, membership_id=m.pk, reason='重复请求')
        m.refresh_from_db()
        self.assertEqual(m.revoked_at, first)
        self.assertEqual(m.revocation_reason, '取消资格')

    def test_expiration_does_not_prevent_cancellation(self):
        self.grant()
        booking, _ = book_session(member_id=self.member.pk, session_id=self.session.pk)
        Membership.objects.filter(member=self.member).update(starts_at=self.start - timedelta(days=40), ends_at=self.start - timedelta(days=10))
        self.assertEqual(cancel_booking(member_id=self.member.pk, booking_id=booking.pk).status, 'cancelled')

    def test_renewal_retains_history_and_is_idempotent(self):
        old = self.grant(starts_at=self.start - timedelta(days=30))
        self.assertFalse(self.check().allowed)
        renewed = renew_membership(actor=self.admin, membership_id=old.pk)
        self.assertEqual(renewed.starts_at, old.ends_at)
        self.assertEqual(renewed.renewed_from_id, old.pk)
        self.assertTrue(self.check().allowed)
        self.assertEqual(renew_membership(actor=self.admin, membership_id=old.pk).pk, renewed.pk)
        self.assertEqual(Membership.objects.count(), 2)
        old.refresh_from_db()
        self.assertEqual(old.ends_at, self.start)

    def test_expired_renewal_starts_now_and_revoked_renewal_rejected(self):
        old = self.grant(starts_at=self.start - timedelta(days=60))
        now = timezone.now()
        with patch('memberships.services.timezone.now', return_value=now):
            self.assertEqual(renew_membership(actor=self.admin, membership_id=old.pk).starts_at, now)
        m = self.grant()
        revoke_membership(actor=self.admin, membership_id=m.pk, reason='撤销')
        with self.assertRaises(BusinessError):
            renew_membership(actor=self.admin, membership_id=m.pk)

    def test_disabled_plan_blocks_issuance_not_existing_rights(self):
        self.grant()
        self.plan.refresh_from_db()
        self.plan.is_active = False
        self.plan.save()
        self.assertTrue(self.check().allowed)
        with self.assertRaises(BusinessError):
            self.grant(member=self.other)

    def test_issued_plan_and_service_changes_blocked(self):
        self.grant()
        self.plan.refresh_from_db()
        self.plan.duration_days = 99
        with self.assertRaises(ValidationError):
            self.plan.save()
        for operation in (
            lambda: self.plan.services.add(self.other_service),
            lambda: self.plan.services.clear(),
            lambda: self.plan.service_links.all().delete(),
            lambda: PlanService.objects.create(plan=self.plan, service=self.other_service),
        ):
            with self.assertRaises(ValidationError), transaction.atomic():
                operation()
        self.assertTrue(self.check().allowed)

    def test_new_plan_version_does_not_change_old_rights(self):
        m = self.grant()
        plan = MembershipPlan.objects.create(name='Yoga v2', duration_days=60)
        PlanService.objects.create(plan=plan, service=self.other_service)
        self.grant(member=self.other, plan=plan)
        m.refresh_from_db()
        self.assertEqual(m.plan_id, self.plan.pk)
        self.assertTrue(self.check().allowed)

    def test_api_only_returns_owner_even_with_query_parameter(self):
        own = self.grant()
        self.grant(member=self.other)
        r = self.client.get(f'/api/memberships/?member_id={self.other.pk}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual([m['id'] for m in r.data['results']], [own.pk])
        self.assertEqual(r.data['results'][0]['plan']['services'][0]['name'], 'Yoga')
        self.assertEqual(self.client.post('/api/memberships/', {'member_id': self.member.pk}).status_code, 405)

    def test_api_anonymous_trainer_and_detail_permissions(self):
        self.assertEqual(APIClient().get('/api/memberships/').status_code, 403)
        self.client.force_authenticate(self.trainer)
        self.assertEqual(self.client.get('/api/memberships/').status_code, 403)
        self.assertEqual(self.client.get('/api/memberships/999/').status_code, 404)

    def test_api_effective_states(self):
        self.grant(starts_at=timezone.now() - timedelta(days=40))
        self.grant(starts_at=timezone.now() - timedelta(days=1))
        self.grant()
        m = self.grant()
        revoke_membership(actor=self.admin, membership_id=m.pk, reason='示例')
        states = {r['effective_status'] for r in self.client.get('/api/memberships/').data['results']}
        self.assertEqual(states, {'current', 'future', 'expired', 'revoked'})

    def test_service_permissions_and_invalid_grants(self):
        for actor in (self.member, self.trainer):
            with self.assertRaises(BusinessError):
                grant_membership(actor=actor, member_id=self.member.pk, plan_id=self.plan.pk, starts_at=self.start)
        empty = MembershipPlan.objects.create(name='empty', duration_days=1)
        with self.assertRaises(BusinessError):
            self.grant(plan=empty)
        with self.assertRaises(BusinessError):
            self.grant(member=self.trainer)
        with self.assertRaises(BusinessError):
            self.grant(starts_at=datetime(2026, 1, 1))
        self.assertFalse(Membership.objects.exists())

    def test_database_constraints_and_history_editing(self):
        m = self.grant()
        m.ends_at += timedelta(days=1)
        with self.assertRaises(ValidationError):
            m.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.filter(pk=m.pk).update(ends_at=m.starts_at)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.filter(pk=m.pk).update(status='revoked')

    def test_admin_can_issue_renew_revoke_but_trainer_cannot(self):
        client = APIClient()
        client.force_login(self.admin)
        start = timezone.localtime(self.start)
        r = client.post('/admin/memberships/membership/add/', {
            'member': self.member.pk, 'plan': self.plan.pk,
            'starts_at_0': start.strftime('%Y-%m-%d'), 'starts_at_1': start.strftime('%H:%M:%S'), '_save': '保存'})
        self.assertEqual(r.status_code, 302, getattr(r, 'context', None))
        m = Membership.objects.get(member=self.member)
        self.assertEqual(m.created_by, self.admin)
        r = client.post('/admin/memberships/membership/', {'action': 'renew_selected', '_selected_action': [m.pk]})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Membership.objects.count(), 2)
        r = client.post(f'/admin/memberships/membership/{m.pk}/change/', {'_revoke': '撤销', 'reason': '测试撤销'})
        self.assertEqual(r.status_code, 302)
        m.refresh_from_db()
        self.assertEqual(m.status, 'revoked')
        client.force_login(self.trainer)
        self.assertEqual(client.get('/admin/memberships/membership/').status_code, 403)
        self.assertEqual(client.post('/admin/memberships/membership/add/', {}).status_code, 403)


class MembershipConcurrencyTests(TransactionTestCase):
    def test_booking_racing_revocation_follows_member_lock(self):
        from bookings.tests.test_booking import make_fixture
        member, _, _, _, session = make_fixture()
        membership = Membership.objects.get(member=member)
        actor = membership.created_by
        barrier = Barrier(2, timeout=15)
        def worker(kind):
            close_old_connections()
            try:
                barrier.wait()
                if kind == 'revoke':
                    revoke_membership(actor=actor, membership_id=membership.pk, reason='并发撤销')
                    return 'revoked'
                try:
                    book_session(member_id=member.pk, session_id=session.pk)
                    return 'booked'
                except BusinessError as e:
                    return e.get_codes()
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, ['book', 'revoke']))
        self.assertEqual(results[1], 'revoked')
        self.assertIn(results[0], ('booked', 'membership_required'))
        self.assertEqual(Booking.objects.count(), int(results[0] == 'booked'))
        self.assertEqual(Membership.objects.get(pk=membership.pk).status, 'revoked')
