"""Synthetic GGUF bytes and mocked child processes. No actual model or server."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from distil_engine.core import DistilError
from scripts import vps_server as server


class ModelFiles(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.binary = self.root / "llama-server"
        self.binary.write_bytes(b"unit test server, no executable code")
        self.binary.chmod(0o700)
        self.paths = {
            "qwen": self.root / "Qwen3-14B-Q4.gguf",
            "venus": self.root / "Venus-Qwen-7B-00001-of-00002.gguf",
            "muse": self.root / "Muse_Glimmer_1.5-00001-of-00002.gguf",
        }
        for role, path in self.paths.items():
            path.write_bytes(b"GGUF" + role.encode())
        self.venus_part = self.root / "Venus-Qwen-7B-00002-of-00002.gguf"
        self.venus_part.write_bytes(b"GGUFshared")
        self.muse_part = self.root / "Muse_Glimmer_1.5-00002-of-00002.gguf"
        self.muse_part.hardlink_to(self.venus_part)

    def test_hashes_ordered_shards_and_omits_paths(self):
        ids = server.identify(self.paths, self.binary)
        self.assertEqual(set(ids), {"qwen", "venus", "muse"})
        for role, path in self.paths.items():
            weight_bytes = path.read_bytes()
            if role != "qwen":
                weight_bytes += self.venus_part.read_bytes()
            self.assertEqual(ids[role], {
                "sha256": hashlib.sha256(weight_bytes).hexdigest(),
                "binary_sha256": hashlib.sha256(self.binary.read_bytes()).hexdigest(),
                "bytes": len(weight_bytes), "files": 1 if role == "qwen" else 2})
        self.assertNotIn(str(self.root), json.dumps(ids))

    def test_rejects_unknown_role_family_version_and_wrong_shard(self):
        bogus = self.root / "Muse-Glimmer-1.50-Q4.gguf"
        bogus.write_bytes(b"GGUFmuse")
        for paths in ({"qwen": self.paths["qwen"]}, dict(self.paths, extra=bogus),
                      dict(self.paths, muse=bogus), dict(self.paths, qwen=self.paths["venus"]),
                      dict(self.paths, venus=self.venus_part)):
            with self.subTest(paths=list(paths)), self.assertRaises(DistilError):
                server.identify(paths, self.binary)

    def test_duplicate_weights_and_reused_files(self):
        alias = self.root / "Venus.gguf"
        alias.write_bytes(self.paths["qwen"].read_bytes())
        with self.assertRaises(DistilError):
            server.identify(dict(self.paths, venus=alias), self.binary)
        alias.unlink()
        alias.hardlink_to(self.paths["qwen"])
        with self.assertRaises(DistilError):
            server.identify(dict(self.paths, venus=alias), self.binary)
        self.venus_part.unlink()
        self.venus_part.hardlink_to(self.paths["venus"])
        with self.assertRaises(DistilError):
            server.identify(self.paths, self.binary)

    def test_invalid_magic_missing_shard_and_nonexecutable_binary(self):
        self.binary.chmod(0o600)
        with self.assertRaises(DistilError):
            server.identify(self.paths, self.binary)
        self.binary.chmod(0o700)
        self.muse_part.write_bytes(b"NOTGGUF")
        with self.assertRaises(DistilError):
            server.identify(self.paths, self.binary)
        self.muse_part.write_bytes(b"GGUFshared")
        self.venus_part.unlink()
        with self.assertRaises(DistilError) as err:
            server.identify(self.paths, self.binary)
        self.assertNotIn(str(self.root), str(err.exception))

    def test_resource_limits_include_parent_cgroups_and_cpu_affinity(self):
        memory = self.root / "meminfo"
        memory.write_text("MemAvailable:     8192000 kB\n")
        cgroup = self.root / "group"
        group = cgroup / "parent"
        group.mkdir(parents=True)
        membership = self.root / "self"
        membership.write_text("0::/parent/child\n")
        (group / "memory.max").write_text("4000000000")
        (group / "memory.current").write_text("800000000")
        (group / "memory.stat").write_text("inactive_file 50000000\n")
        (cgroup / "cpu.max").write_text("220000 100000")
        with patch.object(server.os, "sched_getaffinity", return_value=set(range(18))):
            self.assertEqual(server._resources(memory, cgroup, membership), (3250000000, 2))
            (cgroup / "cpu.max").write_text("max 100000")
            self.assertEqual(server._resources(memory, cgroup, membership)[1], 4)
        with patch.object(server.os, "sched_getaffinity", return_value={2}):
            self.assertEqual(server._resources(memory, cgroup, membership)[1], 1)

    def mock_server(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.identity = server.identify(self.paths, self.binary)["muse"]
        self.uid = stack.enter_context(patch.object(server.os, "getuid", return_value=1001))
        self.euid = stack.enter_context(patch.object(server.os, "geteuid", return_value=1001))
        self.guard = stack.enter_context(patch.object(server.socket, "socket"))
        self.port = stack.enter_context(patch.object(server, "_port", return_value=45821))
        self.resources = stack.enter_context(patch.object(server, "_resources", return_value=(8 << 30, 3)))
        self.owner = stack.enter_context(patch.object(server, "_owns_listener", return_value=True))
        self.popen = stack.enter_context(patch.object(server.subprocess, "Popen"))
        self.child = self.popen.return_value
        self.child.pid = 113
        self.child.poll.return_value = None
        self.model = stack.enter_context(patch.object(server, "VpsModel"))
        self.model.return_value.ready.return_value = True
        stack.enter_context(patch.object(server.time, "sleep"))

    def run_model(self):
        return server.serve("muse", self.paths["muse"], self.binary, self.identity)

    def test_private_cpu_child_and_cleanup(self):
        self.mock_server()
        with patch.dict(server.os.environ, {"NOT_FOR_CHILD": "unit", "LLAMA_ARG_HOST": "0.0.0.0"}):
            with self.run_model() as client:
                self.assertIs(client, self.model.return_value)
                self.model.return_value.ready.assert_called_once()
                self.owner.assert_called_with(self.child.pid, 45821)
                self.child.terminate.assert_not_called()
                args = self.popen.call_args.args[0]
                options = self.popen.call_args.kwargs
                env = options["env"]
                self.assertNotIn("NOT_FOR_CHILD", env)
                self.assertNotIn("LLAMA_ARG_HOST", env)
                self.assertNotIn(env["LLAMA_API_KEY"], " ".join(args))
                self.model.assert_called_once_with(45821, "muse", env["LLAMA_API_KEY"])
                self.assertEqual(args[:3], ["/usr/bin/nice", "-n", "10"])
                self.assertIn("--offline", args)
                for flag, value in (("--alias", "muse"), ("--host", "127.0.0.1"), ("--port", "45821"),
                                    ("--ctx-size", "4096"), ("-np", "1"), ("--threads", "3"),
                                    ("--threads-batch", "3"), ("--n-gpu-layers", "0")):
                    self.assertEqual(args[args.index(flag) + 1], value)
                for stream in ("stdin", "stdout", "stderr"):
                    self.assertEqual(options[stream], subprocess.DEVNULL)
                self.assertTrue(Path(options["cwd"]).is_dir())
        self.popen.assert_called_once()
        self.child.terminate.assert_called_once()
        self.child.kill.assert_not_called()
        self.assertFalse(Path(options["cwd"]).exists())

    def test_failed_checks_never_start_server(self):
        self.mock_server()
        self.euid.return_value = 0
        with self.assertRaises(DistilError), self.run_model():
            self.fail()
        self.euid.return_value = 1001
        self.resources.return_value = (64 << 20, 1)
        with self.assertRaises(server.ModelUnavailable), self.run_model():
            self.fail()
        self.resources.return_value = (8 << 30, 4)
        self.muse_part.write_bytes(b"GGUFchanged")
        with self.assertRaises(DistilError) as exc, self.run_model():
            self.fail()
        self.assertNotIsInstance(exc.exception, server.ModelUnavailable)
        self.identity = server.identify(self.paths, self.binary)["muse"]
        self.binary.write_bytes(b"changed")
        with self.assertRaises(DistilError), self.run_model():
            self.fail()
        self.popen.assert_not_called()

    def test_timeout_does_not_contact_another_process(self):
        self.mock_server()
        self.owner.return_value = False
        with patch.object(server.time, "monotonic", side_effect=[0, 1, 9999]):
            with self.assertRaises(server.ModelUnavailable), self.run_model():
                self.fail()
        self.model.return_value.ready.assert_not_called()
        self.child.terminate.assert_called_once()

    def test_alias_or_resource_failure_stops_child(self):
        self.mock_server()
        self.model.return_value.ready.return_value = False
        with patch.object(server.time, "monotonic", side_effect=[0, 1, 9999]):
            with self.assertRaises(server.ModelUnavailable), self.run_model():
                self.fail()
        self.model.return_value.ready.return_value = True
        self.resources.side_effect = [(8 << 30, 2), (64 << 20, 2)]
        with self.assertRaises(server.ModelUnavailable), self.run_model():
            self.fail()
        self.assertEqual(self.child.terminate.call_count, 2)

    def test_kill_only_after_grace_period_and_keep_original_error(self):
        self.mock_server()
        self.child.wait.side_effect = [subprocess.TimeoutExpired("unit", 15), 0]
        with self.assertRaisesRegex(RuntimeError, "unit failure"), self.run_model():
            raise RuntimeError("unit failure")
        self.child.terminate.assert_called_once()
        self.child.kill.assert_called_once()
        self.assertEqual(self.child.wait.call_count, 2)

    def test_already_exited_process_is_not_signalled(self):
        self.mock_server()
        self.child.poll.return_value = 7
        with self.assertRaises(server.ModelUnavailable), self.run_model():
            self.fail()
        self.child.terminate.assert_not_called()
        self.child.kill.assert_not_called()

    def test_model_replacement_invalidates_session(self):
        self.mock_server()
        with self.assertRaises(DistilError), self.run_model():
            self.muse_part.write_bytes(b"GGUFchanged")
        self.child.terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
