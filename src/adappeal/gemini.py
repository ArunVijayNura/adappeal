"""A small client for Google's Gemini Interactions API. No extra library, so every step can be explained."""

from __future__ import annotations

import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.request

from .policies import ROOT

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.5-flash-lite"


def _secure() -> ssl.SSLContext:
    """Some Macs have no certificate list for Python. certifi supplies one. Checking is never switched off."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class DailyLimit(RuntimeError):
    """The free daily limit is used up. Saved results are kept, so a run can go on later."""


def load_key() -> str:
    """Reads the key from the environment or from a private .env file that git ignores."""
    key, env = os.environ.get("GEMINI_API_KEY", ""), ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("GEMINI_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    return key


class Gemini:
    def __init__(self, model: str = "", key: str = "", per_minute: int = 14):
        self.model, self._key = model or os.environ.get("GEMINI_MODEL", MODEL), key or load_key()
        self._gap, self._next, self._lock = 60 / per_minute, 0.0, threading.Lock()
        self._tls = _secure()
        self.calls = self.tokens_in = self.tokens_out = 0
        if not self._key:
            raise RuntimeError("No GEMINI_API_KEY found. Add it to the .env file.")

    def step(self, system: str, history: list[dict], tools: list[dict]) -> list[dict]:
        """One turn. The model must choose one or more tools."""
        body = {
            "model": self.model,
            "store": False,
            "system_instruction": system,
            "input": history,
            "tools": tools,
            "generation_config": {"tool_choice": "any"},
        }
        data = self._post(body)
        usage = data.get("usage") or {}
        self.calls += 1
        self.tokens_in += usage.get("total_input_tokens") or 0
        self.tokens_out += (usage.get("total_output_tokens") or 0) + (usage.get("total_thought_tokens") or 0)
        return data.get("steps") or []

    def _wait(self) -> None:
        """Spaces calls out so we stay under the free limit of 15 a minute."""
        with self._lock:
            now = time.time()
            at = max(now, self._next)
            self._next = at + self._gap
        time.sleep(at - now)

    def _post(self, body: dict) -> dict:
        for attempt in range(6):
            self._wait()
            req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": self._key})
            try:
                with urllib.request.urlopen(req, timeout=40, context=self._tls) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                text = e.read().decode(errors="replace").replace(self._key, "[key]")
                if e.code == 429 and re.search(r"per.?day|daily", text, re.I):
                    raise DailyLimit(text[:300]) from None
                if e.code not in (429, 500, 502, 503, 504) or attempt == 5:
                    raise RuntimeError(f"Gemini error {e.code}: {text[:400]}") from None
                wait = re.search(r"retry in ([\d.]+)s", text)
                time.sleep(min(float(wait[1]) + 1 if wait else 2**attempt * 2, 65))
            except OSError as e:  # lost connection or timeout
                if attempt == 5 or isinstance(getattr(e, "reason", None), ssl.SSLError):
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("Gemini did not answer.")
