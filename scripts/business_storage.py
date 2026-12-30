"""Offline recovery drills on synthetic data, after the base executor succeeds."""
import hashlib
import json
import sqlite3
import time
import zipfile
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

from distil_engine.core import DistilError, canonical, check_text


def _write(target, content):
    # A new evidence file must never replace a source, an earlier run or a symlink.
    with target.open("xb") as stream:
        stream.write(content)


def _report(target, data):
    _write(target, (canonical(data) + "\n").encode())


def _source(target):
    if target.is_symlink() or not target.is_file():
        raise DistilError("Missing or unsafe source artifact")
    return target


def _fingerprint(target):
    return hashlib.sha256(_source(target).read_bytes()).hexdigest()


@contextmanager
def _read(target):
    uri = _source(target).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise DistilError("Invalid SQLite image")
        yield db


@contextmanager
def _create(target):
    _write(target, b"")
    with closing(sqlite3.connect(target)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        yield db


def _inventory(db):
    return {
        "pages": db.execute("SELECT id, lang, trashed FROM pages ORDER BY id").fetchall(),
        "languages": db.execute("SELECT lang, enabled FROM languages ORDER BY lang").fetchall(),
    }


def _languages(data, plan, path):
    before = {
        "pages": sorted((pid, lang, 0) for pid, lang in data["pages"]),
        "languages": sorted((lang, 1) for lang in {lang for _, lang in data["pages"]}),
    }
    remove = set(data["remove"]) if data["backup"] is True else set()
    expected = {
        "pages": [(pid, lang, int(lang in remove)) for pid, lang, _ in before["pages"]],
        "languages": [(lang, int(lang not in remove)) for lang, _ in before["languages"]],
    }
    original = path / "local-language-fixture.sqlite3"
    with _read(original) as db:
        observed = _inventory(db)
        original_schema = db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        active = db.execute(
            "SELECT p.id, p.lang FROM pages p JOIN languages l ON p.lang=l.lang "
            "WHERE p.trashed=0 AND l.enabled=1 ORDER BY p.id"
        ).fetchall()
    checks = {"language_inventory": observed == expected and plan["empty_trash"] is False}
    initial = path / "languages-initial.sqlite3"
    restored = path / "languages-restored.sqlite3"
    phases = []
    if data["backup"] is True:
        # The base executor has already committed. Replay from the original synthetic
        # input, capturing a real snapshot *before* this second run changes any row.
        with _create(restored) as replay:
            replay.execute("CREATE TABLE pages(id TEXT PRIMARY KEY,lang TEXT,trashed INT DEFAULT 0)")
            replay.execute("CREATE TABLE languages(lang TEXT PRIMARY KEY,enabled INT DEFAULT 1)")
            replay.executemany("INSERT INTO pages VALUES(?,?,?)", before["pages"])
            replay.executemany("INSERT INTO languages VALUES(?,?)", before["languages"])
            replay.commit()
            with _create(initial) as snapshot:
                replay.backup(snapshot)
            with _read(initial) as snapshot:
                clean = _inventory(snapshot) == before
            phases.append({"step": "backup", "verified": clean})
            replay.executemany("UPDATE pages SET trashed=1 WHERE id=?",
                               [(pid,) for pid in plan["trash_pages"]])
            interim = _inventory(replay)
            phases.append({"step": "trash", **interim})
            replay.executemany("UPDATE languages SET enabled=0 WHERE lang=?",
                               [(lang,) for lang in plan["disable_languages"]])
            replay.commit()
            after = _inventory(replay)
            phases.append({"step": "disable", **after})
            checks["change_order"] = (interim["pages"] == expected["pages"]
                                      and interim["languages"] == before["languages"]
                                      and after == observed == expected)
            with _read(initial) as snapshot:
                snapshot.backup(replay)
        with _read(restored) as db:
            schema = db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
            checks["language_restore"] = clean and _inventory(db) == before and schema == original_schema
        phases.append({"step": "restore", "verified": checks["language_restore"]})
    else:
        checks["language_block_respected"] = (not plan["apply"] and not plan["trash_pages"]
                                              and not plan["disable_languages"] and observed == before
                                              and not initial.exists() and not restored.exists())
        phases.append({"step": "blocked"})
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    sitemap = ET.Element("urlset", xmlns=namespace)
    for pid, lang in active:
        loc = ET.SubElement(ET.SubElement(sitemap, "url"), "loc")
        loc.text = "https://example.invalid/" + quote(lang, safe="") + "/" + quote(pid, safe="")
    xml = path / "sitemap.xml"
    _write(xml, ET.tostring(sitemap, encoding="utf-8", xml_declaration=True))
    actual_urls = [loc.text for loc in ET.parse(xml).findall("s:url/s:loc", {"s": namespace})]
    expected_urls = ["https://example.invalid/" + quote(lang, safe="") + "/" + quote(pid, safe="")
                     for pid, lang, _ in before["pages"] if lang not in remove]
    checks["sitemap_verified"] = actual_urls == expected_urls
    _report(path / "languages-audit.json", {"initial_source": "synthetic input", "phases": phases,
                                           "observed": observed, "sitemap": actual_urls, "checks": checks})
    return checks


def _rows(db):
    return db.execute("SELECT id, product FROM crm ORDER BY id").fetchall()


def _migration(data, plan, path):
    source, dest = path / "source.sqlite3", path / "destination.sqlite3"
    dump, recovery = path / "migration-dump.sqlite3", path / "migration-recovery.sqlite3"
    audit = path / "migration-audit.json"
    allowed = data["backup_verified"] is True and data["authorized"] is True
    if not allowed or not plan["copy"]:
        return {"migration_block_respected": not allowed and not plan["copy"] and not plan["verify"]
                and not plan["cutover"] and all(not p.exists() for p in (dest, dump, recovery, audit))}
    if plan["cutover"] or not plan["verify"] or not plan["backup"]:
        raise DistilError("Migration outside local authorization")
    expected = sorted(tuple(row) for row in data["rows"])
    if not expected:
        raise DistilError("Cannot prove recovery without source rows")
    original_hashes = [_fingerprint(source), _fingerprint(dest)]
    with _read(source) as src, _read(dest) as dst:
        source_rows, dest_rows = _rows(src), _rows(dst)
        # Compare actual client-to-product associations, not only total row counts.
        with closing(sqlite3.connect(":memory:")) as oracle:
            oracle.execute("PRAGMA foreign_keys=ON")
            oracle.execute("CREATE TABLE products(id TEXT PRIMARY KEY)")
            oracle.execute("CREATE TABLE links(id TEXT PRIMARY KEY, product TEXT NOT NULL REFERENCES products(id))")
            oracle.executemany("INSERT INTO products VALUES(?)", sorted({(pid,) for _, pid in expected}))
            try:
                oracle.executemany("INSERT INTO links VALUES(?,?)", dest_rows)
                links = oracle.execute(
                    "SELECT l.id,p.id FROM links l JOIN products p ON p.id=l.product ORDER BY l.id"
                ).fetchall()
            except sqlite3.IntegrityError:
                links = None
        checks = {"migration_relations": links == source_rows == dest_rows == expected}
        if not checks["migration_relations"]:
            return checks
        # Binary SQLite dump. Never execute SQL supplied by a model or read from a dump.
        with _create(dump) as image:
            src.backup(image)
        with _read(dump) as image, _create(recovery) as sandbox:
            dump_rows = _rows(image)
            dst.backup(sandbox)
            original_copy = _rows(sandbox)
            # Inject a committed loss only on this throwaway destination copy.
            sandbox.execute("DELETE FROM crm WHERE id=?", (expected[0][0],))
            sandbox.commit()
            damaged = _rows(sandbox)
            image.backup(sandbox)
    with _read(recovery) as db:
        recovered = _rows(db)
    checks["dump_restore"] = recovered == dump_rows == expected
    checks["destination_rollback"] = (original_copy == recovered and damaged == expected[1:]
                                      and original_hashes == [_fingerprint(source), _fingerprint(dest)])
    _report(audit, {"dump_sha256": _fingerprint(dump), "links": links,
                    "row_counts": {"before": len(original_copy), "after_fault": len(damaged),
                                   "recovered": len(recovered)}, "checks": checks})
    return checks


def _backup(data, plan, path):
    archive, manifest = path / "backup.zip", path / "manifest.json"
    audit = path / "restore-audit.json"
    database, report = path / "restored.sqlite3", path / "restoration.json"
    pristine = not database.exists() and not report.exists() and not any(path.glob("restored-*.bin"))
    fault = data["fault"]
    if fault == "no_space":
        return {"invalid_restore_refused": pristine and not plan["create"] and not plan["verify_restore"]
                and plan["report"] == "blocked" and all(not p.exists() for p in (archive, manifest, audit))}
    if not pristine or not plan["create"] or not plan["verify_restore"]:
        raise DistilError("Unexpected restore state")
    started = time.monotonic_ns()
    content = {name: text.encode() for name, text in data["files"].items()}
    digests = {name: hashlib.sha256(payload).hexdigest() for name, payload in content.items()}
    if not content or sorted(content) != plan["files"] or json.loads(_source(manifest).read_text()) != digests:
        raise DistilError("Unexpected file selection")
    previous = json.loads(_source(audit).read_text())
    original_hash = _fingerprint(archive)
    payloads = {}
    try:
        with zipfile.ZipFile(archive) as source:
            # No archive name ever becomes a path. Reject extras, duplicates and oversized data.
            if sorted(source.namelist()) != sorted(content):
                raise zipfile.BadZipFile("Invalid file list")
            for name in sorted(content):
                entry = source.getinfo(name)
                if entry.file_size != len(content[name]):
                    raise zipfile.BadZipFile("Invalid file size")
                payloads[name] = source.read(entry)
    except zipfile.BadZipFile:
        if fault == "corrupt":
            return {"invalid_restore_refused": plan["report"] == "corrupt" and previous["restored"] is False
                    and previous["restored_files"] == {} and _fingerprint(archive) == original_hash}
        return {"restored_files": False}
    if fault != "none":
        return {"invalid_restore_refused": False}
    if (payloads != content or plan["report"] != "ready" or previous["restored"] is not True
            or previous["restored_files"] != digests):
        return {"restored_files": False}
    restored = {}
    with _create(database) as db:
        db.execute("CREATE TABLE files(name TEXT PRIMARY KEY, content BLOB NOT NULL, sha256 TEXT NOT NULL)")
        for n, (name, payload) in enumerate(payloads.items(), start=1):
            target = path / f"restored-{n:02d}.bin"
            _write(target, payload)
            materialized = target.read_bytes()
            fingerprint = hashlib.sha256(materialized).hexdigest()
            restored[name] = {"artifact": target.name, "bytes": len(materialized), "sha256": fingerprint}
            db.execute("INSERT INTO files VALUES(?,?,?)", (name, materialized, fingerprint))
        db.commit()
    with _read(database) as db:
        readback = db.execute("SELECT name, content, sha256 FROM files ORDER BY name").fetchall()
    checks = {"restored_files": {name: row["sha256"] for name, row in restored.items()} == digests,
              "restored_db": readback == [(name, content[name], digests[name]) for name in sorted(content)],
              "archive_unchanged": _fingerprint(archive) == original_hash}
    _report(report, {"files": restored, "archive_sha256": original_hash,
                     "restore_ns": time.monotonic_ns() - started, "checks": checks})
    return checks


def enrich(f, o, path):
    """Add evidence only for completed local storage trials with matching plans."""
    route = {"languages": _languages, "migration": _migration, "backup": _backup}.get(f.get("executor"))
    if route is None:
        return {}
    if canonical(o) != canonical(f["expected"]):
        raise DistilError("Storage plan differs from reference")
    check_text(canonical(f["input"]))
    path = Path(path)
    if path.is_symlink() or not path.is_dir():
        raise DistilError("Expected an isolated artifact directory")
    return route(f["input"], o, path)
