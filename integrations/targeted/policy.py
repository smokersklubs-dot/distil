"""Change only the procedure. Use exactly the same task, schema and scoring code."""
import hashlib
import json
from pathlib import Path

from distil_engine.core import digest
from integrations.recheck.report import SKILL as ANALYTICS, recheck_policy
from integrations.targeted.selection import SKILLS, WAVE, VIDEO
from scripts.vps_campaign import prepare, require
from scripts.vps_model import _unique

HERE = Path(__file__).parent
TEXT = {"title", "description"}
LISTS = {"inputs", "stop_conditions", "steps", "decisions", "pitfalls", "checks"}


HANDOVER = "gouvernance-passation"
MIGRATION = "fiche-03-migration-crm-coolify"
FIELDS = ("fiche-06-presence-entreprise-vague-1", "fiche-10-facon-de-parler-et-echanger")


def method(skill_id, *, fields=False):
    require(not fields or skill_id in FIELDS, "Unexpected field procedure")
    require(skill_id in SKILLS + WAVE + (VIDEO, HANDOVER, MIGRATION) and skill_id != ANALYTICS, "Unscheduled skill")
    path = HERE / ("fields" if fields else "methods") / (skill_id + ".json")
    require(path.is_file() and not path.is_symlink(), "Missing procedure")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    require(isinstance(data, dict) and set(data) == TEXT | LISTS and
            all(isinstance(data[k], str) and data[k].strip() for k in TEXT) and
            all(isinstance(data[k], list) and data[k] and
                all(isinstance(s, str) and s.strip() for s in data[k]) for k in LISTS),
            "Invalid procedure fields")
    return data


def prepare_rates(primary_run):
    """Separate queue for the entire analytics block. Preserve the original cases."""
    from integrations.recheck.worker import cases
    fixtures, skills, _ = prepare()
    batch = cases(fixtures)
    require(len(batch) == 3 and all(f["skill_id"] == ANALYTICS for f in batch), "Bad rate scope")
    code = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("__init__.py", "policy.py", "host.py", "worker.py", "video.py")}
    settings = dict(recheck_policy(primary_run), kind="local-gguf-rate-review-v8",
                    business_revision=8, method_code=digest(code))
    return batch, skills, settings


def prepare_target(primary_run, skill_id, *, fields=False):
    fixtures, original, base = prepare()
    require(skill_id in original and skill_id in SKILLS + WAVE + (VIDEO, HANDOVER, MIGRATION), "Unknown skill")
    chosen = [f for f in fixtures if f["skill_id"] == skill_id]
    require(len(chosen) == 3 and {f["trial"] for f in chosen} == {1, 2, 3} and
            all(f.get("executor") != "browser" for f in chosen), "Invalid skill assignment")
    chosen.sort(key=lambda f: (f["trial"] != 2, f["trial"]))
    replacement = method(skill_id, fields=fields)
    skills = {**original, skill_id: {**original[skill_id], **replacement}}
    source = recheck_policy(primary_run)
    code = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("__init__.py", "policy.py", "host.py", "worker.py")}
    if skill_id in (VIDEO, HANDOVER, MIGRATION) or fields:
        code["video.py"] = hashlib.sha256((HERE / "video.py").read_bytes()).hexdigest()
    policy = dict(base, kind="local-gguf-method-recheck-v1", target=9, skill=skill_id,
                  primary_run=digest(primary_run), skills=digest(skills), method=digest(replacement),
                  transport=source["recheck_code"], method_code=digest(code),
                  tools_image=source["tools_image"], engine_image=source["engine_image"])
    if skill_id == VIDEO:
        policy["wave"] = 3
    if skill_id in WAVE:
        policy["wave"] = 2
        if chosen[0].get("executor") == "backup":
            policy["business_revision"] = 7
    if fields:
        policy["wave"] = 5
    if skill_id == HANDOVER:
        policy["wave"] = 6
    if skill_id == MIGRATION:
        policy["wave"] = 7
    return chosen, skills, policy
