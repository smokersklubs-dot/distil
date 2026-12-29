"""Fixed allocation. An existing verdict may never become a 'missing' trial."""
import hashlib
import json
from pathlib import Path

from distil_engine.core import digest
from integrations.targeted import policy as prior
from scripts import vps_campaign as c

HERE = Path(__file__).parent
SEO = "seo-audit-et-optimisation"
UI = ("fiche-05-hard-test",)
EXTRA = prior.SKILLS + tuple(s for s in prior.WAVE if s not in prior.FIELDS)
RESIDUAL = "primary-missing"
BLOCKS = (SEO, *UI, RESIDUAL, *EXTRA)
HISTORICAL = prior.SKILLS + prior.WAVE + (prior.VIDEO, prior.MIGRATION, prior.HANDOVER, prior.ANALYTICS)


def roles(block):
    c.require(block in BLOCKS, "Unknown recovery block")
    return c.ROLES if block in (SEO, *UI) else ("muse",)


def partition(fixtures, block):
    if block == RESIDUAL:
        rows = [f for f in fixtures if f.get("executor") != "browser" and f["skill_id"] not in (*HISTORICAL, SEO)]
        c.require(len(rows) == 48 and all(f.get("executor") != "browser" for f in rows),
                  "Unexpected residual scope")
    else:
        rows = [f for f in fixtures if f["skill_id"] == block]
        c.require(len(rows) == 3 and {f["trial"] for f in rows} == {1, 2, 3} and
                  all((f.get("executor") == "browser") == (block in UI) for f in rows), "Bad assignment")
        if block in EXTRA:
            rows.sort(key=lambda f: (f["trial"] != 2, f["trial"]))
    return rows


def plan(first, second, block):
    fixtures, catalogue, base = c.prepare()
    rows = partition(fixtures, block)
    tools = first["policy"]["tools_image"]
    if block in UI:
        tools = second["policy"]["tools_image"]
    if block == SEO:
        method = json.loads((HERE / "seo.json").read_text(), object_pairs_hook=prior._unique)
        c.require(set(method) == prior.TEXT | prior.LISTS, "Incomplete SEO procedure")
        catalogue[SEO] = {**catalogue[SEO], **method}
    if block in EXTRA:
        selected, catalogue, ref = prior.prepare_target(first, block)
        c.require(selected == rows, "Changed missing cases")
        base["business_revision"] = ref["business_revision"]
    files = [*HERE.glob("*.py"), HERE / "seo.json", HERE.parent / "chrome_vm" / "transport.py"]
    code = digest({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    policy = dict(base, kind="offline-recovery-v8", skill=block,
                  primary_run=digest(first), browser_run=digest(second),
                  engine_image=first["policy"]["engine_image"], tools_image=tools,
                  roles=list(roles(block)), target=len(rows)*len(roles(block)),
                  skills=digest(catalogue), method_code=code, cases=digest(rows))
    return rows, catalogue, policy


def check_absent(root, batch):
    parent = root / "muse"
    c.require(not root.is_symlink() and not parent.is_symlink() and not any(parent.glob(".work-*")),
              "Unfinished original trial")
    for f in batch:
        p = parent / c.slot(f)
        c.require(not p.exists() and not p.is_symlink(), "Existing Muse evidence")


def verify_scope(root, block):
    c.require(not root.is_symlink() and (not root.exists() or root.is_dir()), "Unsafe block")
    if root.exists():
        c.require(all(p.name in ("run.json", *roles(block)) and not p.is_symlink()
                      for p in root.iterdir()), "Unexpected recovery role or file")
