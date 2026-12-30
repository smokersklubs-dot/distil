"""Re-use the verified Chromium lifecycle for the entire UI/UX block."""
import hashlib
from pathlib import Path
from distil_engine.core import digest
from scripts import vps_campaign as c

HERE = Path(__file__).parent
UX = 'ui-ux-design-system'
UI = (UX,)
BLOCKS = UI


def roles(block):
    c.require(block == UX, 'Unknown UX block')
    return c.ROLES


def plan(first, second, block):
    c.require(block == UX, 'Unknown UX block')
    fixtures, catalogue, base = c.prepare()
    rows = [f for f in fixtures if f['skill_id'] == UX]
    c.require(len(rows) == 3 and {f['trial'] for f in rows} == {1, 2, 3}
              and all(f.get('executor') == 'browser' for f in rows), 'Bad UX assignment')
    paths = [*HERE.glob('*.py'), HERE.parent / 'recovery' / 'guest.py',
             HERE.parent / 'recovery' / 'profile.py', HERE.parent / 'chrome_vm' / 'transport.py']
    code = digest({str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in paths})
    return rows, catalogue, dict(base, kind='offline-ux-v9', skill=UX,
        primary_run=digest(first), browser_run=digest(second),
        engine_image=first['policy']['engine_image'], tools_image=second['policy']['tools_image'],
        roles=list(roles(block)), target=9, skills=digest(catalogue), method_code=code, cases=digest(rows))


def verify_scope(root, block):
    c.require(block == UX and not root.is_symlink() and (not root.exists() or root.is_dir()), 'Unsafe UX block')
    if root.exists():
        c.require(all(p.name in ('run.json', *roles(block)) and not p.is_symlink()
                      for p in root.iterdir()), 'Unexpected UX role or file')
