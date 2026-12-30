"""Contract checks only. No QEMU boot, external model, or business score."""
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integrations.chrome_vm import guest, transport
from scripts.vps_campaign import prepare, slot


class OfflineGuest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fs, cls.skills, _ = prepare()
        cls.f = next(f for f in fs if f.get("executor") == "browser")

    def test_isolation(self):
        args = transport.command()
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args[args.index("-monitor")+1], "none")
        self.assertEqual(args[args.index("-accel")+1], "tcg")
        self.assertFalse({"-enable-kvm", "-drive", "-virtfs", "-netdev"}.intersection(args))
        self.assertNotIn("distil.probe", args[-1])
        self.assertIn("distil.probe=1", transport.command(True)[-1])

    def test_reject_foreign_artifacts(self):
        with tempfile.TemporaryDirectory() as work:
            for name in ("../unexpected", "unrelated.png", "form.png"):
                with self.assertRaises(ValueError):
                    transport.unpack(Path(work), {name: "AA=="}, self.f)
            self.assertFalse(list(Path(work).iterdir()))

    def test_failed_real_delivery_remains_failed(self):
        # A wrong draft must return from the guest without a browser trace.
        packet = {"receipt": {"prompt_eval_count": 90, "eval_count": 12, "total_duration": 99},
                  "text": '{"case":"wrong"}'}
        inputs = [slot(self.f), base64.b64encode(json.dumps(packet).encode()).decode()]
        with patch("builtins.input", side_effect=inputs), patch("sys.stdout", new_callable=io.StringIO) as log:
            guest.exchange()
        lines = log.getvalue().splitlines()
        self.assertEqual(lines[0], "DISTIL_READY")
        self.assertTrue(lines[1].startswith("DISTIL_QUERY "))
        result = json.loads(base64.b64decode(lines[-1].split()[1]))
        self.assertEqual(result["row"]["status"], "artifact-check-fail")
        self.assertNotIn("form.png", result["files"])
        self.assertTrue(result["row"]["model_completed"])

    def test_reject_foreign_case(self):
        with patch("builtins.input", return_value="unknown"), patch("sys.stdout", new_callable=io.StringIO):
            with self.assertRaises(ValueError):
                guest.exchange()

    def test_guest_must_request_the_original_prompt(self):
        with patch.object(transport, "start") as start, patch.object(
                transport, "read_frame", side_effect=[[], ["wrong", "hash"]]):
            model = unittest.mock.Mock()
            with self.assertRaises(ValueError):
                transport.exchange(model, self.f, self.skills[self.f["skill_id"]])
            model.assert_not_called()
            self.assertTrue(start.return_value.stdin.close.called)

    def test_no_result_on_failed_probe(self):
        from integrations.chrome_vm import host
        with patch.object(host.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b"DISTIL_FAILURE TimeoutError\n"
            with self.assertRaises(ValueError):
                host.probe()
