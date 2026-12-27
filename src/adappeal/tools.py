"""The checks the agent can choose from. Each returns facts only, never a verdict."""

from __future__ import annotations

import re

from .cases import Case
from .policies import ROOT, match_reason, search, table

MISSING = "NOT PROVIDED"
WHY = {"why": {"type": "string", "description": "One short sentence: why this check is the most useful next step"}}


def _tool(name: str, text: str, props: dict | None = None, need: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "name": name,
        "description": text,
        "parameters": {"type": "object", "properties": WHY | (props or {}), "required": ["why"] + (need or [])},
    }


CHECKS = [
    _tool(
        "look_up_policy",
        "Find rules in the policy table by the reason Google showed, or by a description of the problem. "
        "Returns what to check, what counts as evidence and the allowed next step.",
        {"query": {"type": "string"}},
        ["query"],
    ),
    _tool("read_ad", "Read the ad text and a description of its image or video."),
    _tool("read_landing_page", "Read what the landing page or app shows, and how it responds."),
    _tool("compare_ad_with_page", "List words and numbers in the ad that do not appear on the page."),
    _tool("check_trademarks", "Search the trademark register for words used in the ad."),
    _tool("check_account", "See account status, licences, certificates and verification."),
    _tool("check_targeting", "See target countries, ages and audience types."),
    _tool("recent_changes", "See what was changed recently. Needed before any appeal, because an appeal must say what changed."),
    _tool("past_rejections", "See earlier rejections of this ad and what was done."),
]
FINISH = {
    "type": "function",
    "name": "finish",
    "description": "Give the result once the evidence is enough, or when it cannot be found.",
    "parameters": {
        "type": "object",
        "properties": {
            "policy_id": {
                "type": "string",
                "description": "Id of the real cause. For no_problem, the rule Google named. Empty only if none fits",
            },
            "finding": {"type": "string", "enum": ["problem_confirmed", "no_problem", "not_enough_info"]},
            "explanation": {"type": "string", "description": "The likely cause in two or three simple sentences"},
            "evidence": {"type": "array", "items": {"type": "string"}, "description": "Exact words copied from the check results"},
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            "other_policy_ids": {"type": "array", "items": {"type": "string"}, "description": "Other rules that are also broken"},
            "corrected_ad_text": {"type": "string", "description": "Only if the ad text needs to change. Use only facts from the ad or page"},
            "fix_list": {"type": "array", "items": {"type": "string"}, "description": "What the advertiser must change, step by step"},
        },
        "required": ["policy_id", "finding", "explanation", "evidence", "confidence"],
    },
}


def _show(value: str | None) -> str:
    return MISSING if value is None else value


def _policy(query: str) -> str:
    ids, note = match_reason(query), "Exact match."
    if not ids:
        ids, note = search(query), "No rule has this exact name. Closest rules by wording, which may not be the cause:"
    if not ids:
        return "NOT IN THE TABLE. No rule matches."
    lines = [note]
    for k in ids[:30]:
        r = table()[k]
        lines.append(
            f"[{k}] {r['sub_policy']} ({r['policy']}): {r['summary']} Check: {r['what_to_check']}. Look at: {r['where_to_look']}. "
            f"Evidence: {r['evidence']}. Next step allowed: {r['next_step']}."
        )
    return "\n".join(lines)


def _compare(case: Case) -> str:
    ad, page = case.seen["ad_text"], case.seen["page"]
    if ad is None or page is None:
        return MISSING
    small = {"with", "from", "your", "this", "that", "every", "into", "them", "they", "have", "address", "display", "field"}
    words = [w for w in dict.fromkeys(re.findall(r"\$?\d[\d.,%]*|[a-z]{4,}", ad.lower())) if w not in small and w.rstrip("s") not in page.lower()]
    return "In the ad but not on the page: " + (", ".join(words) or "nothing") + ". A missing word is not always a problem."


def _trademarks(case: Case) -> str:
    if case.seen["ad_text"] is None:
        return MISSING
    hits = []
    for line in (ROOT / "data/trademark_register.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and re.search(rf"\b{re.escape(line.split(' | ')[0])}\b", case.seen["ad_text"], re.I):
            hits.append(line)
    return "Found in the register: " + "; ".join(hits) if hits else "No word in the ad was found. This does not prove that a word is free to use."


def run_tool(name: str, args: dict, case: Case) -> str:
    seen = case.seen
    if name == "look_up_policy":
        return _policy(str(args.get("query", "")))
    if name == "read_ad":
        return f"Ad text: {_show(seen['ad_text'])}\nImage or video: {_show(seen['media'])}"
    if name == "read_landing_page":
        return _show(seen["page"])
    if name == "compare_ad_with_page":
        return _compare(case)
    if name == "check_trademarks":
        return _trademarks(case)
    simple = {"check_account": "account", "check_targeting": "targeting", "recent_changes": "changes", "past_rejections": "past"}
    if name in simple:
        return _show(seen[simple[name]])
    return "There is no such check."
