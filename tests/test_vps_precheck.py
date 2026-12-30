"""Model-free checks for the Linux artifact runner precheck."""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import vps_precheck as pre


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_write_and_storage_probes_do_not_create_output_or_modify_existing_files(self):
        output = self.root / "next" / "results"
        keep = self.root / "source.txt"
        keep.write_bytes(b"untouched")
        self.assertTrue(pre._write_probe(output))
        self.assertTrue(pre._storage(output))
        self.assertEqual(list(self.root.iterdir()), [keep])
        self.assertEqual(keep.read_bytes(), b"untouched")

    def test_file_and_symlink_are_not_output_directories(self):
        target = self.root / "source.txt"
        target.write_bytes(b"untouched")
        link = self.root / "alias"
        link.symlink_to(self.root, target_is_directory=True)
        for directory in (target, link, link / "future"):
            self.assertFalse(pre._succeeds(pre._write_probe, directory))
        self.assertEqual(target.read_bytes(), b"untouched")

    def test_same_filesystem_disk_reserves_are_additive(self):
        with patch.object(pre.tempfile, "gettempdir", return_value=str(self.root)), \
             patch.object(pre.shutil, "disk_usage") as usage:
            usage.return_value = SimpleNamespace(free=pre.OUTPUT_BYTES + pre.TEMP_BYTES - 1)
            self.assertFalse(pre._disk(self.root))
            usage.return_value.free += 1
            self.assertTrue(pre._disk(self.root))

    def test_memory_bound_by_host_and_nested_cgroup(self):
        info = self.root / "meminfo"
        membership = self.root / "cgroup"
        group = self.root / "slice" / "runner"
        group.mkdir(parents=True)
        membership.write_text("0::/slice/runner\n")
        info.write_text("MemAvailable: 999999 kB\n")
        (self.root / "memory.max").write_text("max")
        (group / "memory.max").write_text(str(pre.MEMORY_BYTES + 100))
        (group / "memory.current").write_text("101")
        self.assertFalse(pre._memory(info, self.root, membership))
        (group / "memory.current").write_text("100")
        self.assertTrue(pre._memory(info, self.root, membership))
        info.write_text("MemAvailable: 100 kB\n")
        self.assertFalse(pre._memory(info, self.root, membership))

    def test_legacy_cgroup_and_missing_data_fail_closed(self):
        info = self.root / "meminfo"
        group = self.root / "memory"
        group.mkdir()
        (group / "memory.limit_in_bytes").write_text(str(pre.MEMORY_BYTES))
        info.write_text("MemAvailable: 999999 kB\n")
        membership = self.root / "missing"
        self.assertFalse(pre._succeeds(pre._memory, info, self.root, membership))
        (group / "memory.usage_in_bytes").write_text("1")
        self.assertFalse(pre._memory(info, self.root, membership))
        (group / "memory.usage_in_bytes").write_text("0")
        self.assertTrue(pre._memory(info, self.root, membership))

    def test_broken_version_wrapper_and_fallback(self):
        with patch.object(pre.shutil, "which", side_effect=lambda name: name), \
             patch.object(pre.subprocess, "run", side_effect=[FileNotFoundError(), SimpleNamespace(returncode=0)]) as run:
            self.assertTrue(pre._version(("first", "second"), "--version"))
            self.assertEqual(run.call_count, 2)
            for args, kwargs in run.call_args_list:
                self.assertEqual(args[0][1], "--version")
                self.assertIs(kwargs["stderr"], subprocess.DEVNULL)
                self.assertIs(kwargs["stdout"], subprocess.DEVNULL)
                self.assertGreater(kwargs["timeout"], 0)

    def test_probe_inputs_disjoint_and_failures_are_reported(self):
        fixtures = json.loads((pre.ROOT / "qualification/fixtures-v1.json").read_text())
        inputs = [fixture["input"] for fixture in fixtures]
        with patch("scripts.business_artifacts.execute", return_value={"verified": False}) as execute:
            for name in ("png", "webp", "h264", "voice_fr", "voice_en", "browser_events"):
                self.assertFalse(pre._artifact(name))
                self.assertNotIn(execute.call_args.args[0]["input"], inputs)
            with self.assertRaises(ValueError):
                pre._artifact("unknown")

    def test_missing_tools_isolate_failures_and_suppress_dependent_jobs(self):
        with patch.object(pre, "_version", return_value=False), \
             patch.object(pre, "_artifact") as artifact, patch.object(pre, "_isolated", return_value=True) as child, \
             patch.object(pre, "_git", return_value=True), patch.object(pre, "_storage", return_value=True):
            checks = pre.check_environment(self.root)
        self.assertEqual(set(checks), set(pre.ADVICE))
        self.assertTrue(all(type(flag) is bool for flag in checks.values()))
        self.assertTrue(checks["sqlite_zip"] and checks["seo_loopback"])
        for name in ("png", "webp", "h264", "voice_fr", "voice_en", "browser_events"):
            self.assertFalse(checks[name])
        artifact.assert_not_called()
        child.assert_called_once_with("seo_loopback")

    def test_versions_alone_do_not_pass_missing_codec_or_failing_browser(self):
        with patch.object(pre, "_version", return_value=True), \
             patch.object(pre, "_artifact", side_effect=lambda name: name != "webp"), \
             patch.object(pre, "_isolated", side_effect=lambda name: name != "browser_events"), \
             patch.object(pre, "_git", return_value=True), patch.object(pre, "_storage", return_value=True):
            checks = pre.check_environment(self.root)
        self.assertTrue(checks["chromium"] and checks["ffmpeg"] and checks["png"] and checks["h264"])
        self.assertFalse(checks["browser_events"] or checks["webp"])

    def test_failures_never_emit_private_context(self):
        output, errors = io.StringIO(), io.StringIO()
        sensitive = "PRIVATE_SERVER_DETAILS"
        with patch.object(pre, "_version", side_effect=OSError(sensitive)), \
             patch.object(pre, "_isolated", side_effect=subprocess.TimeoutExpired(sensitive, 1)), \
             patch.object(pre, "_git", side_effect=PermissionError(sensitive)), \
             redirect_stdout(output), redirect_stderr(errors):
            code = pre.main([str(self.root / sensitive)])
        self.assertEqual(code, 1)
        self.assertNotIn(sensitive, output.getvalue() + errors.getvalue())
        self.assertNotIn(str(self.root), output.getvalue() + errors.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["business_trials_executed"], 0)
        self.assertEqual(report["model_calls"], 0)
        self.assertEqual(set(report["actions"]), {k for k, ok in report["checks"].items() if not ok})
        self.assertIn("git_apply", report["actions"])

    def test_successful_report_has_no_action_and_no_model_call(self):
        out = io.StringIO()
        with patch.object(pre, "check_environment", return_value=dict.fromkeys(pre.ADVICE, True)), \
             redirect_stdout(out):
            self.assertEqual(pre.main([str(self.root)]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["actions"], {})
        self.assertEqual(report["model_calls"], 0)
        self.assertEqual(report["business_trials_executed"], 0)
