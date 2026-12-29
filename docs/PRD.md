# AdAppeal: product requirements

**Question.** Google rejected your ad. Should you fix it, appeal it, or ask a person?

**Who it is for.** People who run ads and get a short rejection message with no clear cause.

**Problem.** The message is often vague. People guess, change the wrong thing, and get rejected again. Appealing when the rejection was right wastes days and can add risk to the account.

**What it does.** Takes the reason shown, the ad, the landing page and basic account facts. An AI model picks the checks, finds the likely cause with evidence, and proposes one next step: fix, account or business step, appeal, or a person.

**Must have**
- Works for every rule in the policy table (195). A new rule is a new row, not new code.
- Evidence must be word for word from a check.
- No appeal while a problem is found, or before every needed check is done.
- Prohibited, legal, suspension and unsure cases go to a person.
- A person approves everything. The tool sends nothing.
- A corrected ad is checked against the other ad-text rules first.

**Not in scope.** Real ad accounts, Shopping ads (separate Google rulebook), legal advice, checking claims before an ad runs (that is [ClaimProof](https://github.com/ArunVijayNura/claimproof)).

**Measures**
| Measure | Why |
|---|---|
| Right next step | The main goal |
| Right cause found | A right step for the wrong reason does not teach the user anything |
| Appealed a right rejection | The most harmful mistake |
| Missed handover | Safety |
| Asked a person when not needed | Being too careful has a cost too |
| Fix made a new problem | A fix must not start the loop again |

**Result.** On 117 kept-aside cases the agent chose the right next step in 111 (95%), with no harmful appeals and no missed handovers. It made 5 wrong fixes. The next thing to improve is personalised ads.
