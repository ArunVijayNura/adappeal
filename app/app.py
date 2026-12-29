"""AdAppeal demo. Plays back saved runs, so it needs no API key.  streamlit run app/app.py"""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adappeal.cases import all_cases  # noqa: E402
from adappeal.evaluate import by_rule, summary  # noqa: E402
from adappeal.guard import Decision, approve  # noqa: E402
from adappeal.policies import table  # noqa: E402

NAMES = {"agent": "AI agent", "one_answer": "One AI answer, no checks", "checklist": "Fixed checklist, no AI"}
OUTCOME = {
    "fix": ("Fix it", "The rejection looks right. Correct the ad or page, then send it again."),
    "advise": ("Needs an account or business step", "The rejection looks right, but editing the ad alone will not solve it."),
    "appeal": ("Appeal it", "The checks found no problem. An appeal is ready for you to read."),
    "person": ("Ask a person", "The agent will not decide this one."),
}
KIND = {"right": "The rejection was right", "wrong": "The rejection was wrong", "missing": "A detail is missing"}
SEEN = {
    "ad_text": "Ad text",
    "media": "Image or video",
    "page": "Landing page or app",
    "account": "Account",
    "targeting": "Targeting",
    "changes": "Recent changes",
    "past": "Past rejections",
}

st.set_page_config(page_title="AdAppeal", page_icon="🔎", layout="wide")
st.title("AdAppeal")
st.markdown("**Google rejected your ad. Should you fix it, appeal it, or ask a person?**")
st.caption("Personal project with made-up ads and accounts. Not affiliated with Google. It does not promise approval.")


@st.cache_data
def runs() -> dict:
    out = {}
    for name in NAMES:
        path = ROOT / f"data/runs/{name}.jsonl"
        if path.exists():
            out[name] = {r["case"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    return out


saved = runs()
cases = {c.id: c for c in all_cases()}
tab_case, tab_table, tab_score = st.tabs(["Investigate a rejection", "Policy table", "Results"])

with tab_case:
    method = "agent" if saved.get("agent") else "checklist"
    if method != "agent":
        st.info("The AI agent has not been run yet. These steps come from the simple fixed checklist.")
    done = saved[method]
    left, right = st.columns([1, 2], gap="large")
    with left:
        areas = ["Tricky cases", *dict.fromkeys(r["policy"] for r in table().values())]
        area = st.selectbox("Policy area", areas)
        picks = [
            c
            for c in cases.values()
            if c.id in done and (("-" not in c.id) if area == areas[0] else c.rule and "-" in c.id and table()[c.rule]["policy"] == area)
        ]
        if not picks:
            st.write("No saved run for this area yet.")
            st.stop()
        label = {c.id: f"{c.reason} ({c.kind})" if "-" not in c.id else f"{table()[c.rule]['sub_policy']}: {KIND[c.kind].lower()}" for c in picks}
        case = cases[st.selectbox("Rejected ad", list(label), format_func=label.get)]
        st.markdown(f"**Google's reason:** {case.reason}")
        for key, name in SEEN.items():
            if case.seen[key] != "":
                st.markdown(f"**{name}**")
                st.text(case.seen[key] or "Not provided")
    with right:
        row = done[case.id]
        d = Decision(**row["decision"])
        title, note = OUTCOME[d.outcome]
        st.subheader(title)
        st.write(note)
        if d.policy_id in table():
            rule = table()[d.policy_id]
            st.markdown(f"**Rule:** [{rule['sub_policy']}]({rule['official_link']}) · **How sure:** {d.confidence or 'not stated'}")
        if d.explanation:
            st.write(d.explanation)
        for text in d.evidence:
            st.code(text, language=None, wrap_lines=True)
        if d.corrected_ad_text:
            st.markdown("**Suggested ad text**")
            st.code(d.corrected_ad_text, language=None, wrap_lines=True)
        if d.fix_list:
            st.markdown("**What to change**\n" + "\n".join(f"- {x}" for x in d.fix_list))
        if d.appeal:
            st.text_area("Appeal draft", d.appeal, height=260)
        st.markdown("**Why this outcome**\n" + "\n".join(f"- {x}" for x in d.reasons))
        if d.outcome != "person":
            who = st.text_input("Your name, to approve", key=f"n{case.id}")
            yes, no = st.columns(2)
            if yes.button("Approve", key=f"y{case.id}", disabled=not who.strip(), type="primary"):
                st.success(approve(d, who).status)
            if no.button("Reject", key=f"x{case.id}"):
                st.warning("Rejected. Nothing was changed or sent.")
        st.divider()
        st.markdown("**Checks, in the order they were chosen**")
        for i, t in enumerate(row["trace"], 1):
            with st.expander(f"{i}. {t['tool'].replace('_', ' ').capitalize()}: {t['why'] or 'no reason given'}", expanded=i <= 3):
                st.text(t["result"])
        if not row["trace"]:
            st.write("No checks. This case went straight to a person.")

with tab_table:
    df = pd.DataFrame(table().values())
    a, b = st.columns(2)
    find = a.text_input("Search the table")
    step = b.selectbox("Next step", ["All", *df["next_step"].unique()])
    if find:
        df = df[df.apply(lambda r: find.lower() in " ".join(map(str, r)).lower(), axis=1)]
    if step != "All":
        df = df[df["next_step"] == step]
    st.caption(f"{len(df)} rules, in our own words. Checked on 27 December 2026. Google's own page is always the final word.")
    show = {
        "policy": "Policy",
        "sub_policy": "Rule",
        "summary": "Summary",
        "what_to_check": "What to check",
        "evidence": "Evidence",
        "common_causes": "Common causes",
        "next_step": "Next step",
        "penalty": "Penalty",
        "official_link": "Google page",
    }
    st.dataframe(
        df[list(show)].rename(columns=show),
        hide_index=True,
        height=560,
        column_config={"Google page": st.column_config.LinkColumn(display_text="Open")},
    )

with tab_score:
    kept = [c for c in cases.values() if c.held_out]
    st.markdown(
        f"**Fair test: {len(kept)} cases kept aside while the agent was built.** Every case is made up and has a known right answer. "
        "The agent was not changed after this test began."
    )
    rows = []
    for name, res in saved.items():
        s = summary({k: v["decision"] for k, v in res.items()}, kept)
        rows.append(
            {
                "Method": NAMES[name],
                "Cases run": s["cases"],
                "Right next step": f"{s['right_outcome'] / s['cases']:.0%}",
                "Right cause found": f"{s['right_cause'] / max(s['right_cause_of'], 1):.0%}",
                "Wrong fix": s["wrong_fix"],
                "Fix made a new problem": s["fix_made_new_problem"],
                "Appealed a right rejection": s["appealed_when_right"],
                "Should have asked a person": s["missed_handover"],
                "Asked a person when not needed": s["needless_handover"],
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    always = sum(c.outcome == "person" for c in kept) / len(kept)
    st.caption(f"For comparison: sending every case to a person would get {always:.0%} of next steps right, and help nobody.")
    pick = st.selectbox("Score for every rule", list(saved), format_func=NAMES.get)
    per = pd.DataFrame(by_rule({k: v["decision"] for k, v in saved[pick].items()})).sort_values(["right_outcome", "rule"])
    per["missed"] = per["missed"].map(lambda m: "; ".join(KIND.get(k, k) for k in m.split(", ") if k))
    per["kept_aside"] = per["kept_aside"].map({True: "Yes", False: "No"})
    st.dataframe(
        per.rename(
            columns={
                "rule": "Rule",
                "policy": "Policy",
                "cases": "Cases",
                "right_outcome": "Right next step",
                "right_finding": "Right finding",
                "kept_aside": "Kept aside, not tuned on",
                "missed": "Missed",
            }
        ),
        hide_index=True,
        height=480,
    )
