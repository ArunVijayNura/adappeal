"""A small client for Google's Gemini Interactions API. No extra library, so every step can be explained."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from .policies import ROOT

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-helium"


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
    def __init__(self, model: str = "", key: str = "", gap: float = 0.0):
        self.model, self._key, self.gap = model or os.environ.get("GEMINI_MODEL", MODEL), key or load_key(), gap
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

    def _post(self, body: dict) -> dict:
        for attempt in range(6):
            time.sleep(self.gap)
            req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": self._key})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                text = e.read().decode(errors="replace").replace(self._key, "[key]")
                if e.code == 429 and re.search(r"per ?day", text, re.I):
                    raise DailyLimit(text[:300]) from None
                if e.code not in (429, 500, 502, 503, 504) or attempt == 5:
                    raise RuntimeError(f"Gemini error {e.code}: {text[:400]}") from None
                wait = re.search(r"retry in ([\d.]+)s", text)
                time.sleep(min(float(wait[1]) + 1 if wait else 2**attempt * 2, 65))
            except (urllib.error.URLError, TimeoutError):
                if attempt == 5:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("Gemini did not answer.")
