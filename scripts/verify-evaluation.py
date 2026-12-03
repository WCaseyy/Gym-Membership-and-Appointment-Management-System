"""Recheck saved experiments and database safety using POSTGRES_* environment settings."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import psycopg
from psycopg import sql

ROOT=Path(__file__).resolve().parent.parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'validation/member-f')
    p.add_argument('--smoke-database',default='gym_f_smoke')
    p.add_argument('--scale-prefix',default='gym_f_scale_')
    args=p.parse_args()
    if not args.smoke_database.startswith('gym_f_') or not args.scale_prefix.startswith('gym_f_'):
        p.error('Use dedicated gym_f_* database names.')
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    conn_args={'host':os.environ.get('POSTGRES_HOST','127.0.0.1'),
        'port':os.environ.get('POSTGRES_PORT','55432'),'user':os.environ.get('POSTGRES_USER','gym'),
        'password':os.environ.get('POSTGRES_PASSWORD','gym-local-only'),'connect_timeout':5}
    tables=['bookings_booking','scheduling_session','memberships_membership','attendance_attendance']
    def counts(db,chosen=tables):
        with psycopg.connect(dbname=db,**conn_args) as c:
            return {t:c.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(t))).fetchone()[0]
                    for t in chosen}
    results=[]
    for n in [1000,10000,100000]:
        db=args.scale_prefix+str(n)
        observed=counts(db)
        with psycopg.connect(dbname=db,**conn_args) as c:
            indexes=c.execute("SELECT indexname FROM pg_indexes WHERE indexname LIKE 'f_eval_%'").fetchall()
        assert observed['bookings_booking']==n and not indexes
        seed=json.loads((out/f'scale-{n}/seed.json').read_text())
        assert not any(seed['audit'].values())
        results.append({'database':db,'counts':observed,'candidate_indexes_remaining':indexes})
    (out/'post-run-verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    before=counts(args.smoke_database,['accounts_user',*tables])
    checks=[]
    refused_output=out/'refused-seed-must-not-exist.json'
    if refused_output.exists(): raise RuntimeError('Refusal output path already exists; inspect it first.')
    for label,db in [('nonempty',args.smoke_database),('not_experiment','gym')]:
        env={**os.environ,'POSTGRES_DB':db,'DJANGO_DEBUG':'True'}
        r=subprocess.run([sys.executable,str(ROOT/'backend/manage.py'),'seed_evaluation','--bookings','1000',
            '--output',str(refused_output)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            encoding='utf-8',errors='replace')
        (out/f'safety-{label}.log').write_text(r.stdout,encoding='utf-8')
        assert r.returncode!=0
        checks.append({'case':label,'exit_code':r.returncode,'refused':True})
    after=counts(args.smoke_database,['accounts_user',*tables])
    assert before==after and not refused_output.exists()
    (out/'safety.json').write_text(json.dumps({'checks':checks,'before':before,'after':after,
        'unchanged':True},indent=2),encoding='utf-8')
    a=json.loads((out/'scale-1000/seed.json').read_text())
    b=json.loads((out/'repeat-1000/scale-1000/seed.json').read_text())
    assert a['fingerprint']==b['fingerprint']
    (out/'reproducibility.json').write_text(json.dumps({'same_seed':a['seed'],'same_size':a['bookings'],
        'fingerprint_match':True,'fingerprint':a['fingerprint'],'databases':[a['database'],b['database']]},indent=2),encoding='utf-8')
    print('Scale counts, invariant evidence, index rollback, safe refusal and deterministic fingerprints verified.')


if __name__=='__main__':
    main()
