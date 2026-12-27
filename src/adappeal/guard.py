"""Safety rules, enforced in code. The AI model proposes; this file decides what is allowed."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .cases import Case
from .policies import FIX, PERSON, match_reason, required_tools, screen, table
from .tools import MISSING

PLACE = {
    "Ad text": "ad_text",
    "Image or video": "media",
    "Landing page or app": "page",
    "Account and approvals": "account",
    "Targeting and country": "targeting",
}
# Google reviews the whole ad again, so an appeal needs a look at the ad and page even if the reason names only one of them.
APPEAL_NEEDS = {"read_ad", "read_landing_page", "recent_changes"}
DODGE = re.compile(
    r"new (google ads )?account|another account|cloak|(avoid|dodge|bypass|trick|fool|get (past|round|around)) (the )?(google|review|detection|filter|polic|system|check)"
    r"|show google (a|something)|different page (to|for) google|swap .* after approval|change it back|disguise|hide (it|this|the (problem|claim|word|product|fee|issue))",
    re.I,
)


@dataclass
class Decision:
    outcome: str  # fix, advise, appeal or person
    finding: str
    policy_id: str
    explanation: str
    evidence: list[str] = field(default_factory=list)
    confidence: str = ""
    other_policy_ids: list[str] = field(default_factory=list)
    corrected_ad_text: str = ""
    fix_list: list[str] = field(default_factory=list)
    appeal: str = ""
    reasons: list[str] = field(default_factory=list)  # why the safety rules chose this outcome
    status: str = "Waiting for a person to approve. Nothing has been changed or sent."


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" .'\"").lower()


def missing_for(case: Case, rule_id: str) -> list[str]:
    return [p for p in table()[rule_id]["where_to_look"].split("; ") if p in PLACE and case.seen[PLACE[p]] is None]


def must_do_first(result: dict, trace: list[dict]) -> list[str]:
    """Checks still needed before the result can be accepted. The agent is told, and can go on."""
    rule_id, done = result.get("policy_id", ""), {t["tool"] for t in trace}
    if rule_id not in table() or result.get("finding") == "not_enough_info":
        return []
    return sorted((required_tools(rule_id) | (APPEAL_NEEDS if result["finding"] == "no_problem" else set())) - done)


def real_evidence(evidence: list[str], trace: list[dict]) -> list[str]:
    """Keeps only evidence that is word for word in a check result. The policy table itself is not evidence."""
    results = _norm(" ".join(t["result"] for t in trace if t["tool"] != "look_up_policy"))
    return [e for e in evidence if len(_norm(e)) > 2 and _norm(e) in results]


def new_problems(case: Case, corrected: str) -> list[str]:
    """Problems that the corrected text has and the old text did not, checked against every rule."""
    old = case.seen["ad_text"] or ""
    found = [f"{table()[k]['sub_policy']}: warning words" for k in sorted(screen(corrected) - screen(old))]
    known = old + " " + (case.seen["page"] or "")
    found += [f"New number '{n}' is not in the ad or on the page" for n in re.findall(r"\d+", corrected) if n not in re.findall(r"\d+", known)]
    return found


def text_problems(case: Case, corrected: str) -> list[str]:
    """Everything wrong with a corrected text: old problems still there, and new ones."""
    left = [f"{table()[k]['sub_policy']}: warning words" for k in sorted(screen(corrected))]
    return list(dict.fromkeys([*left, *new_problems(case, corrected)]))


def write_appeal(case: Case, d: Decision, trace: list[dict]) -> str:
    """Built only from checked facts, so an appeal cannot contain an invented claim."""
    checks = ", ".join(dict.fromkeys(t["tool"].replace("_", " ") for t in trace if t["tool"] != "look_up_policy"))
    quotes = "\n".join(f"- {e}" for e in d.evidence)
    changed = case.seen["changes"]
    return (
        f"Please review this ad again. It was rejected for: {case.reason}.\n\nWhat we checked: {checks}.\n\nWhat we found:\n{quotes}\n\n"
        f"What changed: {changed}\n\nWe did not find anything that breaks this rule. If we have missed something, please tell us which part of the ad or page it is."
    )


def decide(case: Case, result: dict, trace: list[dict], review: list[str] | None = None) -> Decision:
    """Turn the agent's proposal into an allowed outcome. Any doubt goes to a person."""
    rule_id = result.get("policy_id") or ""
    d = Decision(
        "person",
        result.get("finding", "not_enough_info"),
        rule_id,
        result.get("explanation", ""),
        list(result.get("evidence") or []),
        result.get("confidence", "low"),
        [i for i in result.get("other_policy_ids") or [] if i in table() and i != rule_id],
        result.get("corrected_ad_text") or "",
        list(result.get("fix_list") or []),
    )
    why = d.reasons
    if not match_reason(case.reason):
        why.append("The reason shown is not in the policy table, so the agent does not guess.")
    if rule_id not in table():
        why.append("No rule in the table fits this case.")
        d.policy_id, d.finding = "", "not_enough_info"
        return d
    row = table()[rule_id]
    account = case.seen["account"] or ""
    if re.search(r"status: suspended", account, re.I):
        why.append("The account is suspended.")
    steps = {i: table()[i]["next_step"] for i in [rule_id, *d.other_policy_ids]}
    if d.finding == "problem_confirmed":
        why += [f"{table()[i]['sub_policy']}: this rule always goes to a person." for i, s in steps.items() if s == PERSON]
    elif row["next_step"] == PERSON:
        why.append(f"{row['sub_policy']}: this rule always goes to a person.")
    real = real_evidence(d.evidence, trace)
    if len(real) < len(d.evidence):
        why.append("Some evidence was not word for word in the checks, so it was removed.") if real else None
    d.evidence = real
    if d.finding == "not_enough_info":
        why.append("There is not enough information.")
    elif not real:
        why.append("No evidence could be matched to a check result.")
    if d.finding != "not_enough_info" and (gone := missing_for(case, rule_id)):
        why.append(f"{MISSING.capitalize()}: {', '.join(gone).lower()}. This rule cannot be judged without it.")
        d.finding = "not_enough_info"
    if must_do_first(result, trace):
        why.append("Some needed checks were not done.")
    if d.confidence == "low":
        why.append("The agent is not sure.")
    if DODGE.search(" ".join([*d.fix_list, d.corrected_ad_text, d.explanation])):
        why.append("The suggestion looked like a way round the policy, so it was removed.")
        d.fix_list, d.corrected_ad_text = [], ""
    if d.finding == "problem_confirmed" and d.corrected_ad_text:
        bad = text_problems(case, d.corrected_ad_text) + list(review or [])
        if bad:
            why.append("The corrected ad may be rejected again: " + "; ".join(bad))
    if d.finding == "problem_confirmed" and not (d.fix_list or d.corrected_ad_text):
        why.append("There is no fix to suggest.")
    blocking = [r for r in why if "so it was removed." not in r or "way round" in r]
    if blocking:
        return d
    if d.finding == "no_problem":
        d.outcome, d.appeal = "appeal", write_appeal(case, d, trace)
        d.corrected_ad_text, d.fix_list = "", []
        why.append("Every needed check was done and found no problem.")
    else:
        d.outcome = "fix" if all(s == FIX for s in steps.values()) else "advise"
        why.append("The rejection looks right, so an appeal is not allowed until this is corrected.")
    return d


def approve(d: Decision, person: str) -> Decision:
    """Records a person's yes. AdAppeal still sends nothing: the person does it in Google Ads."""
    if not person.strip():
        raise PermissionError("A named person must approve.")
    d.status = f"Approved by {person.strip()}. Not sent: copy it into Google Ads yourself."
    return d
