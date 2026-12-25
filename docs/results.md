# Results

Written by `python -m territory.report` from the files in `results/`. The pass marks are in `test_plan.md` and were committed first.
Real clinics and communities. Estimated potential. Made-up company.

## Stage 1: the checks

| Check | Pass mark | Result |  |
| --- | --- | --- | --- |
| Three small maps against a full list of every plan | within 3 points | furthest is 2.4 points | Pass |
| Four runs from different starting plans | within 2 points | 1.8 points | Pass |
| Independent samples each run is worth | at least 1,000 | smallest is 6,080 | Pass |
| Same seed twice | identical | identical | Pass |
| Sampled plans that break a rule | none | 0 of 1,200,000 | Pass |
| Checking combinations of moves beats the simple fix | gap 10% smaller | 6.6% smaller | Miss |

## Stage 1: how each plan ranks

Six reps. "Less fair than" means the share of sampled plans with a smaller gap.

| Plan | Gap | Less fair than, 85% rule | Less fair than, 25% rule | Gap after 3 moves | Clinics moved |
| --- | ---: | ---: | ---: | ---: | ---: |
| By city district | 91% | 1% | 96% | 51% | 135 |
| Nearest rep | 152% | 36% | 100% | 83% | 261 |
| Equal clinics | 67% | under 1% | 61% | 36% | 168 |

**What it means**

- The rank depends mostly on how uneven a workload you would accept. That is the main finding.
- The 85% rule is the official one, because it was fixed in writing before any ranking. It is generous, so a low number there is not much praise.
- The estimates matter too. The table shows the most each rank moves, in points, when the weights change.

|  | By city district | Nearest rep | Equal clinics |
| --- | ---: | ---: | ---: |
| 85% rule | 1 | 25 | 2 |
| 25% rule | 57 | 0 | 58 |

## Stage 1: the simple fix is good enough

The simple fix repeats the single best move. Ours checks every combination. The pass mark was a gap 10% smaller on average. **It missed.**

| Tested on | Moves | Average improvement | Median | Ours wins in |
| --- | ---: | ---: | ---: | ---: |
| The three Dubai plans (the formal test) | 2 | 2% | 0% | 33% |
| The three Dubai plans (the formal test) | 3 | 11% | 0% | 33% |
| 200 sampled Dubai plans | 2 | 2% | 0% | 32% |
| 200 sampled Dubai plans | 3 | 5% | 1% | 58% |
| 2,000 random 12-area maps | 2 | 14% | 0% | 32% |
| 2,000 random 12-area maps | 3 | 31% | 29% | 58% |

Only Nearest rep gained. For the other two plans both ways gave the same moves.
The slowest search took 1.6 seconds, so checking every combination costs little. It is still not worth much here.
