# Decisions and limits

1. **The AI proposes, code decides.** The model picks the checks and the likely cause. `guard.py` decides what is allowed, so a wrong or tricked model still cannot appeal a case with missing details.
2. **The policy table drives everything.** Each row says what to check, what counts as evidence and which next step is allowed.
3. **Three findings, not two.** "Problem confirmed", "no problem" and "not enough information". The third one stops guessing.
4. **Two re-checks against the wider table.** A corrected ad text is checked before it is offered. Before an appeal, the ad and page are checked for other broken rules, because Google reviews all of it again.
5. **Appeals are built from checked facts.** The model does not write them freely.
6. **Child safety cases never reach the AI.** They go straight to a person, so there are no test cases beyond that one.
7. **The first checklist result was thrown away.** It scored 98% because its warning words were written with our test cases in view. The words now come from Google's own examples, and it scores 70%.
8. **One rule in five is kept aside** and not used for tuning. The agent was frozen before the fair test, which it ran once.
9. **A small, cheap model on purpose.** `gemini-3.5-flash-lite` on the free tier allows 500 requests a day and a case needs about 4 to 6. The test therefore ran over two days. A larger model may score differently.
10. **The public demo plays saved runs.** It holds no API key and makes no AI calls.

## Limits
- All ads, pages and accounts are made up, and the author wrote both the cases and the answers. Real rejections are messier.
- The cases follow the same policy table the agent looks up, so the score shows how well it applies the table, not how well the table matches every Google decision.
- Wrong rejections are the weak spot: 25 of 31 right in the fair test. Four of the six misses were personalised ads, where the agent judged the wording and not who the ad targets.
- Images and videos are described in words. The agent does not look at pictures.
- The policy table was checked on 27 December 2026. Policies change. Long country lists are not copied, so country questions need Google's page.
- The trademark register is made up. A real check needs the official registers, and often a lawyer.
- It does not cover every case and cannot promise approval.
