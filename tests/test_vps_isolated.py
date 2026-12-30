"""Contract checks for the Docker boundary, without Docker or model execution."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import vps_isolated as s


class Isolation(unittest.TestCase):
    def test_fragmented_weights_and_host_reserve(self):
        size = 14 * s.GIB + 11 * s.GIB
        self.assertEqual(s.memory_limit(size, 32 * s.GIB), 28)
        self.assertIsNone(s.memory_limit(size, 32 * s.GIB - 1))
        self.assertEqual(s.memory_limit(15 * s.GIB, 33 * s.GIB), 22)
        self.assertIsNone(s.memory_limit(27 * s.GIB, 128 * s.GIB))
        files = [Path("/srv/engine/llama-server"), Path("/weights/a.gguf")]
        args = s.engine_args(files, "qwen", "image", 28)
        self.assertIn("--memory=28g", args)
        self.assertIn("--memory-swap=28g", args)
        with self.assertRaises(ValueError):
            s.engine_args(files, "qwen", "image", 30)
        with self.assertRaises(ValueError):
            s.engine_args([Path("/srv/engine/wrong"), files[1]], "qwen", "image")

    def test_draft_rejection_does_not_stop_a_batch(self):
        result = {"row": {"error": "inference_error"}, "calls": []}
        self.assertTrue(s.transport_failed(result))
        result["calls"].append({"receipt": {}})
        self.assertFalse(s.transport_failed(result))
        result["row"]["review_prompt_hash"] = "requested"
        self.assertTrue(s.transport_failed(result))
        result["row"]["error"] = "artifact_error"
        self.assertFalse(s.transport_failed(result))

    def test_engine_mounts_only_its_weights(self):
        parts = [Path("/srv/engine/llama-server"), Path("/weights/a.gguf"), Path("/weights/b.gguf")]
        args = s.engine_args(parts, "qwen", "image")
        self.assertIn("--network=none", args)
        self.assertIn("--offline", args)
        self.assertIn("--pull=never", args)
        self.assertIn("--cap-drop=ALL", args)
        self.assertIn("--read-only", args)
        self.assertEqual(args[args.index("--host")+1], "127.0.0.1")
        self.assertEqual([args[i+1] for i,v in enumerate(args) if v=="-v"],
                         ["/srv/engine:/runtime:ro", "/weights/a.gguf:/weights/a.gguf:ro",
                          "/weights/b.gguf:/weights/b.gguf:ro"])
        self.assertFalse(any("LLAMA_API_KEY=" in arg for arg in args))

    def test_deferral_never_masks_a_non_browser_error(self):
        from scripts.vps_precheck import ADVICE
        checks = dict.fromkeys(ADVICE, True)
        self.assertEqual(s.scope(checks), set())
        checks["browser_events"] = False
        self.assertEqual(s.scope(checks), {"browser"})
        from scripts.vps_campaign import prepare
        fixtures, _, _ = prepare()
        self.assertEqual(sum(f.get("executor") not in s.scope(checks) for f in fixtures), 78)
        checks["voice_fr"] = False
        with self.assertRaises(ValueError):
            s.scope(checks)
        with self.assertRaises(ValueError):
            s.scope({})

    def test_image_identity(self):
        with patch.object(s, "docker") as cli:
            cli.return_value.stdout = "unknown"
            with self.assertRaises(ValueError):
                s.image("local")
            cli.return_value.stdout = "sha256:" + "1"*64 + "\n"
            self.assertEqual(s.image("local"), cli.return_value.stdout.strip())

    def test_cli_no_inherited_remote_host(self):
        with patch.object(subprocess, "run") as call:
            s.docker(["ps"])
            call.assert_called_once_with(["docker", "--host=unix:///var/run/docker.sock", "ps"], check=True)

    def test_output_locked_against_concurrent_jobs(self):
        import fcntl
        with tempfile.TemporaryDirectory() as d:
            with s.open_directory(Path(d)) as first, s.open_directory(Path(d)) as second:
                fcntl.flock(first, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)


if __name__ == "__main__":
    unittest.main()
