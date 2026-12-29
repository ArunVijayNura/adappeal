# 🔎 AdAppeal

**Google rejected your ad. Should you fix it, appeal it, or ask a person?** AdAppeal is an AI agent that investigates the rejection, shows its evidence, and proposes one next step. A person approves everything.

**[▶ Try it live](https://adappeal.streamlit.app/)** · [![CI](https://github.com/ArunVijayNura/adappeal/actions/workflows/ci.yml/badge.svg)](https://github.com/ArunVijayNura/adappeal/actions/workflows/ci.yml)

![A rejected ad, the agent's answer and its evidence](docs/img/case.png)

> Every ad, page and account here is made up. Not affiliated with Google. It does not cover every case and cannot promise approval.

## What I found

**On 117 cases the AI agent had never seen, it chose the right next step in 111 (95%). A fixed checklist got 80 (68%).**

| Unseen cases | AI agent | Checklist | One AI answer, no checks |
|---|--:|--:|--:|
| Cases run | 117 | 117 | 114 (3 still to run) |
| Right next step | **111 (95%)** | 80 (68%) | 66 (58%) |
| Appealed when the rejection was right (worst mistake) | **0** | 3 | 1 |
| Suggested a wrong fix | 5 | **3** | 36 |
| Missed a case that needed a person | **0** | **0** | 30 |
| Asked a person when not needed | **1** | 34 | **1** |

The last column is the same AI model, given all the case details at once. It has no checks to choose and no safety rules in code.

These cases cover one rule in five. They were kept aside while the agent was built, and it was not changed after this test began. All cases are made up and follow the same policy table the agent uses, so real rejections could be harder.

### Where the agent lost
- **All 6 misses were ads Google had rejected by mistake.** The agent should have appealed. It suggested changing the ad in 5 and asked a person in 1. It got 25 of 31 such cases right.
- **Personalised ads is its weakest area, with 4 of the 6 misses.** These rules depend on who the ad targets. The agent sometimes judged the wording alone.
- **The checklist made fewer wrong fixes,** mostly because it asks a person far more often.

An earlier trial on 54 other cases scored 48 (89%). Its mistakes were used to improve the agent, so it is not a fair score.

## How it works
1. You give it the rejection reason, the ad, the landing page and basic account facts.
2. The AI picks which checks to run, such as reading the page or comparing it with the ad.
3. It names the likely cause, using words copied exactly from those checks.
4. Code, not the AI, decides what is allowed: fix, account or business step, appeal, or a person.

**Safety rules in code:** no appeal while a problem is found or a check is missing, legal and suspension cases go to a person, and nothing is ever sent.

The [policy table](policies/google_ads_policies.csv) has 195 rules with links to Google's own pages, checked on 27 December 2026. Shopping ads are not included.

## Try it
```bash
pip install -e ".[app,dev]"
streamlit run app/app.py              # plays saved runs, no key needed
pytest
python scripts/run_eval.py checklist
python scripts/run_eval.py agent --only kept_aside   # needs your own GEMINI_API_KEY in .env
```

The answers behind the table are in [data/runs](data/runs/agent.jsonl), and the earlier trial is in [data/trials](data/trials/trial_2.jsonl). Model: `gemini-3.5-flash-lite`, on the free tier (500 requests a day).

## More
[Product requirements](docs/PRD.md) · [Decisions and limits](docs/DECISIONS.md) · To check claims before an ad runs, see [ClaimProof](https://github.com/ArunVijayNura/claimproof).

MIT licence.
