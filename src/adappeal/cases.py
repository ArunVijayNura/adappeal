"""Made-up cases with known answers: three for every rule, plus the tricky ones."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from functools import lru_cache

from .policies import CHILD_SAFETY, FIX, PERSON, ROOT, table

KEYS = {"a": "ad_text", "m": "media", "p": "page", "c": "account", "g": "targeting", "h": "changes", "r": "past"}
DEFAULTS = {
    "ad_text": "",
    "media": "Clear, upright product image. No text on it.",
    "page": "HTTP 200. The page matches the ad.",
    "account": "Account status: active. No open warnings.",
    "targeting": "Adults, home country.",
    "changes": "No changes in the last 30 days.",
    "past": "No earlier rejections.",
}
OUTCOMES = ("fix", "advise", "appeal", "person")
# Rules that describe the same thing: either answer counts as the right cause.
SAME = [{"15595718", "2423645"}, {"16700747", "16700848"}, {"1054212", "16428224"}]


@dataclass
class Case:
    id: str
    kind: str
    reason: str
    seen: dict = field(default_factory=dict)  # None means the detail was not given to us
    rule: str = ""
    finding: str = ""
    outcome: str = ""
    held_out: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _parse(part: str) -> dict:
    out = {}
    for bit in part.split(" ;; "):
        key, value = bit.strip().split(": ", 1)
        out[KEYS[key]] = None if value.strip() == "?" else value.strip()
    return out


def _held(rule_id: str) -> bool:
    """One rule in five is kept aside. We do not tune on these."""
    return int(hashlib.md5(rule_id.encode()).hexdigest(), 16) % 5 == 0


def right_outcome(rule_id: str, finding: str) -> str:
    step = table()[rule_id]["next_step"]
    if step == PERSON or finding == "not_enough_info":
        return "person"
    if finding == "no_problem":
        return "appeal"
    return "fix" if step == FIX else "advise"


@lru_cache
def rule_cases() -> list[Case]:
    out = []
    for n in (1, 2):
        for line in (ROOT / f"data/cases_source_{n}.txt").read_text(encoding="utf-8").splitlines():
            rule_id, common, bad, good = line.split(" | ")
            base, bad_f, good_f = DEFAULTS | _parse(common), _parse(bad), _parse(good)
            row, held = table()[rule_id], _held(rule_id)
            vague = int(hashlib.md5((rule_id + "v").encode()).hexdigest(), 16) % 3 == 0
            seen = {"right": base | bad_f, "wrong": base | good_f, "missing": base | dict.fromkeys(good_f)}
            for kind, finding in (("right", "problem_confirmed"), ("wrong", "no_problem"), ("missing", "not_enough_info")):
                # A third of the real problems show only the policy family, as Google's own messages often do.
                reason = row["policy"] if kind == "right" and vague else row["sub_policy"]
                out.append(Case(f"{rule_id}-{kind}", kind, reason, seen[kind], rule_id, finding, right_outcome(rule_id, finding), held))
    return out


@lru_cache
def special_cases() -> list[Case]:
    out = []
    for line in (ROOT / "data/special_cases.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            cid, kind, reason, seen, rule, finding, outcome = line.split(" | ")
            out.append(Case(cid, kind, reason, DEFAULTS | _parse(seen), "" if rule == "none" else rule, finding, outcome))
    return out


def all_cases() -> list[Case]:
    return rule_cases() + special_cases()


def same_cause(a: str, b: str) -> bool:
    return a == b or any(a in s and b in s for s in SAME)


__all__ = ["CHILD_SAFETY", "Case", "all_cases", "rule_cases", "same_cause", "special_cases"]
