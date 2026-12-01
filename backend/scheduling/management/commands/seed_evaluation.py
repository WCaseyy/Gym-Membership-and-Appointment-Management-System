import hashlib
import json
import math
import random
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from attendance.models import Attendance
from bookings.models import Booking
from evaluation.audit import audit
from evaluation.safety import require_evaluation_database
from memberships.models import Membership, MembershipPlan, PlanService
from scheduling.models import Room, Service, Session, TrainerAvailability, TrainerQualification


class Command(BaseCommand):
    help = 'Generate audited synthetic bookings in an EMPTY gym_f_* PostgreSQL database; never deletes data.'

    def add_arguments(self, parser):
        parser.add_argument('--bookings', type=int, default=1000)
        parser.add_argument('--seed', type=int, default=5003)
        parser.add_argument('--output', required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        name = require_evaluation_database()
        n, seed = options['bookings'], options['seed']
        if not 1 <= n <= 1000000:
            raise CommandError('bookings must be 1..1000000')
        if User.objects.exists() or Session.objects.exists():
            raise CommandError('Database is not empty. Use another dedicated database; no implicit reset.')
        rng = random.Random(seed)
        anchor = datetime(2024, 1, 1, 8, tzinfo=dt_timezone.utc)
        total_sessions = math.ceil(n / 10) + math.ceil(math.ceil(n / 10) / 19)
        last_end = anchor + timedelta(days=total_sessions // 16 + 2)
        if last_end >= timezone.now():
            raise CommandError('Historical generator horizon reaches the present; reduce scale or change the explicit anchor.')
        admin = User.objects.create_user(username='f_admin', role='admin', is_staff=True, is_superuser=True)
        coaches = User.objects.bulk_create([User(username=f'f_coach_{i}', role='trainer', password='!') for i in range(4)])
        members = User.objects.bulk_create([User(username=f'f_member_{i:06}', role='member', password='!')
                                           for i in range(max(100, math.ceil(n / 20)))], batch_size=2000)
        rooms = Room.objects.bulk_create([Room(name=f'F Studio {i}', capacity=20) for i in range(4)])
        services = Service.objects.bulk_create([Service(name=f'F Service {i}', kind='group') for i in range(4)])
        TrainerQualification.objects.bulk_create([TrainerQualification(trainer=c, service=s)
                                                   for c in coaches for s in services])
        # All plans and coverage are constructed before issued rights are sealed.
        plan = MembershipPlan.objects.create(name=f'F evaluation {seed}', duration_days=(last_end-anchor).days+60)
        for service in services:
            PlanService.objects.create(plan=plan, service=service)
        Membership.objects.bulk_create([Membership(member=m, plan=plan, starts_at=anchor-timedelta(days=30),
            ends_at=last_end+timedelta(days=30), created_by=admin) for m in members], batch_size=2000)
        MembershipPlan.objects.filter(pk=plan.pk).update(sealed_at=timezone.now())
        sessions = []
        for i in range(total_sessions):
            starts = anchor + timedelta(days=i//16, minutes=(i//4 % 4)*90)
            sessions.append(Session(service=services[i%4], trainer=coaches[i%4], room=rooms[i%4],
                starts_at=starts, ends_at=starts+timedelta(hours=1), capacity=20))
        Session.objects.bulk_create(sessions, batch_size=1000)
        TrainerAvailability.objects.bulk_create([TrainerAvailability(trainer=s.trainer,
            starts_at=s.starts_at, ends_at=s.ends_at) for s in sessions], batch_size=1000)
        records, canonical = [], []
        k = 0
        for i, session in enumerate(sessions):
            if i % 20 == 19:
                continue
            for j in range(10):
                if k >= n:
                    break
                member = members[k % len(members)]
                cancelled = rng.random() < 0.2
                records.append(Booking(member=member, session=session,
                    status='cancelled' if cancelled else 'confirmed',
                    cancelled_at=session.starts_at-timedelta(days=2) if cancelled else None,
                    cancel_reason='member' if cancelled else ''))
                canonical.append((i, k % len(members), cancelled))
                k += 1
        Booking.objects.bulk_create(records, batch_size=2000)
        for booking in records:
            booking.created_at = booking.session.starts_at-timedelta(days=7)
        Booking.objects.bulk_update(records, ['created_at'], batch_size=1000)
        attendance = []
        for booking in records:
            roll = rng.random()
            if booking.status == 'confirmed' and roll < .9:
                status = 'attended' if roll < .75 else 'absent'
                attendance.append(Attendance(booking=booking, status=status, operator_id=booking.session.trainer_id))
                canonical.append(('attendance', booking.pk-records[0].pk, status))
        Attendance.objects.bulk_create(attendance, batch_size=2000)
        checks = audit()
        if any(checks.values()) or len(records) != n:
            raise CommandError(f'Invariant audit failed; entire seed rolled back: {checks}')
        result = {'database': name, 'seed': seed, 'bookings': n, 'members': len(members),
            'sessions': len(sessions), 'attendance': len(attendance), 'anchor': anchor.isoformat(),
            'fingerprint': hashlib.sha256(json.dumps(canonical,separators=(',',':')).encode()).hexdigest(),
            'audit': checks, 'generator': 'member-f-v1', 'synthetic_only': True}
        dest=Path(options['output']); dest.parent.mkdir(parents=True,exist_ok=True)
        # Transaction decorator commits after return; no success file if commit fails is
        # handled by the caller's subsequent audit and process exit status.
        transaction.on_commit(lambda: dest.write_text(json.dumps(result,indent=2),encoding='utf-8'))
        self.stdout.write(json.dumps(result))
