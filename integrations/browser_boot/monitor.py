"""Private read-only periodic comparison; no inference or repair."""
import argparse
import datetime
import os
from pathlib import Path
import time
from integrations.browser_boot.report import combine
from scripts.vps_campaign import atomic


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    paths=[Path('/'+n) for n in ('primary','browser','retry','targets','wave','video','rates','fields','handover','migration','old-recovery','old-ux','old-v10-recovery','old-v10-ux','recovery','ux')]
    if args.once:
        obj=combine(*paths)
        print([(r,m['verified_records'],m['passed'],m['skills_3_of_3'],m['missing'],len(m['failed'])) for r,m in obj['models'].items()],flush=True)
        return
    deadline=time.monotonic()+72*3600
    while time.monotonic()<deadline:
        try:
            obj=combine(*paths)
            counts={r:{'verified':m['verified_records'],'passed':m['passed'],'skills':m['skills_3_of_3'],'missing':m['missing'],'failed':len(m['failed'])} for r,m in obj['models'].items()}
            atomic(Path('/monitor/comparison.json'),{'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':'complete' if obj['all_automated_checks_passed'] else 'in_progress','counts':counts,'comparison':obj})
            print('WATCH',[(r,m['passed'],m['missing'],m['failed']) for r,m in counts.items()],flush=True)
            if obj['all_automated_checks_passed']:return
        except Exception as exc:
            # Never serialize messages, private paths, or model content.
            print('WATCH_ERROR',type(exc).__name__,flush=True)
            raise SystemExit(2)
        time.sleep(60)


if __name__=='__main__':main()
