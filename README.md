# AdAppeal

**Google rejected your ad. Should you fix it, appeal it, or ask a person?** AdAppeal is an AI agent that investigates the rejection, shows its evidence, and proposes one next step. A person approves everything.

> Every ad, page and account here is made up. Not affiliated with Google. It does not cover every case and cannot promise approval.

## What I found so far

**The AI agent chose the right next step in 48 of 54 cases (89%). A fixed checklist got 30 of the same 54 (56%).**

| Same 54 cases | AI agent | Checklist |
|---|--:|--:|
| Right next step | **48** | 30 |
| Tricky cases (24) | **19** | 10 |
| Normal cases (30) | **29** | 20 |
| Appealed when the rejection was right (worst mistake) | 2 | 4 |
| Suggested a wrong fix | 2 | **0** |
| Missed a case that needed a person | **0** | 1 |
| Asked a person when not needed | **3** | 19 |

**This is an early trial score, not the final one.** I used the mistakes in these cases to improve the agent, so the score is not a fair test. The agent has changed since then and the new version has not been scored yet. One rule in five (117 cases) is kept aside for the fair test, and the AI has not run on any of them yet.

The checklist has run on all 606 cases and got 424 right (70%).

### Where the agent lost
- **It appealed while something else was broken.** The reason Google gave looked wrong, but the ad or page had a second problem. The agent now checks for that before any appeal.
- **It suggested two wrong fixes.** One told a real reseller to remove a brand name before reading their page.
- **The checklist is safer on fixes.** It made no wrong fix here, mostly because it asks a person far more often.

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

The trial answers behind the table are in [data/trials](data/trials/trial_2.jsonl). Model: `gemini-3.5-flash-lite`, on the free tier (500 requests a day).

## More
[Product requirements](docs/PRD.md) · [Decisions and limits](docs/DECISIONS.md) · To check claims before an ad runs, see [ClaimProof](https://github.com/ArunVijayNura/claimproof).

MIT licence.
