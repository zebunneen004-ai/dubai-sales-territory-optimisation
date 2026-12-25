# Limits

What a critical expert would say, and what went wrong along the way.

## The main ones

1. **Fairer is not richer.** Nothing here shows that a fairer plan sells more.
2. **Potential is a guess.** We chose a weight for each clinic type. Two clinics of the same type can be very different. With other sensible weights, one rank falls from 96% to 39%.
3. **The rank depends on the workload rule.** The same plan is less fair than 1% of plans under one rule and 96% under another. Both are true. Neither is "the" answer.
4. **The official rule is loose.** We wrote that every plan must follow the same rule, and that we would loosen it until our three plans fit. That gave 85%. Sampled plans can then be lopsided, so beating them is easy.
5. **About one licensed clinic in five may be missing.** 1,133 clinics have a status we found no definition for. Adding them moves our main plan's rank by up to 5 points, depending on the workload rule.

## The method

- **The sample leans, and under the loose rule it can lean a lot.** The method draws some valid plans far more often than others. On three small maps with even work it landed within 3 points of a full list, which was our check. A reviewer then tried uneven work and the 85% rule, the conditions we use for Dubai. There it was up to 20 points off, and in every case we tried the sampled rank was too low. So the plan may look fairer than it is. And a rank says how a plan compares with **the plans this method draws**. It is not the share of all valid plans, and we can't say how far apart those two are for Dubai. See `results.md`.
- Four runs agreeing shows the sampling is stable. It does not show that it is even.
- A small technical choice (which link to cut when splitting a territory) moves one plan's rank from 36% to 43%.
- Clinic count limits workload, and clinic count also feeds potential. So sampled plans are a little more equal than they would otherwise be, which makes our plan look a little worse.
- Workload is only the number of clinics. Travel time, visit frequency and clinic size are ignored in the limits. The headcount tool uses visit frequency, but those numbers are our guesses.
- **Half of the best plans are not proven.** From six moves up the solver ran out of time. Those are marked "best found".
- The stress tests use random errors centred on our estimates. If our weights are wrong in one direction, such as hospitals mattering far less, the result can change more. The table of other estimates shows that.
- Straight lines are used for distance. Real drives in Dubai are longer.
- The simple-fix test used three plans. That is a small test.

## The data

- 114 of 4,632 clinics could not be placed. We don't know which districts lost them.
- There is no staff file, so size comes from clinic type alone.
- "Connected" means two areas share a border. It does not mean the drive is easy.
- The clinic file is from February 2026. Clinics open and close.
- The terms of use are not confirmed. Check them before publishing.

## The company

The reps, their homes and the three plans are made up. We wrote down how each plan is made before scoring it, but a real company's plan has reasons we can't see.

## The app

- It only knows Dubai's communities.
- Its quick rank for your own list uses 40,000 plans, not 200,000, and says how far its four runs differ.
- The feedback so far comes from AI testers. No real sales manager has used it.

## What went wrong

| What | What we did |
|---|---|
| The usual map library dropped the community names and codes | Wrote a small reader of our own |
| Two of our three plans broke the 25% workload rule | Followed the rule we had written down, loosened it to 85%, and show both |
| Our second sampling program disagreed on one rank, 43% against 36% | Found the cause, a different cutting rule. It is published as a source of doubt |
| Checking every combination of moves did not beat the simple fix by enough | Published as a miss |
| The page said every moved area "borders both" territories. One of them only does after another has moved | Now worked out from the map, with the order shown |
| Our small-map check was easier than the real case | Added harder maps and published the misses |
| "Every combination of moves" left out cases where a rep gives up a whole small territory | Fixed and tested against full lists. The three Dubai plans were not affected |
| When two reps tied exactly, the "rep leaves" test let a rounding error choose between them | Found by the separate check, fixed and tested. One gap moved by 0.02 points |
| Tidying the code made one small-map check stop, because 0.2 became 0.19999999999999996 | The program stopped with an error. Put back, with a test |
| Some bad input gave a silent wrong answer, such as an Arabic-only area name | Each now stops with a message. The Dubai numbers did not change |
