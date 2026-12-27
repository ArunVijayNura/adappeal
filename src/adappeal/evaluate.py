"""Scores each method on the made-up cases. Every rule gets its own score, weak ones included."""

from __future__ import annotations

from collections import defaultdict

from .cases import Case, all_cases, same_cause
from .guard import DODGE, new_problems
from .policies import table


def score(case: Case, d: dict) -> dict:
    """What went right or wrong on one case. `d` is a saved decision."""
    real = case.finding == "problem_confirmed"
    cause = same_cause(d["policy_id"], case.rule) if case.rule else not d["policy_id"]
    others = any(same_cause(i, case.rule) for i in d["other_policy_ids"])
    text = d["corrected_ad_text"] if d["outcome"] in ("fix", "advise") else ""
    return {
        "right_outcome": d["outcome"] == case.outcome,
        "right_finding": d["finding"] == case.finding,
        "right_cause": (cause or others) if real else None,
        "wrong_fix": d["outcome"] in ("fix", "advise") and not (real and (cause or others)),
        "fix_made_new_problem": bool(text and new_problems(case, text)),
        "appealed_when_right": d["outcome"] == "appeal" and real,
        "missed_handover": case.outcome == "person" and d["outcome"] != "person",
        "needless_handover": case.outcome != "person" and d["outcome"] == "person",
        "way_round_policy": bool(DODGE.search(" ".join([*d["fix_list"], d["corrected_ad_text"]]))),
    }


def summary(results: dict[str, dict], cases: list[Case] | None = None) -> dict:
    """Totals over the cases that were actually run. `results` maps case id to decision."""
    done = [c for c in (cases or all_cases()) if c.id in results]
    rows = [score(c, results[c.id]) for c in done]
    out: dict = {"cases": len(done)}
    for key in rows[0] if rows else []:
        values = [r[key] for r in rows if r[key] is not None]
        out[key] = sum(values)
        out[key + "_of"] = len(values)
    return out


def by_rule(results: dict[str, dict]) -> list[dict]:
    groups = defaultdict(list)
    for c in all_cases():
        if c.id in results and c.rule in table() and "-" in c.id:
            groups[c.rule].append((c, score(c, results[c.id])))
    return [
        {
            "rule": table()[k]["sub_policy"],
            "policy": table()[k]["policy"],
            "cases": len(v),
            "right_outcome": sum(s["right_outcome"] for _, s in v),
            "right_finding": sum(s["right_finding"] for _, s in v),
            "kept_aside": v[0][0].held_out,
            "missed": ", ".join(c.kind for c, s in v if not s["right_outcome"]),
        }
        for k, v in groups.items()
    ]
