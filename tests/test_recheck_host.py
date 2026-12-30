"""Simulated protocol checks only. No Docker or generation in this suite."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integrations.recheck import host
from integrations.recheck.worker import cases, LocalPipe
from scripts.vps_campaign import prepare

CID = "a" * 64
IMAGE = "sha256:" + "1" * 64


class HostTest(unittest.TestCase):
    def test_primary_scope(self):
        fixes = cases(prepare()[0])
        self.assertEqual([x["trial"] for x in fixes], [2, 1, 3])
        self.assertEqual({x["skill_id"] for x in fixes}, {"data-analytics-tracking"})
        with self.assertRaises(ValueError):
            cases(fixes[:2])

    def test_only_exact_campaign_worker(self):
        mounts = {"/results": ("/original", True), "/work": ("/work", False)}
        cmd = ["python3", "-m", "scripts.vps_isolated", "--worker"]
        info = IMAGE, "container:" + CID, True, mounts, None, cmd
        with patch.object(host, "_read", return_value="b" * 64), patch.object(host, "metadata", return_value=info):
            policy = {"tools_image": IMAGE}
            self.assertEqual(host.paired(Path("/original"), policy), CID)
            self.assertIsNone(host.paired(Path("/alternate"), policy))
            mounts["/work"] = ("/work", True)
            self.assertIsNone(host.paired(Path("/original"), policy))

    def test_reject_exposed_engine_and_bad_args(self):
        files = [Path("/x/llama-server"), Path("/m/Qwen4.gguf")]
        mounts = {"/runtime": ("/x", False), "/weights/Qwen4.gguf": (str(files[1]), False)}
        run = host.engine_args(files, "qwen", IMAGE)
        args = run[run.index(IMAGE)+1:]
        inspected = {"qwen": (files, [])}
        for network, command, accepted in (("none", args, True), ("host", args, False),
                                            ("none", args + ["--extra"], False)):
            info = IMAGE, network, True, mounts, ["/runtime/llama-server"], command
            with patch.object(host, "metadata", return_value=info):
                if accepted:
                    self.assertEqual(host.role_for(CID, {"engine_image": IMAGE}, inspected), "qwen")
                else:
                    with self.assertRaises(ValueError):
                        host.role_for(CID, {"engine_image": IMAGE}, inspected)

    def test_pipe_rejects_mismatched_alias_and_length(self):
        with patch.object(host, "docker") as docker:
            for data in (b'{"model":"venus"}\n', b"null", b'{"model":"qwen","stream":true}\n'):
                with self.assertRaises(ValueError):
                    host.request(CID, "qwen", data)
            docker.assert_not_called()

    def test_credential_stays_in_engine_and_body_uses_stdin(self):
        model = LocalPipe("qwen")
        with patch.object(model, "_request", return_value={}) as send:
            with self.assertRaises(ValueError):
                model("synthetic business prompt", {"type": "object"})
        payload = json.dumps(send.call_args.args[0]).encode()
        with patch.object(host, "docker", return_value=SimpleNamespace(stdout=b'{"ok":true}')) as docker:
            self.assertEqual(host.request(CID, "qwen", payload+b"\n"), b'{"ok":true}\n')
            cmd = docker.call_args.args[0]
            self.assertIn("%LLAMA_API_KEY", cmd)
            self.assertNotIn(model._api_key, str(cmd))
            self.assertNotIn("synthetic business prompt", str(cmd))
            self.assertEqual(docker.call_args.kwargs["input"], payload)
            self.assertEqual(cmd[-1], "http://127.0.0.1:8080/v1/chat/completions")
            docker.return_value.stdout = b'{"x":1,"x":2}'
            with self.assertRaises(ValueError):
                host.request(CID, "qwen", b"null\n")
