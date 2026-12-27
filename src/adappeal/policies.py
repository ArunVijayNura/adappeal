"""The policy table. The agent is driven by these rows: a new rule is a new row, not new code."""

from __future__ import annotations

import csv
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX, ADVISE, PERSON = "Fix and resubmit", "Advise only", "Hand to a person"
CHILD_SAFETY = "16520034"
# Which tool shows each place named in the table.
TOOL_FOR = {
    "Ad text": "read_ad",
    "Image or video": "read_ad",
    "Landing page or app": "read_landing_page",
    "Account and approvals": "check_account",
    "Targeting and country": "check_targeting",
}
STOP = {"and", "or", "in", "of", "for", "the", "to", "ads", "ad", "a", "policy", "requirements"}


def _words(text: str) -> set[str]:
    text = text.lower().replace("ize", "ise").replace("ization", "isation").replace("zation", "sation")
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9%]+", text)} - STOP


@lru_cache
def table() -> dict[str, dict]:
    with open(ROOT / "policies/google_ads_policies.csv", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


@lru_cache
def screen_words() -> dict[str, re.Pattern]:
    out = {}
    for line in (ROOT / "policies/screen_words.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            key, pattern = line.split(" | ", 1)
            out[key] = re.compile(pattern, re.I)
    return out


def match_reason(reason: str) -> list[str]:
    """Rules whose name, or policy family, is the reason Google showed. Empty means it is not in the table."""
    want = _words(reason)
    if not want:
        return []
    exact = [k for k, r in table().items() if r["sub_policy"].lower() == reason.strip().lower()]
    exact = exact or [k for k, r in table().items() if _words(r["sub_policy"]) == want]
    return exact or [k for k, r in table().items() if _words(r["policy"]) == want]


def search(query: str, limit: int = 6) -> list[str]:
    """Closest rules by shared words. Used when the reason may be misleading."""
    want = _words(query)
    scored = []
    for k, r in table().items():
        name, rest = _words(r["sub_policy"]), _words(f"{r['policy']} {r['summary']} {r['what_to_check']} {r['common_causes']}")
        score = 3 * len(want & name) + len(want & rest)
        if score:
            scored.append((-score, k))
    return [k for _, k in sorted(scored)[:limit]]


def required_tools(rule_id: str) -> set[str]:
    """Checks that must be done before the agent may say 'no problem found'."""
    need = {TOOL_FOR[p] for p in table()[rule_id]["where_to_look"].split("; ") if p in TOOL_FOR}
    if rule_id == "6118":
        need.add("check_trademarks")
    return need


def screen(text: str) -> set[str]:
    """Ad-text rules whose warning words appear in a text. Rules for one field or for account settings do not apply to every ad text."""
    skip = {"Personalised advertising", "Ad format requirements"}
    rows = table()
    return {
        k
        for k, p in screen_words().items()
        if "Ad text" in rows[k]["where_to_look"] and rows[k]["policy"] not in skip and k != "14847993" and p.search(text)
    }
