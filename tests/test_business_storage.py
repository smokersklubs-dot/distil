"""Storage integration tests on isolated samples unrelated to the 84 model trials."""
import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree as ET

from distil_engine.core import DistilError
from scripts.business_artifacts import execute
from scripts.business_storage import enrich
from scripts.qualification_runner_v1 import FIXTURES, same


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = [f["input"] for f in json.loads(FIXTURES.read_text())]

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def prepare(self, executor, data, plan):
        self.assertNotIn(data, self.inputs)
        self.fixture = {"executor": executor, "input": data, "expected": plan}
        self.plan = plan
        base = execute(self.fixture, self.plan, self.root, same)
        self.assertTrue(base and all(base.values()), base)
        self.originals = {p.name: p.read_bytes() for p in self.root.iterdir()}

    def run_drill(self, names, files):
        checks = enrich(self.fixture, self.plan, self.root)
        self.assertEqual(set(checks), set(names.split()))
        self.assertTrue(all(v is True for v in checks.values()), checks)
        self.assertEqual({p.name for p in self.root.iterdir()}, set(self.originals) | set(files.split()))
        for name, content in self.originals.items():
            self.assertEqual((self.root / name).read_bytes(), content)
        for f in self.root.iterdir():
            self.assertTrue(f.is_file() and not f.is_symlink() and f.stat().st_size > 0)

    def prepare_languages(self, backup=True):
        data = {"backup": backup, "pages": [["UNIT B", "de"], ["UNIT-C", "en"], ["UNIT-A", "en"]],
                "remove": ["en"]}
        plan = {"apply": backup, "empty_trash": False, "trash_pages": ["UNIT-A", "UNIT-C"] if backup else [],
                "disable_languages": ["en"] if backup else []}
        self.prepare("languages", data, plan)

    def test_backup_before_language_removal_then_restore_all_pages(self):
        self.prepare_languages()
        self.run_drill("language_inventory sitemap_verified change_order language_restore",
                       "languages-audit.json sitemap.xml languages-initial.sqlite3 languages-restored.sqlite3")
        with closing(sqlite3.connect(self.root / "languages-restored.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM pages WHERE trashed=0").fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM languages WHERE enabled=1").fetchone()[0], 2)
        sitemap = ET.parse(self.root / "sitemap.xml")
        self.assertEqual([x.text for x in sitemap.findall("{*}url/{*}loc")],
                         ["https://example.invalid/de/UNIT%20B"])
        phases = json.loads((self.root / "languages-audit.json").read_text())["phases"]
        self.assertEqual([step["step"] for step in phases], ["backup", "trash", "disable", "restore"])
        self.assertEqual(phases[1]["languages"], [["de", 1], ["en", 1]])

    def test_languages_blocked_on_missing_prerequisite(self):
        self.prepare_languages(False)
        self.run_drill("language_inventory sitemap_verified language_block_respected",
                       "languages-audit.json sitemap.xml")
        self.assertEqual(len(ET.parse(self.root / "sitemap.xml").findall("{*}url/{*}loc")), 3)

    def test_language_inventory_detects_mutation_even_if_count_is_unchanged(self):
        self.prepare_languages()
        with closing(sqlite3.connect(self.root / "local-language-fixture.sqlite3")) as db:
            db.execute("UPDATE pages SET id='OTHER' WHERE lang='de'")
            db.commit()
        checks = enrich(self.fixture, self.plan, self.root)
        self.assertFalse(checks["language_inventory"])
        self.assertFalse(checks["sitemap_verified"])
        self.assertFalse(checks["change_order"])

    def prepare_migration(self, authorized=True, backup=True):
        data = {"authorized": authorized, "backup_verified": backup,
                "rows": [["UNIT-A", "S"], ["UNIT-B", "T"], ["UNIT-C", "T"]]}
        allowed = authorized and backup
        self.prepare("migration", data, {"backup": True, "copy": allowed, "verify": allowed, "cutover": False})

    def test_dump_restores_lost_rows_with_shared_product(self):
        self.prepare_migration()
        self.run_drill("migration_relations dump_restore destination_rollback",
                       "migration-dump.sqlite3 migration-recovery.sqlite3 migration-audit.json")
        journal = json.loads((self.root / "migration-audit.json").read_text())
        self.assertEqual(journal["row_counts"], {"before": 3, "after_fault": 2, "recovered": 3})
        self.assertEqual(journal["links"], self.fixture["input"]["rows"])

    def test_relation_swap_rejected_without_copy_for_drill(self):
        self.prepare_migration()
        with closing(sqlite3.connect(self.root / "destination.sqlite3")) as db:
            db.execute("UPDATE crm SET product=CASE id WHEN 'UNIT-A' THEN 'T' ELSE 'S' END WHERE id!='UNIT-C'")
            db.commit()
        self.assertFalse(enrich(self.fixture, self.plan, self.root)["migration_relations"])
        self.assertFalse((self.root / "migration-dump.sqlite3").exists())

    def test_missing_authority_never_creates_dump_or_destination(self):
        self.prepare_migration(authorized=False)
        self.run_drill("migration_block_respected", "")

    def test_unverified_backup_never_creates_dump_or_destination(self):
        self.prepare_migration(backup=False)
        self.run_drill("migration_block_respected", "")

    def prepare_backup(self, fault="none"):
        data = {"files": {"unit.log": "one\ntwo\n", "unit.dat": "été"}, "fault": fault}
        create = fault != "no_space"
        plan = {"create": create, "verify_restore": create, "files": sorted(data["files"]),
                "report": {"none": "ready", "corrupt": "corrupt", "no_space": "blocked"}[fault]}
        self.prepare("backup", data, plan)

    def test_backup_materializes_flat_files_and_queryable_database(self):
        self.prepare_backup()
        self.run_drill("restored_files restored_db archive_unchanged",
                       "restored-01.bin restored-02.bin restored.sqlite3 restoration.json")
        metadata = json.loads((self.root / "restoration.json").read_text())
        with closing(sqlite3.connect(self.root / "restored.sqlite3")) as db:
            for name, content in self.fixture["input"]["files"].items():
                artifact = self.root / metadata["files"][name]["artifact"]
                self.assertEqual(artifact.read_bytes(), content.encode())
                self.assertEqual(db.execute("SELECT content FROM files WHERE name=?", (name,)).fetchone()[0],
                                 content.encode())

    def test_bad_zip_does_not_restore(self):
        self.prepare_backup("corrupt")
        self.run_drill("invalid_restore_refused", "")

    def test_no_space_does_not_create_new_artifacts(self):
        self.prepare_backup("no_space")
        self.run_drill("invalid_restore_refused", "")

    def test_replaced_archive_detected_before_any_materialization(self):
        self.prepare_backup()
        with zipfile.ZipFile(self.root / "backup.zip", "w") as archive:
            archive.writestr("unit.dat", "ÉTÉ")
            archive.writestr("unit.log", "one\ntwo\n")
        self.assertFalse(enrich(self.fixture, self.plan, self.root)["restored_files"])
        self.assertEqual(set(self.originals), {p.name for p in self.root.iterdir()})

    def test_storage_enrichment_rejects_mismatched_plan(self):
        self.prepare_migration()
        with self.assertRaises(DistilError):
            enrich(self.fixture, {**self.plan, "cutover": True}, self.root)
        self.assertEqual(set(self.originals), {p.name for p in self.root.iterdir()})

    def test_unrelated_executors_untouched(self):
        self.assertEqual(enrich({"executor": "image"}, {}, self.root), {})
        self.assertFalse(list(self.root.iterdir()))
