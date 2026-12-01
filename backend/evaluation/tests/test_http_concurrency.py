"""Real sockets, login/CSRF and independent DB connections; not APIClient threads."""
import concurrent.futures
import http.cookiejar
import json
import os
from pathlib import Path
from threading import Barrier
from time import perf_counter
import urllib.error
import urllib.parse
import urllib.request

from django.core.cache import cache
from django.test import LiveServerTestCase, override_settings, tag
from django.utils import timezone
from bookings.models import Booking
from bookings.services import book_session
from evaluation.fixtures import PASSWORD, Scenario
from scheduling.models import Session


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpSession:
    def __init__(self, base, username):
        self.base=base
        self.opener=urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),NoRedirect())
        csrf=self.request('GET','/api/auth/csrf/')['body']['csrfToken']
        login=self.request('POST','/api/auth/login/',{'username':username,'password':PASSWORD},token=csrf)
        if login['status'] != 200:
            raise AssertionError(f'HTTP login failed: {login["status"]}')
        self.token=login['body']['csrfToken']

    def request(self, method, path, data=None, *, token=None, form=False):
        headers={'Referer':self.base+'/','X-CSRFToken':token or getattr(self,'token','')}
        payload=None
        if data is not None:
            payload=(urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
            headers['Content-Type']='application/x-www-form-urlencoded' if form else 'application/json'
        req=urllib.request.Request(self.base+path,data=payload,method=method,headers=headers)
        start=perf_counter()
        try:
            response=self.opener.open(req,timeout=25)
        except urllib.error.HTTPError as error:
            response=error
        with response:
            raw=response.read().decode('utf-8',errors='replace')
            try: body=json.loads(raw)
            except ValueError: body={'html_excerpt':raw[:300]}
            return {'method':method,'path':path,'status':response.code,'body':body,
                    'elapsed_ms':round((perf_counter()-start)*1000,3)}


@tag('member_f','http_concurrency')
@override_settings(SESSION_COOKIE_SECURE=False,CSRF_COOKIE_SECURE=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class HttpConcurrencyTests(LiveServerTestCase):
    def setUp(self):
        cache.clear()
        self.f=Scenario()
        for member in self.f.members:
            self.f.grant(member)

    def login(self, user):
        return HttpSession(self.live_server_url,user.username)

    def race(self, jobs, sessions):
        barrier=Barrier(len(jobs))
        def worker(job):
            client,path,data,form=job
            barrier.wait(timeout=15)
            return client.request('POST',path,data,form=form)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            responses=list(pool.map(worker,jobs))
        snapshot={'sessions':list(Session.objects.filter(pk__in=[s.pk for s in sessions])
            .values('id','status','capacity')),'bookings':list(Booking.objects
            .filter(session__in=sessions).order_by('pk').values('id','member_id','session_id','status','previous_id','cancel_reason'))}
        dest=os.environ.get('F_RESULTS_DIR')
        if dest:
            folder=Path(dest);folder.mkdir(parents=True,exist_ok=True)
            name=f'{os.environ.get("F_RUN_ID","run")}-{self._testMethodName}.json'
            (folder/name).write_text(json.dumps({'test':self._testMethodName,'transport':'real HTTP',
                'responses':responses,'final_database':snapshot},indent=2),encoding='utf-8')
        self.assertTrue(all(r['status']<500 for r in responses),responses)
        for s in sessions:
            s.refresh_from_db()
            active=Booking.objects.filter(session=s,status='confirmed').count()
            self.assertLessEqual(active,s.capacity)
            if s.status=='cancelled': self.assertEqual(active,0)
        return responses

    def test_last_seat(self):
        session=self.f.session(capacity=1)
        clients=[self.login(m) for m in self.f.members]
        results=self.race([(c,'/api/bookings/',{'session_id':session.pk},False) for c in clients],[session])
        self.assertEqual(sorted(r['status'] for r in results),[201]+[409]*7)
        self.assertTrue(all(r['body'].get('error',{}).get('code')=='session_full'
                            for r in results if r['status']==409))
        self.assertEqual(Booking.objects.filter(session=session,status='confirmed').count(),1)

    def test_same_member_duplicate(self):
        session=self.f.session()
        clients=[self.login(self.f.members[0]) for _ in range(6)]
        results=self.race([(c,'/api/bookings/',{'session_id':session.pk},False) for c in clients],[session])
        self.assertEqual(sorted(r['status'] for r in results),[200]*5+[201])
        self.assertEqual(len({r['body']['id'] for r in results}),1)
        self.assertEqual(Booking.objects.filter(session=session,status='confirmed').count(),1)

    def test_cancel_vs_booking(self):
        session=self.f.session(capacity=1)
        original,_=book_session(member_id=self.f.members[0].pk,session_id=session.pk)
        a,b=[self.login(m) for m in self.f.members[:2]]
        results=self.race([(a,f'/api/bookings/{original.pk}/cancel/',{},False),
                          (b,'/api/bookings/',{'session_id':session.pk},False)],[session])
        self.assertEqual(results[0]['status'],200)
        self.assertIn(results[1]['status'],[201,409])
        original.refresh_from_db();self.assertEqual(original.status,'cancelled')
        if results[1]['status']==409:
            self.assertEqual(b.request('POST','/api/bookings/',{'session_id':session.pk})['status'],201)

    def test_reschedule_vs_booking(self):
        source=self.f.session(capacity=1)
        target=self.f.session(offset=2,capacity=1)
        original,_=book_session(member_id=self.f.members[0].pk,session_id=source.pk)
        a,b=[self.login(m) for m in self.f.members[:2]]
        results=self.race([(a,f'/api/bookings/{original.pk}/reschedule/',{'session_id':target.pk},False),
                          (b,'/api/bookings/',{'session_id':target.pk},False)],[source,target])
        self.assertEqual(sorted(r['status'] for r in results),[201,409])
        original.refresh_from_db()
        self.assertEqual(original.status,'cancelled' if results[0]['status']==201 else 'confirmed')
        self.assertEqual(Booking.objects.filter(previous=original).count(),int(results[0]['status']==201))

    def test_course_cancel_vs_booking(self):
        session=self.f.session(capacity=1)
        member=self.login(self.f.members[0]);admin=self.login(self.f.admin)
        results=self.race([(admin,f'/admin/scheduling/session/{session.pk}/cancel/',{'reason':'F HTTP race'},True),
                          (member,'/api/bookings/',{'session_id':session.pk},False)],[session])
        self.assertEqual(results[0]['status'],302)
        self.assertIn(results[1]['status'],[201,409])
        session.refresh_from_db();self.assertEqual(session.status,'cancelled')
        self.assertFalse(Booking.objects.filter(session=session,status='confirmed').exists())

    def test_capacity_reduction_vs_booking(self):
        session=self.f.session(capacity=2)
        book_session(member_id=self.f.members[0].pk,session_id=session.pk)
        member=self.login(self.f.members[1]);admin=self.login(self.f.admin)
        start,end=timezone.localtime(session.starts_at),timezone.localtime(session.ends_at)
        data={'service':session.service_id,'trainer':session.trainer_id,'room':session.room_id,'capacity':1,
              'starts_at_0':start.strftime('%Y-%m-%d'),'starts_at_1':start.strftime('%H:%M:%S'),
              'ends_at_0':end.strftime('%Y-%m-%d'),'ends_at_1':end.strftime('%H:%M:%S'),'_save':'Save'}
        results=self.race([(admin,f'/admin/scheduling/session/{session.pk}/change/',data,True),
                          (member,'/api/bookings/',{'session_id':session.pk},False)],[session])
        self.assertIn(results[0]['status'],[200,302])
        self.assertIn(results[1]['status'],[201,409])
        session.refresh_from_db()
        count=Booking.objects.filter(session=session,status='confirmed').count()
        self.assertIn((session.capacity,count),[(1,1),(2,2)])
        self.assertEqual(results[0]['status'],302 if session.capacity==1 else 200)
