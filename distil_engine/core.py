"""Persistent registry; no execution of contributed instructions or code."""
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

class DistilError(ValueError):
    pass

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

PATTERNS = {
    "private_key": r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
    "token": r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b",
    "credential_assignment": r"""(?i)\b(?:password|passwd|api[_-]?key|access[_-]?token|secret)\s*[:=]\s*['"]?[A-Za-z0-9_+/=-]{12,}""",
    "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    "private_address": r"(?<![\d.])(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(?![\d.])",
    "phone_fr": r"(?<![\w\d])(?:\+33[ .-]?[1-9]|0[1-9])(?:[ .-]?\d{2}){4}(?![\w\d])",
    "iban_like": r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}(?![A-Z0-9])",
    "admin_url": r"(?i)https?://[^\s/]+/(?:wp-admin|admin|administrator)(?:[/\s?#]|(?=[\x22\x27])|$)",
    "private_host": r"(?i)\b[a-z0-9][a-z0-9.-]*\.(?:internal|local|lan)\b",
}
def scan(text):
    """Heuristic detector, never a proof of anonymization. No matched values returned."""
    return sorted(name for name, pattern in PATTERNS.items() if re.search(pattern, text))

def check_text(text, limit=120_000):
    if not isinstance(text, str) or not text.strip() or len(text) > limit:
        raise DistilError("Missing or oversized text")
    hits = scan(text)
    if hits:
        raise DistilError("Potential sensitive data: " + ", ".join(hits))
    return text.strip()

def tokens(text):
    return set(re.findall(r"[^\W_]{3,}", text.casefold(), re.UNICODE))

def validate_skill(data):
    fields = {"id", "title", "description", "steps", "checks", "source", "scope"}
    optional_lists = {"inputs", "stop_conditions", "decisions", "pitfalls", "examples"}
    optional = optional_lists | {"qualification"}
    if not isinstance(data, dict) or not fields <= set(data) or set(data) - fields - optional:
        raise DistilError("Invalid skill fields; required: " + ", ".join(sorted(fields)))
    if data.get("qualification","text") not in ("text","external"):
        raise DistilError("Invalid qualification type")
    if not isinstance(data["id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", data["id"]):
        raise DistilError("Invalid skill id")
    for key in ("title", "description", "source"):
        check_text(data[key], 4000)
    if data["scope"] not in ("private", "public"):
        raise DistilError("Invalid scope")
    for key in ("steps", "checks", *sorted(optional_lists & set(data))):
        if not isinstance(data[key], list) or not 1 <= len(data[key]) <= 50:
            raise DistilError("Invalid " + key)
        for item in data[key]:
            check_text(item, 4000)
    check_text(canonical(data))
    return json.loads(canonical(data))

def import_markdown(path):
    body = Path(path).read_text(encoding="utf-8")
    headings = re.findall(r"(?m)^# (.+)$", body)
    steps = re.findall(r"(?m)^\d+\. (.+)$", body)
    checks = re.findall(r"(?m)^\*\*Vérification\s*:\*\*\s*(.+)$", body)
    goal = re.findall(r"(?m)^\*\*But\s*:\*\*\s*(.+)$", body)
    if not all((headings, steps, checks, goal)):
        raise DistilError("Unsupported fiche format")
    return validate_skill({"id": Path(path).stem, "title": headings[0],
        "description": goal[0], "steps": steps, "checks": checks,
        "source": "Legacy fiche: " + Path(path).name, "scope":"private", "qualification":"external"})

class Registry:
    def __init__(self, path):
        if str(path) != ":memory:":
            # Newly created local databases are accessible only to their owner on POSIX.
            fd=os.open(path,os.O_CREAT|os.O_RDWR,0o600)
            os.close(fd)
        self.db = sqlite3.connect(path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS skills (
          id TEXT NOT NULL, version INTEGER NOT NULL, hash TEXT NOT NULL,
          data TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'candidate',
          created INTEGER NOT NULL, PRIMARY KEY(id, version), UNIQUE(id, hash)
        );
        CREATE TABLE IF NOT EXISTS benchmarks (
          id TEXT PRIMARY KEY, skill_id TEXT NOT NULL, version INTEGER NOT NULL,
          report TEXT NOT NULL, created INTEGER NOT NULL,
          FOREIGN KEY(skill_id, version) REFERENCES skills(id, version)
        );
        CREATE TABLE IF NOT EXISTS reviews (
          seq INTEGER PRIMARY KEY AUTOINCREMENT, skill_id TEXT NOT NULL, version INTEGER NOT NULL,
          decision TEXT NOT NULL, reviewer TEXT NOT NULL, note TEXT NOT NULL,
          benchmark_id TEXT, created INTEGER NOT NULL,
          FOREIGN KEY(skill_id, version) REFERENCES skills(id, version)
        );
        """)
    def close(self):
        self.db.close()
    def add(self, data):
        data = validate_skill(data)
        key, h = data["id"], digest(data)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            existing = self.db.execute("SELECT version FROM skills WHERE id=? AND hash=?", (key,h)).fetchone()
            if existing:
                return self.get(key, existing[0])
            v = self.db.execute("SELECT coalesce(max(version),0)+1 FROM skills WHERE id=?", (key,)).fetchone()[0]
            self.db.execute("INSERT INTO skills VALUES(?,?,?,?,?,?)", (key,v,h,canonical(data),"candidate",int(time.time())))
        return self.get(key,v)
    @staticmethod
    def unpack(row):
        return {**json.loads(row["data"]), "version":row["version"], "hash":row["hash"], "status":row["status"]}
    def get(self, key, version=None, approved_only=False, public_only=False):
        rows = self.db.execute("SELECT * FROM skills WHERE id=? ORDER BY version DESC", (key,)).fetchall()
        for row in rows:
            item = self.unpack(row)
            if version is not None and item["version"] != version: continue
            if approved_only and item["status"] != "approved": continue
            if public_only and item["scope"] != "public": continue
            return item
        raise DistilError("Skill not found")
    def list(self, approved_only=False, public_only=False):
        rows = self.db.execute("SELECT * FROM skills ORDER BY id, version DESC").fetchall()
        out, seen = [], set()
        for row in rows:
            item = self.unpack(row)
            if item["id"] in seen: continue
            if approved_only and item["status"] != "approved": continue
            if public_only and item["scope"] != "public": continue
            out.append(item); seen.add(item["id"])
        return out
    def search(self, query, approved_only=True, public_only=False):
        q = tokens(query)
        ranked = []
        for item in self.list(approved_only, public_only):
            words = tokens(canonical(item))
            score = len(q & words) / max(1, len(q))
            if score: ranked.append((score, item["id"], item))
        return [item for _,_,item in sorted(ranked,key=lambda x:(-x[0],x[1]))][:20]
    def similar(self, key):
        current = self.get(key)
        a = tokens(current["title"]+" "+current["description"]+" "+" ".join(current["steps"]))
        out = []
        for other in self.list():
            if other["id"] == key: continue
            b = tokens(other["title"]+" "+other["description"]+" "+" ".join(other["steps"]))
            score = len(a & b) / max(1,len(a | b))
            if score >= .35:
                out.append({"id":other["id"],"similarity":round(score,3),"action":"human-review"})
        return sorted(out,key=lambda x:-x["similarity"])
    def record_benchmark(self, key, version, report):
        item = self.get(key,version)
        if report["skill_hash"] != item["hash"]:
            raise DistilError("Benchmark hash mismatch")
        check_text(canonical(report))
        report_id = digest({"key":key,"version":version,"report":report})
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO benchmarks VALUES(?,?,?,?,?)",
                (report_id,key,version,canonical(report),int(time.time())))
        return report_id
    def benchmark_report(self, report_id):
        row=self.db.execute("SELECT report FROM benchmarks WHERE id=?", (report_id,)).fetchone()
        if not row: raise DistilError("Unknown benchmark")
        return json.loads(row[0])
    def review(self, key, version, decision, reviewer, note, benchmark_id=None):
        check_text(reviewer,200); check_text(note,4000)
        if decision not in ("approve","reject","revoke"):
            raise DistilError("Invalid review decision")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            item = self.get(key,version)
            if decision == "approve":
                # A text benchmark must never certify a task requiring a real artifact.
                versions=self.db.execute("SELECT data FROM skills WHERE id=?", (key,)).fetchall()
                if any(json.loads(v[0]).get("qualification") == "external" or
                       json.loads(v[0]).get("source","").startswith("Legacy fiche:") for v in versions):
                    raise DistilError("External evidence and an artifact qualification runner required; text benchmark is preflight only")
                row = self.db.execute("SELECT report FROM benchmarks WHERE id=? AND skill_id=? AND version=?",
                                      (benchmark_id,key,version)).fetchone()
                if not row:
                    raise DistilError("Approval requires benchmark evidence")
                report = json.loads(row[0])
                if report.get("mode") != "local-model" or not report.get("passed") or report.get("skill_hash") != item["hash"]:
                    raise DistilError("Approval requires a passing local model benchmark")
                if item["status"] == "revoked":
                    raise DistilError("Revoked versions cannot be reapproved; create a new version")
            status = {"approve":"approved","reject":"rejected","revoke":"revoked"}[decision]
            self.db.execute("UPDATE skills SET status=? WHERE id=? AND version=?", (status,key,version))
            self.db.execute("INSERT INTO reviews(skill_id,version,decision,reviewer,note,benchmark_id,created) VALUES(?,?,?,?,?,?,?)",
                            (key,version,decision,reviewer,note,benchmark_id,int(time.time())))
        return self.get(key,version)
    def stats(self, public_only=False):
        items=self.list(public_only=public_only)
        return {"skills":len(items),"statuses":{s:sum(i["status"]==s for i in items)
            for s in ("candidate","approved","rejected","revoked")}}
