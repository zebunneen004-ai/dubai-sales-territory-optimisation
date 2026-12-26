# Results

Written by `python -m territory.report` from the files in `results/`. The pass marks are in `test_plan.md` and were committed first.
Real health facilities and communities. Estimated potential. Made-up company. Loose rule: 85%. Strict rule: 25%.

There is no staff data, so the real size of each facility is not known. Potential comes from the type of facility and size weights that are my assumptions. It is not sales. "Health facilities" means everything with a licence: clinics, pharmacies, opticians, laboratories, hospitals and more.

## Every check

| Check | Pass mark | Result |  |
| --- | --- | --- | --- |
| Three small maps against a full list of every plan | within 3 points | furthest is 2.4 points | Pass |
| Four runs from different starting plans | within 2 points | 1.8 points | Pass |
| Independent samples each run is worth | at least 1,000 | smallest is 6,080 | Pass |
| Same seed twice | identical | identical | Pass |
| Sampled plans that break a rule | none | 0 of 1,200,000 | Pass |
| Up to 3 moves: checking every combination beats the simple fix | gap 10% smaller | 6.6% smaller | Miss |
| Up to 10 moves: the optimiser beats the simple fix | gap 10% smaller | 22.2% smaller | Pass |
| The optimiser agrees with the full search for 1 to 3 moves | same gaps | same | Pass |
| Suggested plans that break a rule | none | 0 | Pass |
| A "safer" plan, chosen for bad cases, beats the best plan | bad case 10% smaller, typical at most 5% larger | 0% smaller, 0% larger | Miss |

### Harder small maps, added after the results

The three small maps in the first line give every area the same work and use a 25% limit. Dubai has uneven work. These cases do too, under both of our limits. The mark is the same, 3 points.

| Map | Rule | Valid plans | Exact rank | Sampled rank | Off by, in points |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12 areas, 3 reps, seed 1 | 85% | 756 | 37% | 17% | -20 |
| 12 areas, 3 reps, seed 2 | 85% | 816 | 4% | 4% | -1 |
| 12 areas, 3 reps, seed 3 | 85% | 728 | 1% | 0% | 0 |
| 12 areas, 3 reps, seed 4 | 85% | 790 | 5% | 3% | -2 |
| 16 areas, 4 reps, seed 1 | 85% | 18,473 | 15% | 7% | -9 |
| 16 areas, 4 reps, seed 2 | 85% | 20,371 | 17% | 11% | -6 |
| 12 areas, 3 reps, seed 1 | 25% | 59 | 58% | 52% | -6 |
| 12 areas, 3 reps, seed 2 | 25% | 67 | 4% | 1% | -3 |
| 12 areas, 3 reps, seed 3 | 25% | 51 | 8% | 6% | -2 |
| 12 areas, 3 reps, seed 4 | 25% | 67 | 1% | 0% | -1 |
| 16 areas, 4 reps, seed 1 | 25% | 289 | 20% | 19% | -1 |
| 16 areas, 4 reps, seed 2 | 25% | 448 | 32% | 27% | -5 |

Then we made random 12-area maps with uneven work, each with a plan picked at random. No pass mark, because we knew what to expect.

| Rule | Random maps | Sampled rank too low in | Off by more than 3 points in | Typical miss | Worst miss |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 85% | 40 | 98% | 80% | 7.0 points | 22 points |
| 25% | 40 | 62% | 52% | 3.9 points | 17 points |

The reason is known. The method draws a plan more often when its territories can be linked up in more ways, which favours compact shapes. Allowing for that cuts the typical miss under the loose rule from 7.0 points to 0.4, but we can only do it on small maps. Under the loose rule the sampled rank was too low on 98% of these maps, so our Dubai ranks there are probably too low as well. Under the strict rule it was too low on 62%, so we can't say which way those are off. So a rank compares a plan with the plans this method draws, not with all valid plans.

## Equal numbers aren't enough

Added after the results were known, so it has no pass mark. Give six reps about the same number of health facilities, each within 15% of the average. The typical plan we sampled then has a gap of 24% in the number of facilities, but 53% in potential. With the other weights we tried, the gap in potential is 47% to 82%. The side check where every facility counts the same is left out, because there potential is the number of facilities. The sampling leans towards some plans, mostly ones with compact territories. So "typical" means typical of the plans this method draws, not of all possible plans.

## Stage 1: how each plan ranks

Six reps. The two rule columns give the share of sampled plans with a smaller gap. * The plan itself breaks that rule.

| Plan | Gap today | Loose rule | Strict rule | Sensible stop | Gap after | Facilities moved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| By city district | 91% | 1% | 96% * | 5 moves | 34% | 328 |
| Nearest rep | 152% | 36% | 100% * | 5 moves | 64% | 343 |
| Equal facilities | 67% | under 1% | 61% | 5 moves | 20% | 358 |

- The rank depends mostly on how uneven a workload you would accept. That is the main finding.
- The loose rule was fixed in writing before any ranking. It is generous: 79% of the plans sampled under it share out facilities less evenly than By city district. Counting only the more even ones changes the rank a lot (added after the results):

| Only count sampled plans where every rep is within | Less fair than | Plans left |
| --- | ---: | ---: |
| 85% of the average | 1% | 200,000 |
| 75% of the average | 5% | 41,713 |
| 65% of the average | 15% | 11,754 |
| 55% of the average | 35% | 3,334 |
| 45% of the average | 64% | 951 |

- By city district breaks the strict rule. One rep has 75% more facilities than average, so the 96% compares it with a group it could never be in. Among sampled plans about as uneven as itself, under 1% are fairer.
- The estimates matter too. This is the most each rank moves, in points, when the weights change:

|  | By city district | Nearest rep | Equal facilities |
| --- | ---: | ---: | ---: |
| 85% rule | 1 | 25 | 2 |
| 25% rule | 57 | 0 | 58 |

## Stage 1: up to three moves, against the simple fix

The simple fix repeats the single best move. Ours checks every combination. The pass mark was a gap 10% smaller on average. **It missed.**

| Tested on | Moves | Average improvement | Median | Ours wins in |
| --- | ---: | ---: | ---: | ---: |
| The three Dubai plans (the formal test) | 2 | 2% | 0% | 33% |
| The three Dubai plans (the formal test) | 3 | 11% | 0% | 33% |
| 200 sampled Dubai plans | 2 | 2% | 0% | 32% |
| 200 sampled Dubai plans | 3 | 5% | 2% | 62% |
| 2,000 random 12-area maps | 2 | 14% | 0% | 32% |
| 2,000 random 12-area maps | 3 | 31% | 29% | 58% |

For two of the three plans both ways gave the same moves. For Nearest rep with three moves, the full search left a gap 33% smaller. So the simple fix is usually as good, but it can get stuck. The slowest full search took 1.4 seconds.

## Stage 2: the best plan for each number of moves

| Moves | Best gap | How sure | Simple fix | Facilities moved | Average distance |
| ---: | ---: | --- | ---: | ---: | ---: |
| 0 | 91% | proven best | 91% | 0 | 7.0 km |
| 1 | 71% | proven best | 71% | 58 | 6.9 km |
| 2 | 59% | proven best | 59% | 96 | 6.9 km |
| 3 | 51% | proven best | 51% | 135 | 6.8 km |
| 4 | 42% | proven best | 44% | 290 | 6.5 km |
| 5 | 34% | proven best | 38% | 328 | 6.5 km |
| 6 | 32% | best found, 26% not ruled out | 32% | 351 | 6.5 km |
| 7 | 24% | best found, 16% not ruled out | 29% | 409 | 6.4 km |
| 8 | 18% | best found, 0% not ruled out | 28% | 447 | 6.4 km |
| 9 | 16% | best found, 0% not ruled out | 22% | 473 | 6.4 km |
| 10 | 13% | best found, 0% not ruled out | 18% | 494 | 6.3 km |

This is By city district. All three plans are in `results/tradeoff.csv`.

- Over 2 to 10 moves and three plans, the best plan's gap is 22% smaller than the simple fix's (median 26%). In plain gap that is 10 points on average.
- Most of that comes from long lists of moves: 12% for 2 to 5 moves, 31% for 6 to 10. For By city district at 5 moves it is 11%.
- The solver never beat our own quick search on these plans. What it added is proof. "Proven" means under our weights, the 85% limit and territories in one piece.
- To check our stopping point we gave the solver up to 15 minutes on six moves. Going on would need a gap of 29.0% or less. The solver showed that nothing below 31.5% is possible, so the stopping point is proven. The rule looks only one move ahead. Going to eight moves would cut the gap to 18%, for 119 more facilities.
- 15 of 30 answers are proven best. The rest ran out of the 120 seconds we allowed.

### If every rep must be within 25% of the average number of facilities

Added after the results were known, so it has no pass mark. The recommendation has not changed.

The five moves leave Rep C with 31% more facilities than average. If every rep must be within 25%, it takes at least seven moves. The solver showed that six can't do it. The best seven moves we found give 402 facilities a new rep and leave a gap of 34.0%. They are the five moves above plus two more. With eight moves and 448 facilities the gap is 27.4%. Neither is proven to be the best for that many moves. The solver had up to 10 minutes for each. It ruled out gaps below 29% for seven moves and below 17% for eight.

| Choice | Areas moved | Facilities moved | Gap after | Furthest rep from average | Cut with other weights | Less fair than, strict plans | How sure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Leave it as it is | 0 | 0 | 91% | 75% |  | 96% * |  |
| Recommended five-move plan | 5 | 328 | 34% | 31% | 38% to 66% | 5% * | proven best |
| Even workloads (within 25%) | 7 | 402 | 34% | 25% | 37% to 62% | 5% | best found |
| Even workloads (within 25%) | 8 | 448 | 27% | 25% | 44% to 70% | 2% | best found |

\* This plan breaks the 25% rule itself. Among the plans we sampled that keep every rep within 25%, the seven-move plan is less fair than 5% and the eight-move plan than 2%. Everything is in `results/added_checks.json`.

### The recommended moves under other estimates

| Estimate | Gap before | Gap after | Cut |
| --- | ---: | ---: | ---: |
| Main weights | 91% | 34% | 63% |
| Every facility the same (side check) | 105% | 58% | 45% |
| Much bigger gap between small and large | 82% | 51% | 38% |
| Hospitals over 100 beds left out | 95% | 44% | 54% |
| No facility above a small hospital | 97% | 42% | 57% |
| Facilities with the unexplained status added | 94% | 32% | 66% |

With these estimates the moves cut the gap for By city district and Nearest rep every time. **For Equal facilities they fail under two of them, and make the plan less fair:** "Every facility the same (side check)" (13% to 41%) and "Hospitals over 100 beds left out" (28% to 36%). All of it is in `results/fix_other_weights.csv`.

### If only so many facilities may change rep

| Plan | Most facilities | Gap after | Areas moved | Facilities moved | How sure |
| --- | ---: | ---: | ---: | ---: | --- |
| By city district | 50 | 70% | 4 | 49 | proven best |
| By city district | 100 | 53% | 4 | 99 | proven best |
| By city district | 200 | 35% | 7 | 200 | best found |
| Nearest rep | 50 | 134% | 8 | 50 | proven best |
| Nearest rep | 100 | 122% | 6 | 100 | best found |
| Nearest rep | 200 | 94% | 8 | 200 | best found |
| Equal facilities | 50 | 50% | 3 | 49 | best found |
| Equal facilities | 100 | 35% | 5 | 99 | best found |
| Equal facilities | 200 | 18% | 10 | 200 | best found |

## Stage 3: does it hold up?

We looked for a "safer" plan with the same number of moves and a smaller gap in bad cases. **It missed**, as we guessed in writing beforehand. For all three everyday plans, the fairest plan also had the smallest bad-case gap among the 100,921 plans we tried. So we recommend the simpler one.

By city district, when the estimates are wrong:

| If our estimates are wrong by | Today, typical | Today, bad case | After, typical | After, bad case |
| --- | ---: | ---: | ---: | ---: |
| 10%, each facility on its own | 91% | 93% | 34% | 35% |
| 20%, each facility on its own | 91% | 95% | 34% | 37% |
| 30%, each facility on its own | 92% | 97% | 35% | 39% |
| 10%, whole districts | 92% | 101% | 37% | 45% |
| 20%, whole districts | 94% | 111% | 46% | 61% |
| 30%, whole districts | 97% | 123% | 57% | 80% |
| 10%, whole facility types | 91% | 92% | 34% | 35% |
| 20%, whole facility types | 91% | 94% | 34% | 38% |
| 30%, whole facility types | 91% | 95% | 36% | 40% |

By city district, when something changes. There was no pass mark for these.

| If this happens | Today | After the moves |
| --- | ---: | ---: |
| Rep A leaves | 76% | 52% |
| Rep B leaves | 63% | 48% |
| Rep C leaves | 122% | 122% |
| Rep D leaves | 76% | 52% |
| Rep E leaves | 63% | 54% |
| Rep F leaves | 53% | 24% |
| A new rep joins | 41% | 42% |
| The worst single large hospital closes | 98% | 39% |
| Large hospitals are worth half as much | 93% | 37% |
| Small clinics and pharmacies are worth half as much | 90% | 32% |

All three kinds of error on top of each other, added after the results, so with no pass mark:

| Plan | All three errors at once | Today, typical | After, typical | After, bad case | Fairer than today |
| --- | --- | ---: | ---: | ---: | ---: |
| By city district | 30% each | 98% | 58% | 82% | 97% |
| Nearest rep | 30% each | 157% | 74% | 101% | over 99% |
| Equal facilities | 30% each | 72% | 43% | 64% | 91% |
| By city district | 50% each | 112% | 81% | 117% | 87% |
| Nearest rep | 50% each | 158% | 87% | 130% | 98% |
| Equal facilities | 50% each | 84% | 62% | 100% | 77% |

- Across all three plans and nine settings, the moves made the plan fairer in at least 92% of cases.
- When a new rep joins, the moves bring no benefit here: the gap is 42% with them and 41% without.
- These errors are random and centred on our estimates. If our weights are wrong in one direction, the table of other estimates above is the better guide.
