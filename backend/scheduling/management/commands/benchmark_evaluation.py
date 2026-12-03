"""Measure E-derived queries with all existing indexes vs two extra candidate indexes.

ABBA order, two warmups, repeated EXPLAIN ANALYZE/BUFFERS, result fingerprints.
Candidate indexes are rolled back; correctness constraints and existing indexes stay.
"""
import csv
import hashlib
import json
import os
import platform
import statistics
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from evaluation.safety import require_evaluation_database

QUERIES = {
    'session_report': """SELECT s.id, s.starts_at, srv.name, r.name,
      count(b.id) FILTER (WHERE b.status='confirmed') AS expected_count,
      count(b.id) FILTER (WHERE b.status='cancelled') AS cancelled_count
      FROM scheduling_session s JOIN scheduling_service srv ON srv.id=s.service_id
      JOIN scheduling_room r ON r.id=s.room_id
      LEFT JOIN bookings_booking b ON b.session_id=s.id
      WHERE s.starts_at >= %s AND s.starts_at < %s
      GROUP BY s.id,s.starts_at,srv.name,r.name ORDER BY s.starts_at,s.id""",
    'empty_sessions': """SELECT s.id,s.starts_at,srv.name,s.status
      FROM scheduling_session s JOIN scheduling_service srv ON srv.id=s.service_id
      WHERE s.starts_at >= %s AND s.starts_at < %s AND NOT EXISTS
      (SELECT 1 FROM bookings_booking b WHERE b.session_id=s.id)
      ORDER BY s.starts_at,s.id""",
}
INDEXES = [
    'CREATE INDEX f_eval_session_start_idx ON scheduling_session (starts_at,id)',
    'CREATE INDEX f_eval_booking_status_idx ON bookings_booking (session_id,status)',
]


class Command(BaseCommand):
    help = 'Run actual read-query experiments; no presumed speedup and no persistent candidate indexes.'

    def add_arguments(self, parser):
        parser.add_argument('--output',required=True)
        parser.add_argument('--repeats',type=int,default=5)

    def handle(self,*args,**options):
        name=require_evaluation_database()
        if options['repeats']<3: raise CommandError('At least three repetitions are required.')
        out=Path(options['output']);out.mkdir(parents=True,exist_ok=True)
        with connection.cursor() as c:
            c.execute('SELECT min(starts_at),max(starts_at) FROM scheduling_session')
            first,last=c.fetchone()
            if first is None: raise CommandError('Seed the experiment database first.')
            # Same deterministic middle-of-horizon 7-day window at every scale.
            start=first+(last-first)/2
            params=(start,start+timedelta(days=7))
            c.execute('SELECT version()');version=c.fetchone()[0]
            c.execute("SELECT name,setting,unit FROM pg_settings WHERE name IN ('shared_buffers','work_mem','max_connections','random_page_cost','effective_cache_size')")
            settings=c.fetchall()
            c.execute("SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY indexname")
            indexes=c.fetchall()
            if any(n.startswith('f_eval_') for n,_ in indexes):
                raise CommandError('Candidate index names already exist; use a clean experiment database.')
            for table in ['accounts_user','scheduling_session','scheduling_service','scheduling_room','bookings_booking']:
                c.execute(f'ANALYZE {table}')
        rows,plans,fingerprints=[],[],{}
        with transaction.atomic():
            with connection.cursor() as c:
                c.execute('SET LOCAL statement_timeout = 30000')
                def measure(variant,batch):
                    for query,sql in QUERIES.items():
                        c.execute(sql,params);result=c.fetchall()
                        digest=hashlib.sha256(repr(result).encode()).hexdigest()
                        if query in fingerprints and fingerprints[query]!=digest:
                            raise CommandError('Result mismatch between index variants.')
                        fingerprints[query]=digest
                        for _ in range(2):
                            c.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+sql,params);c.fetchone()
                        for rep in range(options['repeats']):
                            c.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+sql,params)
                            plan=c.fetchone()[0][0]
                            rows.append({'query':query,'variant':variant,'batch':batch,'repetition':rep+1,
                                'execution_ms':plan['Execution Time'],'planning_ms':plan['Planning Time'],
                                'returned_rows':len(result),'fingerprint':digest})
                            plans.append({'query':query,'variant':variant,'batch':batch,'repetition':rep+1,'plan':plan})
                measure('existing_indexes',1)
                c.execute('SAVEPOINT candidate_indexes')
                for ddl in INDEXES: c.execute(ddl)
                measure('candidate_indexes',2)
                measure('candidate_indexes',3)
                c.execute('ROLLBACK TO SAVEPOINT candidate_indexes')
                measure('existing_indexes',4)
                transaction.set_rollback(True)
        summary=[]
        for query in QUERIES:
            values={v:[r['execution_ms'] for r in rows if r['query']==query and r['variant']==v]
                    for v in ['existing_indexes','candidate_indexes']}
            before,after=[statistics.median(v) for v in values.values()]
            summary.append({'query':query,'existing_median_ms':before,'candidate_median_ms':after,
                            'ratio_existing_over_candidate':before/after if after else None,
                            'min_ms':{v:min(x) for v,x in values.items()},
                            'max_ms':{v:max(x) for v,x in values.items()},'samples_per_variant':len(next(iter(values.values())))})
        metadata={'database':name,'postgresql':version,'python':platform.python_version(),'platform':platform.platform(),
            'logical_cpus':os.cpu_count(),'database_settings':settings,'existing_indexes':indexes,
            'query_window':[v.isoformat() for v in params],'sql':QUERIES,'candidate_ddl':INDEXES,
            'method':'ABBA; 2 warmups per batch; EXPLAIN ANALYZE BUFFERS; execution time excludes DDL',
            'cache':'warm-cache, no cache flush or cold-start claim','repeats_per_batch':options['repeats'],
            'candidate_indexes_persisted':False,'summary':summary}
        (out/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
        (out/'plans.json').write_text(json.dumps(plans,separators=(',',':')),encoding='utf-8')
        with (out/'timings.csv').open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        self.stdout.write(json.dumps(summary))
