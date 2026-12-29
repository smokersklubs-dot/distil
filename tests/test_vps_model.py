"""Simulated llama-server transport only. No sockets or real business trials."""
import json
import os
import unittest
from unittest.mock import patch

from distil_engine.core import DistilError, digest
from scripts.business_model import MAX_BYTES, valid_receipt
from scripts.vps_model import VpsModel


class VpsModelTests(unittest.TestCase):
    def setUp(self):
        mocked = patch("scripts.vps_model.http.client.HTTPConnection")
        self.connect = mocked.start()
        self.addCleanup(mocked.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.alias = "unit-model"
        self.key = "unit-only"
        self.model = VpsModel(12345, self.alias, self.key)
        self.schema = {"type": "object", "properties": {"unit": {"type": "boolean"}}}
        self.record = {
            "model": self.alias,
            "choices": [{"finish_reason": "stop",
                         "message": {"role": "assistant", "content": '  {"unit":true}\n'}}],
            "usage": {"prompt_tokens": 17, "completion_tokens": 8, "total_tokens": 25},
        }
        self.load(self.record)

    def load(self, obj):
        raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.response.length = len(raw)
        self.response.read.return_value = raw

    def test_only_exact_single_model_is_ready(self):
        self.load({"data": [{"id": self.alias, "object": "model"}]})
        self.assertTrue(self.model.ready())
        self.connect.assert_called_once_with("127.0.0.1", 12345, timeout=5)
        self.conn.request.assert_called_once_with("GET", "/v1/models", body=None,
                                                  headers={"Authorization": "Bearer " + self.key})
        for items in ([], None, [{"id": "another"}], [{"id": self.alias}] * 2, ["invalid"]):
            self.load({"data": items})
            self.assertFalse(self.model.ready())
        self.assertEqual(self.model.calls, [])
        self.assertEqual(self.model.receipt, {})

    def test_startup_error_is_not_ready(self):
        self.response.status = 503
        self.assertFalse(self.model.ready())
        self.conn.getresponse.side_effect = ConnectionRefusedError
        self.assertFalse(self.model.ready())
        self.conn.getresponse.side_effect = TimeoutError
        self.assertFalse(self.model.ready())

    def test_exact_local_payload_and_receipt(self):
        prompt = "Essai indépendant"
        with patch.dict(os.environ, {"HTTP_PROXY": "http://proxy.invalid", "NO_PROXY": ""}), \
             patch("scripts.vps_model.time.monotonic_ns", side_effect=[1000, 9000]):
            text = self.model(prompt, response_format=self.schema)
        self.connect.assert_called_once_with("127.0.0.1", 12345, timeout=900)
        self.conn.request.assert_called_once()
        args, kwargs = self.conn.request.call_args
        self.assertEqual(args, ("POST", "/v1/chat/completions"))
        self.assertEqual(kwargs["headers"], {"Authorization": "Bearer " + self.key,
                                             "Content-Type": "application/json"})
        self.assertEqual(json.loads(kwargs["body"]), {
            "model": self.alias, "messages": [{"role": "user", "content": prompt}],
            "stream": False, "max_tokens": 768, "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {
                "schema": self.schema, "name": "delivery", "strict": True}}})
        self.conn.close.assert_called_once()
        self.response.read.assert_called_once_with(MAX_BYTES + 1)
        self.assertEqual(text, '{"unit":true}')
        self.assertEqual(self.model.receipt, {"prompt_eval_count": 17, "eval_count": 8, "total_duration": 8000})
        self.assertTrue(valid_receipt(self.model.receipt))
        self.assertEqual(self.model.calls, [{"prompt_hash": digest(prompt), "schema_hash": digest(self.schema),
                                            "raw_hash": digest(text), "receipt": self.model.receipt}])
        self.assertNotIn(self.key, repr(self.model.calls))

    def test_revision_and_timeout_preserve_only_successful_calls(self):
        self.model("first", self.schema)
        draft = self.model.receipt
        self.assertIsNot(self.model.calls[0]["receipt"], draft)
        self.record["choices"][0]["message"]["content"] = '{"unit":false}'
        self.load(self.record)
        self.model("second", self.schema)
        self.assertIsNot(self.model.receipt, draft)
        self.assertEqual(len(self.model.calls), 2)
        self.assertNotEqual(self.model.calls[0]["raw_hash"], self.model.calls[1]["raw_hash"])
        self.conn.reset_mock()
        self.conn.getresponse.side_effect = TimeoutError(self.key)
        with self.assertRaises(TimeoutError) as error:
            self.model("third", self.schema)
        self.assertNotIn(self.key, str(error.exception))
        self.conn.request.assert_called_once()
        self.conn.close.assert_called_once()
        self.assertEqual(len(self.model.calls), 2)
        self.assertEqual(self.model.calls[0]["receipt"], draft)
        self.assertEqual(self.model.receipt, {})

    def test_redirects_and_errors_never_retry(self):
        for status in (301, 302, 307, 308, 401, 429, 500):
            with self.subTest(status=status):
                self.connect.reset_mock()
                self.response.status = status
                with self.assertRaises(DistilError):
                    self.model("unit", self.schema)
                self.connect.assert_called_once()
                self.conn.request.assert_called_once()
                self.response.read.assert_not_called()
        self.assertEqual(self.model.calls, [])

    def rejected(self):
        with self.assertRaises(DistilError) as error:
            self.model("unit", self.schema)
        self.assertNotIn(self.key, str(error.exception))
        self.assertEqual(self.model.receipt, {})
        self.assertEqual(self.model.calls, [])

    def test_wrong_identity_truncation_or_refusal_rejected(self):
        choice = self.record["choices"][0]
        for update in ({"model": "other"}, {"error": self.key}, {"choices": []},
                       {"choices": [choice, choice]}, {"choices": [{**choice, "finish_reason": "length"}]}):
            self.load({**self.record, **update})
            self.rejected()
        for change in ({"role": "user"}, {"content": ""}, {"content": self.key}, {"content": "x" * 100001},
                       {"refusal": "yes"}, {"tool_calls": [{}]}):
            modified = {**choice, "message": {**choice["message"], **change}}
            self.load({**self.record, "choices": [modified]})
            self.rejected()

    def test_rejects_bad_usage_and_missing_tokens(self):
        for change in ({"prompt_tokens": 4097}, {"completion_tokens": 769}, {"completion_tokens": True},
                       {"total_tokens": 23}, {"prompt_tokens": 0}, {"total_tokens": 25.0}):
            self.load({**self.record, "usage": {**self.record["usage"], **change}})
            self.rejected()
        self.load({**self.record, "usage": {}})
        self.rejected()

    def test_malformed_or_oversized_envelope(self):
        self.response.length = MAX_BYTES + 1
        self.rejected()
        self.response.read.assert_not_called()
        self.response.length = None
        self.response.read.return_value = b" " * (MAX_BYTES + 1)
        self.rejected()
        self.load(self.record)
        self.response.length += 2
        self.rejected()
        for raw in (b"{", b"\xff", b'{"a":NaN}', b'{"model":"other",' + json.dumps(self.record).encode()[1:]):
            self.load(raw)
            self.rejected()

    def test_local_input_validation_precedes_transport(self):
        for port, alias, key in ((0, self.alias, self.key), (65536, self.alias, self.key),
                                 (True, self.alias, self.key), (3, "", self.key),
                                 (3, self.alias, ""), (3, self.alias, "bad\r\nheader")):
            with self.assertRaises(DistilError):
                VpsModel(port, alias, key)
        for prompt, schema in (("", self.schema), ("test", None), ("test", {"type": "array"})):
            with self.assertRaises(DistilError):
                self.model(prompt, schema)
        self.connect.assert_not_called()
