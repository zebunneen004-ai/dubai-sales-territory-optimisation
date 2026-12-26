# Progress

Short on purpose. Pass marks are in `test_plan.md`, choices in `decisions.md`, results in `results.md`.

## Done

- Stage 1: example, data, database, map, estimates, sampling, moves, page, memo, README. AI review done and fixed.
- Stage 2: optimiser, trade-off chart, stopping rule.
- Stage 3: wrong estimates, reps leaving and joining, a hospital closing.
- Stage 4: targets, headcount, app, exports. AI tester done, its findings fixed, see `app_checks.md`.
- Four AI reviews of the whole project, findings fixed, see `ai_reviews.md`.
- Rebuilt from a clean copy and the raw files in 50 minutes. Every plan, gap and rank came out the same. Only how low the solver could rule out gaps differed a little, because it stops on time.

- After the author's review: locks now hold for the list as given, the 63% is described correctly, "health facilities" instead of "clinics", and two checks added after the results (`results/added_checks.json`).

## Next

- The author decides whether to merge and publish.

## Still weak

- The terms of use for both data files are not confirmed.
- The rank depends on the workload rule and the estimates, and probably comes out too low.
- The app handles shared areas and scattered customers badly, though it now says so.
- The app's quick rank takes 31 seconds, 1 over its pass mark.
- No real person has given feedback yet.
