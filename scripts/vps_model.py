"""Authenticated loopback client for a dedicated single-model llama-server."""
import http.client
import json
import re
import time
from contextlib import closing

from distil_engine.core import DistilError, canonical, check_text, digest
from scripts.business_model import MAX_BYTES, valid_receipt


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise DistilError("Ambiguous server response")
        result[key] = value
    return result


def _reject_constant(_):
    raise DistilError("Non-finite number in server response")


class VpsModel:
    """One generation per call. Keep only hashes and numeric receipts."""

    def __init__(self, port: int, alias: str, api_key: str):
        if type(port) is not int or not 1 <= port <= 65535:
            raise DistilError("Invalid local port")
        if not isinstance(alias, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,199}", alias):
            raise DistilError("Invalid model alias")
        if not isinstance(api_key, str) or not re.fullmatch(r"[!-~]{1,2048}", api_key):
            raise DistilError("Invalid local authentication")
        self.port = port
        self.alias = alias
        self._api_key = api_key
        self.receipt = {}
        self.calls = []

    def _request(self, payload=None):
        # The transport never consults proxy settings, follows redirects or retries.
        headers = {"Authorization": "Bearer " + self._api_key}
        method, path, body, timeout = "GET", "/v1/models", None, 5
        if payload is not None:
            method, path, timeout = "POST", "/v1/chat/completions", 900
            headers["Content-Type"] = "application/json"
            body = canonical(payload).encode()
            if len(body) > MAX_BYTES:
                raise DistilError("Oversized generation request")
        try:
            with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)) as conn:
                conn.request(method, path, body=body, headers=headers)
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise DistilError("Local model request refused")
                    size = response.length
                    if size is not None and not 0 < size <= MAX_BYTES:
                        raise DistilError("Invalid local response size")
                    raw = response.read(MAX_BYTES + 1)
                    if len(raw) > MAX_BYTES or (size is not None and len(raw) != size):
                        raise DistilError("Incomplete or oversized local response")
        except TimeoutError:
            raise TimeoutError("Local model timeout") from None
        except (OSError, http.client.HTTPException):
            raise DistilError("Local model transport failure") from None
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_reject_constant)
        except (UnicodeError, ValueError, RecursionError):
            raise DistilError("Malformed local response") from None
        if not isinstance(data, dict) or "error" in data:
            raise DistilError("Local inference unavailable")
        return data

    def ready(self) -> bool:
        """A loading server or a router advertising several models is not ready."""
        try:
            models = self._request().get("data")
        except (DistilError, TimeoutError):
            return False
        return (isinstance(models, list) and len(models) == 1 and
                isinstance(models[0], dict) and models[0].get("id") == self.alias)

    def __call__(self, prompt, response_format):
        # Replace the receipt, never mutate one held by a previous draft.
        self.receipt = {}
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 120_000:
            raise DistilError("Invalid business prompt")
        if not isinstance(response_format, dict) or response_format.get("type") != "object":
            raise DistilError("Expected an object schema")
        payload = {
            "model": self.alias, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 768, "temperature": 0, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "delivery", "strict": True, "schema": response_format}},
        }
        started = time.monotonic_ns()
        data = self._request(payload)
        elapsed = time.monotonic_ns() - started
        choices, usage = data.get("choices"), data.get("usage")
        if (data.get("model") != self.alias or not isinstance(usage, dict)
                or not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict)):
            raise DistilError("Wrong model or invalid completion envelope")
        choice = choices[0]
        message = choice.get("message")
        if (choice.get("finish_reason") != "stop" or not isinstance(message, dict)
                or message.get("role") != "assistant" or message.get("tool_calls") or message.get("refusal")):
            raise DistilError("Incomplete local generation")
        receipt = {"prompt_eval_count": usage.get("prompt_tokens"),
                   "eval_count": usage.get("completion_tokens"), "total_duration": elapsed}
        if not valid_receipt(receipt):
            raise DistilError("Invalid local token counts or timing")
        if "total_tokens" in usage and (type(usage["total_tokens"]) is not int or
                usage["total_tokens"] != receipt["prompt_eval_count"] + receipt["eval_count"]):
            raise DistilError("Inconsistent local token counts")
        text = check_text(message.get("content"), 100_000)
        if self._api_key in text:
            raise DistilError("Unexpected authentication data in local response")
        self.calls.append({"prompt_hash": digest(prompt), "schema_hash": digest(response_format),
                           "raw_hash": digest(text), "receipt": receipt.copy()})
        self.receipt = receipt
        return text
