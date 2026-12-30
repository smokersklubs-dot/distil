"""Business client transport tests. No network connection or model required."""
import json
import os
import unittest
from unittest.mock import patch

from distil_engine.core import DistilError
from scripts.business_model import BusinessModel, MAX_BYTES, valid_receipt


class BusinessModelTests(unittest.TestCase):
    def setUp(self):
        mocked = patch("scripts.business_model.http.client.HTTPConnection")
        self.connection = mocked.start()
        self.addCleanup(mocked.stop)
        self.conn = self.connection.return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.metrics = {"prompt_eval_count": 94, "eval_count": 15, "total_duration": 327000000}
        self.record = {"model": "qwen3:14b", "response": '{"unit":true}', "done": True,
                       "done_reason": "stop", "context": [11, 12], "thinking": "private",
                       **self.metrics}
        self.load(self.record)
        self.llm = BusinessModel("qwen3:14b")

    def load(self, obj):
        raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.response.length = len(raw)
        self.response.read.return_value = raw

    def test_exact_model_endpoint_and_options_with_no_environment_proxy(self):
        schema = {"type": "object", "properties": {"unit": {"type": "boolean"}}}
        with patch.dict(os.environ, {"HTTP_PROXY": "http://proxy.invalid", "NO_PROXY": ""}):
            output = self.llm("résultat", response_format=schema)
        self.assertEqual(output, self.record["response"])
        self.assertEqual(self.llm.receipt, self.metrics)
        self.connection.assert_called_once_with("127.0.0.1", 11434, timeout=300)
        self.conn.request.assert_called_once()
        args, kwargs = self.conn.request.call_args
        self.assertEqual(args, ("POST", "/api/generate"))
        self.assertEqual(kwargs["headers"], {"Content-Type": "application/json"})
        self.assertEqual(json.loads(kwargs["body"]), {
            "prompt": "résultat", "format": schema, "model": "qwen3:14b", "stream": False, "think": False,
            "options": {"num_predict": 768, "num_ctx": 4096, "temperature": 0}})
        self.response.read.assert_called_once_with(MAX_BYTES + 1)
        self.conn.close.assert_called_once()

    def test_timeout_once_clears_previous_receipt(self):
        self.llm("first")
        self.assertTrue(self.llm.receipt)
        self.conn.reset_mock()
        self.conn.getresponse.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.llm("second")
        self.assertEqual(self.llm.receipt, {})
        self.conn.request.assert_called_once()
        self.conn.getresponse.assert_called_once()
        self.conn.close.assert_called_once()

    def test_no_followup_or_retry_for_non_success_status(self):
        for status in (301, 302, 307, 308, 429, 500):
            with self.subTest(status=status):
                self.connection.reset_mock()
                self.response.status = status
                with self.assertRaises(DistilError):
                    self.llm("unit")
                self.connection.assert_called_once()
                self.conn.request.assert_called_once()
                self.response.read.assert_not_called()
                self.assertEqual(self.llm.receipt, {})

    def test_identity_completion_and_content_required(self):
        for updates in ({"model": "qwen3:8b"}, {"done": False}, {"done": 1}, {"done_reason": None},
                        {"done_reason": "length"}, {"done_reason": "load"}, {"error": "failed"},
                        {"response": ""}, {"response": {}}, {"response": "x" * 100001}):
            with self.subTest(fields=list(updates)):
                self.load({**self.record, **updates})
                with self.assertRaises(DistilError):
                    self.llm("unit")
                self.assertEqual(self.llm.receipt, {})

    def test_counts_are_bounded_and_only_whitelisted_metrics_retained(self):
        self.assertTrue(valid_receipt(self.metrics))
        self.assertFalse(valid_receipt({**self.metrics, "context": [42]}))
        for updates in ({"eval_count": True}, {"prompt_eval_count": 4097}, {"eval_count": 769},
                        {"total_duration": 0}, {"total_duration": 1.5}, {"eval_count": None}):
            with self.subTest(updates=updates):
                self.load({**self.record, **updates})
                with self.assertRaises(DistilError):
                    self.llm("unit")
                self.assertFalse(self.llm.receipt)

    def test_response_byte_limit_with_and_without_content_length(self):
        self.response.length = MAX_BYTES + 1
        with self.assertRaises(DistilError):
            self.llm("unit")
        self.response.read.assert_not_called()
        self.response.length = None
        self.response.read.return_value = b" " * (MAX_BYTES + 1)
        with self.assertRaises(DistilError):
            self.llm("unit")
        self.response.read.assert_called_once_with(MAX_BYTES + 1)
        self.load(self.record)
        self.response.length += 2
        with self.assertRaises(DistilError):
            self.llm("unit")
        self.assertEqual(self.llm.receipt, {})

    def test_duplicate_status_keys_malformed_json_and_invalid_utf8_fail(self):
        for raw in (b'{"done":false,' + json.dumps(self.record).encode()[1:], b'{"a":NaN}', b'{', b'\xff'):
            self.load(raw)
            with self.assertRaises(DistilError):
                self.llm("unit")
            self.assertEqual(self.llm.receipt, {})

    def test_invalid_inputs_never_open_connection(self):
        with self.assertRaises(DistilError):
            BusinessModel("qwen3:8b")
        with self.assertRaises(DistilError):
            self.llm("  ")
        with self.assertRaises(DistilError):
            self.llm("unit", response_format="unsupported")
        self.connection.assert_not_called()
