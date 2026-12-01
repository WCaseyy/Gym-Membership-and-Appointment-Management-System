"""Run member F checks against isolated native PostgreSQL databases.

Install backend/requirements.txt first. Connection settings use POSTGRES_* env vars.
No existing database is dropped or truncated. All names must start with gym_f_.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import psycopg
from psycopg import sql

ROOT=Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['smoke','tests','regression','contracts','scale'])
    parser.add_argument('--database',default='gym_f_validation')
    parser.add_argument('--size',type=int,default=1000)
    parser.add_argument('--seed',type=int,default=5003)
    parser.add_argument('--rounds',type=int,default=3)
    parser.add_argument('--output',type=Path,default=ROOT/'validation/member-f')
    args=parser.parse_args()
    if not args.database.startswith('gym_f_') or not args.database.replace('_','').isalnum():
        parser.error('Only simple gym_f_* database names are allowed.')
    if args.rounds<1: parser.error('rounds must be positive')
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'POSTGRES_DB':args.database,'DJANGO_DEBUG':'True','PYTHONIOENCODING':'utf-8',
         'F_RESULTS_DIR':str(output/'http')}
    with psycopg.connect(dbname='postgres',user=env.get('POSTGRES_USER','gym'),
        password=env.get('POSTGRES_PASSWORD','gym-local-only'),host=env.get('POSTGRES_HOST','127.0.0.1'),
        port=env.get('POSTGRES_PORT','55432'),connect_timeout=5,autocommit=True) as conn:
        if args.mode in ('tests','regression','contracts') and conn.execute(
            'SELECT 1 FROM pg_database WHERE datname=%s',('test_'+args.database,)).fetchone():
            raise RuntimeError('Pre-existing test database found; refusing to let Django replace it.')
        exists=conn.execute('SELECT 1 FROM pg_database WHERE datname=%s',(args.database,)).fetchone()
        if not exists: conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(args.database)))
    outcomes=[]
    def run(label,*command,check=True):
        started=time.perf_counter()
        p=subprocess.run([sys.executable,str(ROOT/'backend/manage.py'),*command],cwd=ROOT,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
        (output/(label+'.log')).write_text(p.stdout,encoding='utf-8')
        outcomes.append({'step':label,'exit_code':p.returncode,'elapsed_s':round(time.perf_counter()-started,3)})
        print(label,'exit',p.returncode,flush=True)
        if p.returncode:
            print(p.stdout[-5000:],flush=True)
            if check: raise RuntimeError(label+' failed; see raw log')
        return p.returncode
    code=0
    try:
        run(args.mode+'-migrations','migrate','--noinput')
        if args.mode=='smoke':
            run('system-check','check')
            run('migration-consistency','makemigrations','--check','--dry-run')
            run('seed-demo-first','seed_demo');run('seed-demo-second','seed_demo')
        elif args.mode=='tests':
            run('integration','test','evaluation.tests.test_integration','--noinput','--verbosity','2')
            for i in range(args.rounds):
                env['F_RUN_ID']=f'round-{i+1}'
                run(f'http-round-{i+1}','test','evaluation.tests.test_http_concurrency','--noinput','--verbosity','2')
            run('module-regression','test','bookings.tests','memberships.tests','attendance.tests','scheduling.tests',
                '--noinput','--verbosity','2',check=False)
            if outcomes[-1]['exit_code']: code=1
        elif args.mode=='regression':
            code=run('module-regression','test','bookings.tests','memberships.tests','attendance.tests','scheduling.tests',
                     '--noinput','--verbosity','2',check=False)
        elif args.mode=='contracts':
            code=run('upstream-contracts','test','evaluation.contracts','--noinput','--verbosity','2',check=False)
        else:
            run(f'seed-{args.size}','seed_evaluation','--bookings',str(args.size),'--seed',str(args.seed),
                '--output',str(output/f'scale-{args.size}/seed.json'))
            run(f'benchmark-{args.size}','benchmark_evaluation','--output',str(output/f'scale-{args.size}'))
    except Exception as error:
        code=1
        print(str(error),file=sys.stderr)
    finally:
        (output/f'{args.mode}-{args.database}-status.json').write_text(json.dumps({
            'mode':args.mode,'database':args.database,'exit_code':code,'steps':outcomes},indent=2),encoding='utf-8')
    return code


if __name__=='__main__':
    raise SystemExit(main())
