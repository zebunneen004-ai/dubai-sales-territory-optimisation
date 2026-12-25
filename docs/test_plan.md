# Test plan and pass marks

Written on 25 December 2026, before any plan was ranked. Marks are not changed after the results are in.
A miss is published as a miss. Git history shows when each part was written.

## Stage 1: can we use the data?

| Share of active clinics placed in an area | Decision |
|---|---|
| At least 90%, and no major district missing | Go |
| 70% to 90% | Go, and publish what is missing |
| Below 70% | Stop and use a backup source |

This mark was **not set blind**. An earlier look at the files had already found about 91%, so passing it proves little.

A "major district" here is a two-digit community group (for example 31x) holding at least 2% of placed clinics.

## Stage 1: is the sampling sound?

| Check | Pass |
|---|---|
| 12-area example against the exact 82% | Within 3 points |
| Two more small made-up maps we can list in full | Within 3 points |
| Four runs on Dubai, each from a different starting plan | All within 2 points |
| Effective sample size of each run, for the ranking itself | At least 1,000 |
| Same seed twice | Identical |
| Every sampled plan | Connected and inside the workload limit |

The four-run and sample-size checks apply to each of the three everyday plans with 6 reps, using the main potential weights and the gap measure.
If the runs disagree we run longer. We do not pick the nicest run.

"Less fair than X%" means X% of sampled plans have a strictly smaller gap. Ties are counted separately.

**Known risk, written down first:** ReCom leans towards compact plans. The small-map check compares it with an even count of all plans, so a miss could be the method and not a bug.

## Stage 1: do combinations of moves beat the simple fix?

The simple fix repeats one step: make the single move that shrinks the gap most, and stop when no move helps.
Ours checks every combination up to three moves, under the same rules.

**Pass mark:** averaged over the three Dubai plans with 6 reps, and over 2 and 3 allowed moves, our gap is at least 10% smaller than the simple fix's gap.
With one move allowed the two are the same by definition, so one move is left out of the average.

Three plans is a small test. We also run it on 200 plans drawn from the sample as background. That does not count towards the pass mark.

## Estimates, fixed before any ranking

Weights for each clinic type are in `data/reference/weights.csv` with a reason for each. They are my assumptions, not facts.

Other versions we will rank with, to see if the answer depends on the weights:

1. every clinic weighted the same (a side check only, because clinic count is also the workload limit);
2. a much bigger difference between small and large;
3. hospitals over 100 beds left out;
4. no clinic allowed more than 30, the weight of a small hospital;
5. clinics with status `FAC_ACT_AEX` added.

Population by community was suggested too, but we do not have that file.

**What counts as "depends on the weights":** the rank of a plan moves by more than 10 points in any version other than number 1. If it does, the main result says so.

## The workload limit

Every territory must have a clinic count within 25% of the average. If any of the three everyday plans with 6 reps breaks that, the limit for everyone becomes the smallest multiple of 5% that all three meet. This is decided from clinic counts alone, before any ranking.

## Exact run settings, fixed before the final run

- Dubai: 4 runs of 50,000 plans each, seeds 1, 2, 3 and 4. Each run draws its own random starting plan from its seed. All plans count, including the first ones.
- The headline is the average of the four runs. Its margin of error uses the effective sample size.
- Settings: 6 reps at the 85% limit (main), 6 reps at 15%, 25% and 35%, and 4 and 8 reps at 85%.
- An everyday plan that breaks the limit of a setting is still shown there, marked "breaks this limit". That rank only says how it compares with stricter plans.
- Small maps: the same recipe, 4 runs of 50,000, averaged, against a full list of every plan.

| Small map | Grid | Reps | Areas per rep | Values | Company plan |
|---|---|---|---|---|---|
| 1 | 3 rows of 4 | 3 | 3 to 5 | the 12-area example | rows |
| 2 | 4 rows of 4 | 4 | 3 to 5 | whole numbers 1 to 9, seed 2 | rows |
| 3 | 3 rows of 5 | 3 | 4 to 6 | whole numbers 1 to 9, seed 3 | rows |

One short trial had already been seen when this was written: 5,000 plans on map 1 gave 79% against the exact 82%.

## Added after review: harder small maps

Added on 25 December 2026, **after** the results. It does not replace the check above, whose pass stands as recorded.

An AI review pointed out that all three small maps give every area the same work and use a 25% limit, while the official Dubai rank has very uneven work and an 85% limit. It had already seen this version miss on some maps.

- Six maps: 3 rows of 4 with seeds 1 to 4, and 4 rows of 4 with seeds 1 and 2. Potential and work are whole numbers from 1 to 9. The company plan is the rows.
- Each map is tried under both limits we use for Dubai, 85% and 25%.
- Same recipe: 4 runs of 50,000, averaged, against a full list of every plan. Same mark: within 3 points.

---

# Stage 2: the best fix

Written on 25 December 2026, after stage 1 results and before any optimiser code was written.

**Already seen:** for 2 and 3 moves, checking every combination beat the simple fix by 6.6% on average. So part of the third mark below is not blind.

| Check | Pass |
|---|---|
| 12-area example, best gap for 0 to 6 moves | Exactly 22, 16, 9, 8, 6, 4, 0 |
| 30 small random maps against a full list of every plan | Every "proven best" answer is exactly right |
| Dubai, 1 to 3 moves, against the stage 1 search of every combination | Same gap for all three plans |
| Rules: one rep per area, one piece, inside the limits, locked areas unmoved | No plan ever breaks one |
| Gap compared with the simple fix, averaged over the three Dubai plans and 2 to 10 allowed moves | At least 10% smaller |

- Main setting: 6 reps, the 85% workload limit, main weights, up to 10 moves.
- HiGHS gets up to 120 seconds for each number of moves. An answer it cannot prove in that time is shown as "best found", with the lowest gap that could still be possible.
- The simple fix keeps repeating its single best move until no move helps.
- **Known risk:** when both gaps are tiny, a percentage makes a small difference look large. So we also publish the difference in points of gap.

**Where a manager would stop,** decided now so the chart cannot be read to suit us: the first number of moves where the next move would remove less than 5% of today's gap.

---

# Stage 3: does it hold up?

Written on 25 December 2026, before the full stage 2 results were in and before any stage 3 code was written.

**Three plans, for each everyday plan with 6 reps:** today's plan, the stage 2 plan at its sensible stop, and a "safer" plan with the same number of moves.

**How the safer plan is chosen.** Take every plan the quick search saw with that many moves or fewer that follows the rules. Try each one on 200 made-up versions of the truth for each error setting below. Keep the plan with the lowest bad-case gap, averaged over the nine settings.

**Wrong estimates.** We multiply our estimates by random factors that average 1. "Wrong by 20%" means the factors have a standard deviation of 20%. Factors are never negative (log-normal).

| Kind | Who shares one error |
|---|---|
| Separate | Nobody. Every clinic has its own |
| By district | Every clinic in the same two-digit community group |
| By type | Every clinic in the same size group |

Three kinds times 10%, 20% and 30% gives nine settings. All three plans are judged on 1,000 new versions of the truth for each setting, none of them used to choose the safer plan.

- **Typical result:** the middle gap (median).
- **Bad case:** the gap that only 1 in 10 versions goes above (90th percentile).

**Pass mark for the safer plan,** averaged over the nine settings and the three everyday plans: its bad-case gap is at least 10% smaller than the stage 2 plan's, and its typical gap is at most 5% larger. If it misses either, we recommend the simpler stage 2 plan.

**My guess, written first:** it will miss. Both plans have the same moves to spend, and the errors push both around by similar amounts.

**Events,** reported without a pass mark because there is no fair target to set:

| Event | How it is played out |
|---|---|
| A rep leaves (6 cases) | Again and again, the rep with the least potential who touches a free area takes the largest one they touch |
| A new rep joins | They start in the busiest area of the richest territory. Again and again we make the single move to the new rep that shrinks the gap most, keeping every territory in one piece |
| A big hospital closes | One hospital over 100 beds disappears, in each area that has one |
| One type shrinks | Every clinic in one size group counts for half, for each group |

The workload limit is not applied in the first two events, because the number of reps changes.

---

# Stage 4: planning tools

Written on 25 December 2026, before any of the app was built.

| Check | Pass |
|---|---|
| A new user gets from opening the app to a downloaded memo without help | An AI tester who has never seen the project, given only the address and the goal, does it with no hints. **This is not a real person.** A real one still has to try it |
| Numbers on the ready example | Every one is identical to the Python results |
| Opening the example, once the app is running | 3 seconds or less |
| Moving an area by hand | 1 second or less |
| Suggesting moves, including with locked areas | 15 seconds or less |
| A quick rank for an uploaded list | 30 seconds or less on four cores, and labelled as rougher than the full one |
| Suggested moves on 100 random plans with random locked areas | None breaks a rule |
| 12 bad files: empty, wrong columns, missing values, repeats, Arabic text, unknown areas, one rep, not a CSV and so on | Each gets a clear message. None crashes or gives a silent wrong answer |
| Downloads | The PDF is one page, the Excel numbers equal the app's, and loading the CSV back gives the same plan |
| Privacy | While the app is used, the browser contacts nothing except this computer |

Targets and headcount are plain sums, so they are checked against answers worked out by hand.
