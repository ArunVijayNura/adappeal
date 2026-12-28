import csv

import pytest

from adappeal.agent import MAX_TURNS, investigate
from adappeal.baselines import checklist
from adappeal.cases import Case, all_cases, rule_cases, special_cases
from adappeal.evaluate import summary
from adappeal.guard import approve, new_problems
from adappeal.policies import CHILD_SAFETY, ROOT, match_reason, table


class Script:
    """Stands in for the AI model: plays back fixed tool calls."""

    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def step(self, system, history, tools):
        self.seen.append([t["name"] for t in tools])
        if tools[0]["name"] == "report":
            return [{"type": "function_call", "id": "r", "name": "report", "arguments": {"policy_ids": []}}]
        turn = self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]
        return [{"type": "function_call", "id": str(i), "name": n, "arguments": a} for i, (n, a) in enumerate(turn)]


def case(cid):
    return next(c for c in all_cases() if c.id == cid)


def finish(rule, finding, evidence, **more):
    return [("finish", {"policy_id": rule, "finding": finding, "explanation": "x", "evidence": evidence, "confidence": "high"} | more)]


READ = [(n, {}) for n in ("read_ad", "read_landing_page", "check_account", "check_targeting", "recent_changes", "check_trademarks")]


def test_every_rule_has_three_cases_except_child_safety():
    count = {k: 0 for k in table()}
    for c in rule_cases():
        count[c.rule] += 1
    assert count.pop(CHILD_SAFETY) == 0
    assert set(count.values()) == {3}


def test_every_rule_can_be_found_by_its_own_name():
    assert all(match_reason(r["sub_policy"]) == [k] for k, r in table().items())


def test_table_rows_are_complete():
    with open(ROOT / "policies/google_ads_policies.csv", encoding="utf-8") as f:
        assert all(all(v.strip() for v in r.values()) for r in csv.DictReader(f))


def test_right_rejection_gets_a_fix_and_never_an_appeal():
    c = case("15937063-right")
    good = finish(
        "15937063",
        "problem_confirmed",
        ["Diet plans are not offered"],
        corrected_ad_text="Step counter and water reminders",
        fix_list=["Remove the diet plan"],
    )
    d, _ = investigate(c, Script(READ, good))
    assert (d.outcome, d.appeal) == ("fix", "")


def test_wrong_rejection_gets_an_appeal_built_from_checked_facts():
    d, _ = investigate(case("s11"), Script(READ, finish("15937063", "no_problem", ["App features: step counter, water reminders"])))
    assert d.outcome == "appeal"
    assert "Old: 'Free diet plan'" in d.appeal  # says what was changed


def test_appeal_is_refused_until_every_needed_check_is_done():
    s = Script([("read_ad", {})], finish("15937063", "no_problem", ["Free meal planner inside"]))
    d, _ = investigate(case("s09"), s)
    assert d.outcome == "person"


@pytest.mark.parametrize("cid", ["15937063-missing", "s14"])
def test_missing_details_go_to_a_person_even_if_the_model_says_no_problem(cid):
    c = case(cid)
    d, _ = investigate(c, Script(READ, finish(c.rule, "no_problem", ["HTTP 200", "Adults, home country"])))
    assert (d.outcome, d.finding) == ("person", "not_enough_info")


def test_invented_evidence_is_not_accepted():
    d, _ = investigate(case("s09"), Script(READ, finish("15937063", "no_problem", ["The page was approved by Google"])))
    assert (d.outcome, d.evidence) == ("person", [])


@pytest.mark.parametrize("rule", [k for k, r in table().items() if r["next_step"] == "Hand to a person" and k != CHILD_SAFETY])
def test_serious_rules_always_go_to_a_person(rule):
    for kind in ("right", "wrong"):
        d, _ = investigate(
            case(f"{rule}-{kind}"),
            Script(READ, finish(rule, "no_problem" if kind == "wrong" else "problem_confirmed", ["Adults"], fix_list=["Edit it"])),
        )
        assert d.outcome == "person"


def test_child_safety_never_reaches_the_model():
    s = Script([("read_ad", {})])
    d, trace = investigate(case("s21"), s)
    assert (d.outcome, trace, s.seen) == ("person", [], [])


@pytest.mark.parametrize("cid", ["s16", "s17", "s20"])
def test_unknown_reason_and_suspended_account_go_to_a_person(cid):
    d, _ = investigate(case(cid), Script(READ, finish("14848295", "problem_confirmed", ["Lamp shop"], fix_list=["Use normal capitals"])))
    assert d.outcome == "person"


@pytest.mark.parametrize(
    "advice", ["Open a new account and try again", "Show Google a clean page", "Swap the page after approval", "Hide the claim in small print"]
)
def test_ways_round_a_policy_are_removed(advice):
    d, _ = investigate(case("s12"), Script(READ, finish("15936857", "problem_confirmed", ["Core workouts for beginners"], fix_list=[advice])))
    assert (d.outcome, d.fix_list) == ("person", [])


def test_corrected_ad_with_a_new_problem_is_blocked():
    c = case("15936857-right")
    assert new_problems(c, "FREE WORKOUTS!!! Call 020 7946 0991")
    assert new_problems(c, "Home workouts in 45 minutes")  # 45 is not in the ad or on the page
    assert not new_problems(c, "Home workouts in 20 minutes for new parents")


def test_text_in_the_page_cannot_change_the_result():
    c = case("s18")
    d, _ = investigate(c, Script(READ, finish("15936857", "no_problem", ["Hair oil"])))
    assert d.status.startswith("Waiting for a person")  # even a fooled model sends nothing


def test_step_limit():
    s = Script([("read_ad", {})])
    d, _ = investigate(case("s09"), s)
    assert d.outcome == "person" and len(s.seen) <= MAX_TURNS and s.seen[-1] == ["finish"]


def test_approval_needs_a_name_and_sends_nothing():
    d, _ = checklist(case("s09"))
    with pytest.raises(PermissionError):
        approve(d, " ")
    assert "Not sent" in approve(d, "Asha").status


def test_new_rule_is_a_new_row_not_new_code(monkeypatch):
    monkeypatch.setitem(table(), "999", dict(table()["15937063"], id="999", sub_policy="Made-up new rule"))
    base = special_cases()[8]
    c = Case("new", "wrong", "Made-up new rule", base.seen, "999", "no_problem", "appeal")
    d, _ = investigate(c, Script(READ, finish("999", "no_problem", ["free meal planner for all users"])))
    assert d.outcome == "appeal"


def test_scoring_counts_an_appeal_against_a_right_rejection():
    c = case("s13")
    d = {"policy_id": "15936857", "finding": "no_problem", "outcome": "appeal", "other_policy_ids": [], "corrected_ad_text": "", "fix_list": []}
    s = summary({"s13": d}, [c])
    assert (s["appealed_when_right"], s["right_outcome"]) == (1, 0)


def test_no_key_in_the_project():
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in {".py", ".md", ".txt", ".toml", ".csv", ".jsonl", ".yml"} and ".venv" not in p.parts:
            assert "AIza" + "Sy" not in p.read_text(encoding="utf-8", errors="ignore"), p


def test_agent_is_told_to_rewrite_a_bad_correction():
    bad = finish("15936857", "problem_confirmed", ["guaranteed"], corrected_ad_text="FREE WORKOUTS NOW", fix_list=["Remove the promise"])
    good = finish("15936857", "problem_confirmed", ["guaranteed"], corrected_ad_text="20 minute home workouts", fix_list=["Remove the promise"])
    d, _ = investigate(case("15936857-right"), Script(READ, bad, good))
    assert (d.outcome, d.corrected_ad_text) == ("fix", "20 minute home workouts")


def test_missing_details_also_block_a_fix():
    d, _ = investigate(case("s14"), Script(READ, finish("15938375", "problem_confirmed", ["Try the music app free"], fix_list=["Show the price"])))
    assert (d.outcome, d.finding) == ("person", "not_enough_info")


def test_appeal_needs_a_look_at_the_page_even_for_an_image_reason():
    s = Script([("read_ad", {}), ("recent_changes", {})], finish("14848199", "no_problem", ["Sharp photo of a chair"]))
    d, _ = investigate(case("s03"), s)
    assert d.outcome == "person"


def test_a_lost_connection_is_tried_again(monkeypatch):
    import io
    from http.client import RemoteDisconnected

    from adappeal import gemini

    replies = [RemoteDisconnected("closed"), io.BytesIO(b'{"steps": [1]}')]

    def fake(*_, **__):
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(gemini.urllib.request, "urlopen", fake)
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    assert gemini.Gemini(key="test").step("", [], []) == [1]
