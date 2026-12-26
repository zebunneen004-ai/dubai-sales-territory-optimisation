# Limits

What a critical expert would say, and what went wrong along the way.

## The main ones

1. **Fairer is not richer.** Nothing here shows that a fairer plan sells more.
2. **Potential is a guess.** There is no staff data. We chose a weight for each type of health facility, and those weights are our own assumptions. Two facilities of the same type can be very different. With other sensible weights, one rank falls from 96% to 39%.
3. **The rank depends on the workload rule.** The same plan is less fair than 1% of plans under one rule and 96% under another. Both are true. Neither is "the" answer.
4. **The 85% rule is loose.** We wrote that every plan must follow the same rule, and that we would loosen it until our three plans fit. That gave 85%. Sampled plans can then be lopsided, so beating them is easy. A low rank under this rule says more about the rule than about the plan. `results.md` shows how fast the rank rises when only the more even plans count.
5. **The 96% compares our plan with a group it could never be in,** because the plan breaks that rule itself.
6. **About one licensed facility in five may be missing.** 1,133 have a status we found no definition for. Adding them moves our main plan's rank by up to 5 points, depending on the workload rule.

## The method

- **The sample leans, and under the loose rule it can lean a lot.** The method draws some valid plans far more often than others. On three small maps with even work it landed within 3 points of a full list, which was our check. A reviewer then tried uneven work and the 85% rule, the conditions we use for Dubai. There it was up to 20 points off, and in every case we tried the sampled rank was too low. So the plan may look fairer than it is. And a rank says how a plan compares with **the plans this method draws**. It is not the share of all valid plans, and we can't say how far apart those two are for Dubai. On 80 more random maps the loose rank was nearly always too low, by up to 22 points. The strict rank was off in both directions, by up to 17. See `results.md`.
- Four runs agreeing shows the sampling is stable. It does not show that it is even.
- A small technical choice (which link to cut when splitting a territory) moves one plan's rank from 36% to 43%.
- The number of facilities limits workload, and it also feeds potential. So sampled plans are a little more equal than they would otherwise be, which makes our plan look a little worse.
- Workload is only the number of facilities. Travel time, visit frequency and facility size are ignored in the limits. The headcount tool uses visit frequency, but those numbers are our guesses.
- **Half of the best plans are not proven.** From six moves up the solver ran out of its two minutes. Those are marked "best found". For our main plan we later gave it 15 minutes on six moves, and it proved that one too.
- The first stress tests were gentle, so the moves could hardly fail them. After a review we put all the errors together and made them larger. The shares are of made-up cases, not the chance that a plan works.
- The stress tests use random errors centred on our estimates. If our weights are wrong in one direction, such as hospitals mattering far less, the result can change more. The table of other estimates shows that.
- Straight lines are used for distance. Real drives in Dubai are longer.
- The stopping rule looks one move ahead. For our main plan the seventh and eighth moves would each still remove 7% or more of the gap. We kept the rule because it was written first, and we show those options.
- "Smallest change" means the fewest areas. Counting facilities gives a different answer, which the memo shows.
- Under two of the other estimates, the moves suggested for the Equal facilities plan make it less fair.
- The simple-fix test used three plans. That is a small test.

- **The strict options and the equal-numbers finding were added after we knew the results.** They answer questions we had not written down first, so they have no pass marks. Read them as extra facts, not as tests we passed.
- "At least seven moves" for the 25% rule is proven under our map and rules. The seven-move and eight-move plans themselves are the best we found, not proven to be the best possible.
- The 24% and 53% are for plans our method draws, which leans towards some plans. The number of facilities was held within 15% on purpose and potential was not, so potential was always likely to vary more. The point is how much more.

## The data

- 114 of 4,632 facilities could not be placed. We don't know which districts lost them.
- There is no staff file, so size comes from the type of facility alone.
- "Connected" means two areas share a border. It does not mean the drive is easy.
- The facility file is from February 2026. Facilities open and close.
- The terms of use are not confirmed for either file. That covers the community boundaries in `data/study/shapes.geojson` as well as the facility counts. Check them before publishing.

## The company

The reps, their homes and the three plans are made up. We wrote down how each plan is made before scoring it, but a real company's plan has reasons we can't see.

## The app

- It only knows Dubai's communities.
- **It works badly when reps don't each have their own area.** It needs one rep per area and territories in one piece. On one realistic list, tidying up took the gap from 70% to 122%, and eight more moves only brought it to 64%. The app says so and lists those customers. Companies that split by named account need a different tool.
- It cannot see commission, open deals, contracts or who gets on with whom.
- Its quick rank uses 20,000 plans for each rule, where the study uses 200,000. It says how far its four runs differ. On a list with few areas it can take longer than half a minute.
- For an uploaded list the stopping point comes from the quick search, not from a proof.
- Only the first sheet of an Excel file is read. The app says so.
- The feedback so far comes from AI testers. No real sales manager has used it.

## What went wrong

| What | What we did |
|---|---|
| Locked areas in an uploaded list could still move. The list was tidied up before the locks applied, and the check compared with the tidied list. The author found it | Locks are chosen first and compared with the list as given. If a locked area has two reps or is cut off, the app stops and explains the choice |
| The table of moves left out the customers moved by tidying up a list | It counts them |
| "Moving five areas cuts that gap by 63%" read as the gap between Rep C and Rep B. It is the gap between the highest and lowest rep in the team, and after the moves the lowest is Rep E | Reworded everywhere |
| We said "clinics" for a count that includes pharmacies, opticians and hospitals | Now "health facilities" |
| The usual map library dropped the community names and codes | Wrote a small reader of our own |
| Two of our three plans broke the 25% workload rule | Followed the rule we had written down, loosened it to 85%, and show both |
| Our second sampling program disagreed on one rank, 43% against 36% | Found the cause, a different cutting rule. It is published as a source of doubt |
| Checking every combination of moves did not beat the simple fix by enough | Published as a miss |
| The page said every moved area "borders both" territories. One of them only does after another has moved | Now worked out from the map, with the order shown |
| Our small-map check was easier than the real case | Added harder maps and published the misses |
| "Every combination of moves" left out cases where a rep gives up a whole small territory | Fixed and tested against full lists. The three Dubai plans were not affected |
| When two reps tied exactly, the "rep leaves" test let a rounding error choose between them | Found by the separate check, fixed and tested. One gap moved by 0.02 points |
| Tidying the code made one small-map check stop, because 0.2 became 0.19999999999999996 | The program stopped with an error. Put back, with a test |
| The app compared its new plan with a tidied-up list, not the real one. It said "cuts the gap by 34%" when the plan was worse than the list | "Now" is always the list as given. Every customer who changes rep is counted and listed, and a worse plan gets a red warning |
| The page said the gap was "80% at most" in a bad case. That is the level 1 case in 10 goes above | Reworded |
| 1,5 was read as 15 | The app stops and asks for a clear number |
| A perfect list was reported as entirely left out, on screen and in the memo | Fixed, with a test |
| Some bad input gave a silent wrong answer, such as an Arabic-only area name | Each now stops with a message. The Dubai numbers did not change |
