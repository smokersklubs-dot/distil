"""One local, non-streaming Ollama request per business trial."""
import http.client
import json
from contextlib import closing

from distil_engine.core import DistilError, canonical, check_text

MODEL = "qwen3:14b"
MAX_BYTES = 2_000_000
TIMEOUT = 300
RECEIPT_LIMITS = {"prompt_eval_count": 4096, "eval_count": 768, "total_duration": 2**63 - 1}


def valid_receipt(obj):
    """Ollama token counts and total duration in nanoseconds, without prompt or output."""
    return (isinstance(obj, dict) and obj.keys() == RECEIPT_LIMITS.keys()
            and all(type(obj[k]) is int and 0 < obj[k] <= limit for k, limit in RECEIPT_LIMITS.items()))


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise DistilError("Ambiguous Ollama response")
        result[key] = value
    return result


def _reject_constant(_):
    raise DistilError("Invalid Ollama number")


class BusinessModel:
    def __init__(self, name):
        if name != MODEL:
            raise DistilError("Business trials require qwen3:14b")
        self.receipt = {}

    def __call__(self, prompt, response_format=None):
        # A failed request must never inherit the preceding trial's receipt.
        self.receipt = {}
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 120_000:
            raise DistilError("Invalid business prompt")
        payload = {"model": MODEL, "prompt": prompt, "stream": False, "think": False,
                   "options": {"num_predict": 768, "num_ctx": 4096, "temperature": 0}}
        if response_format is not None:
            if not isinstance(response_format, dict) and response_format != "json":
                raise DistilError("Invalid business response format")
            payload["format"] = response_format
        body = canonical(payload).encode()
        if len(body) > MAX_BYTES:
            raise DistilError("Oversized Ollama request")

        # Direct HTTPConnection ignores environment proxies, performs no redirects
        # and makes no follow-up request after an error, timeout or truncation.
        with closing(http.client.HTTPConnection("127.0.0.1", 11434, timeout=TIMEOUT)) as conn:
            conn.request("POST", "/api/generate", body=body, headers={"Content-Type": "application/json"})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise DistilError("Ollama request failed")
                size = response.length
                if size is not None and not 0 < size <= MAX_BYTES:
                    raise DistilError("Invalid Ollama response size")
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES or (size is not None and len(raw) != size):
                    raise DistilError("Oversized or incomplete Ollama response")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_reject_constant)
        except (UnicodeError, ValueError, RecursionError):
            raise DistilError("Malformed Ollama response") from None
        if (not isinstance(data, dict) or "error" in data or data.get("model") != MODEL
                or data.get("done") is not True or data.get("done_reason") != "stop"):
            raise DistilError("Wrong model or incomplete Ollama generation")
        receipt = {key: data.get(key) for key in RECEIPT_LIMITS}
        if not valid_receipt(receipt):
            raise DistilError("Invalid Ollama generation receipt")
        text = check_text(data.get("response"), 100_000)
        self.receipt = receipt
        return text
