# Decisions

Each choice the plan left open, and why. Newest at the bottom.

| # | Decision | Reason |
|---|---|---|
| 1 | Python 3.12 or newer, with exact library versions pinned | The same install gives the same results |
| 2 | "Fairer" means strictly smaller gap. Ties are reported separately | Counting ties as fairer would overstate the result |
| 3 | A move is counted after matching each new territory to the old rep it overlaps most | Swapping two names is not a change |
| 4 | Separate checking code lives in `checks/` and imports nothing from the project | A shared mistake cannot hide |
| 5 | We read the KML with Python's own XML reader | The usual map library dropped the community names and codes |
| 6 | Only status `FAC_ACT` is in the main result, as planned | 4,632 clinics. Adding `FAC_ACT_AEX` gives 5,765, close to the roughly 5,800 facilities the authority reported for 2025, so those 1,133 are probably licensed too. We could not find a definition, so they are a side check |
| 7 | Clinic names are matched to communities with a written list, `data/reference/area_aliases.csv` | Every match can be read and challenged. Fuzzy matching would hide mistakes such as Al Qusais First becoming an industrial area |
| 8 | If a clinic's area name is missing or covers several communities, use its coordinates, then its address line if that is exactly a community name. Otherwise it is unplaced | Latitude is rounded to about 1 km, so a name is usually better than a point |
| 9 | Clinic-level rows are never saved in git. Only counts per community are | We could not open the terms of use from here |
| 10 | Two areas are neighbours if they share at least 50 metres of border. Shapes less than 1 metre apart count as touching | Below that they only meet at a corner. The longest edge left out is 28 metres and the shortest one kept is 59, so any mark between those gives the same map |
| 11 | Four creek crossings are linked by hand, plus the road to Hatta. See `data/reference/road_links.csv` | The creek is a gap in the community map, so without these the two sides join only around its southern end |
| 12 | The study keeps the 182 communities with clinics and 4 empty ones needed to join them. 38 empty ones are left out | Empty desert and unbuilt islands would add nothing but noise |
| 13 | World Islands and Jumeira Island 2 are left out. Hatta stays in | The islands have no clinics. Hatta has 14, and somebody has to visit them |

## How the everyday plans are made

Written before any of them was scored.

**Where the reps live.** The first rep lives in the community with the most clinics. Each next rep lives in the community with the most clinics that is at least 5 km from every home chosen so far. The reps are fictional.

1. **By city district.** Start with Dubai Municipality's two-digit community groups (31x, 32x and so on). Take the group with the fewest clinics and join it to the neighbouring group with the fewest clinics. Repeat until there is one group per rep. Each group goes to the rep that lives nearest to it, one group each.
2. **Nearest rep.** Every area goes to the rep whose home is the shortest trip away, travelling through neighbouring areas.
3. **Equal clinics.** Reps take turns. The rep with the fewest clinics so far takes the nearest free area that touches their territory. Repeat until every area is taken.

## More choices

| # | Decision | Reason |
|---|---|---|
| 14 | The workload limit is 85% either side of the average, for everyone | The rule in the test plan decided this from clinic counts alone. With 6 reps, Nearest rep has a territory 83% above average and By city district one 75% above. Equal clinics is within 7%. **What it means:** the sampled plans may be quite uneven too, which makes a bad plan look better than it would against stricter plans. We also show 15%, 25% and 35% |
| 15 | With 4 and 8 reps we keep the same 85% limit | One limit is easier to compare. Nearest rep with 8 reps breaks it (142% above average), so its rank is marked as not comparable |
| 16 | The page leads with **By city district** as the company's current plan | It is the first plan on the list and the most common way to split a city. Chosen before any rank was seen. It was committed after the sampling finished and before the ranks were, so git supports that but cannot prove it. All three plans are shown |

## Stage 2

| # | Decision | Reason |
|---|---|---|
| 17 | Use HiGHS directly through its own Python package | Free, runs on Windows, and lets us start from a plan we already have |
| 18 | Add the "in one piece" rule only when a plan breaks it, then solve again | Writing it out for every possible piece in advance is impossible. This is the standard way round it |
| 19 | For M moves, only consider giving an area to a rep who is at most M steps away | Nothing further can be reached and stay connected, so this loses no plans |
| 20 | The quick search keeps the 150 fairest plans and the 150 with the smallest spread after each move | The gap alone looks only at two territories, so it can miss steps that pay off later |
| 21 | One solver thread for each problem, several problems side by side | One thread gives repeatable steps. Answers marked "best found" can still differ on a slower computer, because time runs out |
| 22 | Travel is the average straight line from a rep's home to their clinics, shown beside the gap | The plan said not to mix them into one score. A manager can weigh them |

## After checking stage 1

A second pass looked for faults. What changed is in `limits.md`. What did not:

| # | Decision | Reason |
|---|---|---|
| 23 | Keep the sampling method, and say plainly what its lean means | Changing the method after seeing the results is not allowed, and no simple method draws all valid plans evenly on a map this size |
| 24 | Keep the pass for the first three small maps, and add the harder maps beside it as a miss | The pass was real for the check as written. The new check is labelled as added later |
| 25 | Our 2,000 random 12-area maps give 58% wins with three moves. The project plan, written before this code, quoted 68% | The random numbers are drawn differently (we use whole numbers from 1 to 9). A separate full listing gave 58.5% |
| 26 | The run-to-run mark of 2 points says little for ranks near 0% or 100% | Only Nearest rep really tests it. We left the mark as written |

## Stage 3

| # | Decision | Reason |
|---|---|---|
| 27 | Errors are multiplied, never added, and average 1 | A clinic can't have negative potential, and we didn't want errors that push every estimate up |
| 28 | Three kinds of error: single clinics, districts, clinic types | Separate errors mostly cancel out. Shared ones don't, and they are the more likely mistake |
| 29 | Choose the safer plan on one set of made-up truths and judge it on another | Otherwise it would win partly by luck |
| 30 | The safer plan is chosen from every rule-following plan the quick search saw, 25,000 to 46,000 for each everyday plan | It covers far more than the near-best plans, and takes two minutes |
| 31 | Recommend the stage 2 plan | The safer plan turned out to be the same one |

## Stage 4

| # | Decision | Reason |
|---|---|---|
| 32 | Streamlit for the app | Python only, runs on Windows, and nothing to host. It opens on this computer only, with usage reports turned off |
| 33 | Draw the map with our own code, not Plotly | Plotly's map fetched a file from the internet, which breaks "nothing leaves this computer" |
| 34 | The app offers only moves that keep every rule | A manager can't make a broken plan by accident |
| 35 | An uploaded plan with cut-off areas must be joined up first, and the manager must agree | Every method here needs territories in one piece. Doing it silently would change their plan |
| 36 | If an area has several reps, it goes to the one with the most potential there, and the app lists it | The model has one rep per area |
| 37 | Names that start with = + - or @ get a ' in the CSV | Otherwise Excel could run them as a formula |
| 38 | The visit counts, 8 visits a day and 200 days a year are our guesses | We have no source for them, so they are labelled and can be edited |
| 39 | Ship the DejaVu Sans font | So Arabic rep names print correctly in the PDF. Its licence allows it |
| 40 | An everyday area name is read without asking only if at least 5 clinics mention it and over 70% of them are in one area. Otherwise the app asks | A wrong guess in silence gave a wrong memo in the first-time run |
| 41 | The app says "don't use the result" when over 5% of the total is left out or a rep is missing | Our own choice of line. The memo states what was left out, even below it |
| 42 | For uploaded lists, the stopping rule starts from the first number of moves that helps by 5% | Sometimes no single move is allowed but two together are. The study's results use the original rule |
| 43 | A dead end while drawing the first random plan is tried again, up to 25 times | It stopped one harder test map. All 24 Dubai runs came out identical before and after |

## After the last checks

| # | Decision | Reason |
|---|---|---|
| 44 | "Now" in the app is the uploaded list exactly as given, shared areas and loose pieces included | Comparing with a tidied-up version made a worse plan look fairer |
| 45 | The app works with one rep per area, and counts every customer that this moves | The methods need it. Hiding the cost would be dishonest |
| 46 | If the usual stopping point does not beat the list as given, the slider starts at the first number of moves that does | Otherwise it would open on a plan worse than today's |
| 47 | A number like 1,5 stops the upload | It could be 1.5 or 15, and the wrong choice turned the answer around |
| 48 | Harder tests added after the last checks are in `review_checks.py` with no pass marks | We had already seen the results, so a pass mark would mean nothing |
| 49 | Keep the stopping rule, the 85% rule and all pass marks | Changing them after seeing the results is not allowed. We show what other choices would give |

## Fixes and additions after the author's own review

From here on we say "health facilities" for counts that include pharmacies, opticians and hospitals. Older entries above say "clinics" and mean the same thing. The plan called "Equal clinics" is now shown as "Equal facilities". File and column names in `results/` stay as they were.

| # | Decision | Reason |
|---|---|---|
| 50 | Locks are chosen before a list is tidied up, and compared with the list as given | A lock is a promise about today's reps. Tidying up a list also moves customers |
| 51 | If a locked area has two reps or is cut off, the app stops and says what the manager can choose | Any plan we could suggest would move that area. Choosing for them would break the promise |
| 52 | Only areas that are in the list can be locked | An area that isn't in the list has no rep today |
| 53 | The main recommendation stays five moves. The 25% options are shown beside it as the manager's choice | The five came from a rule written down first. The other question was asked after we knew the results |
| 54 | The search for the 25% options also carries the changes that come closest to the rule | Today's plan breaks the rule, so the usual search has no valid plan to start from. The usual search is unchanged |
| 55 | Lead with "equal numbers aren't enough", and put the 1% and 96% ranks below it | It answers a question managers ask, and it leans less on our choice of workload rule. It is labelled as added after the results |
| 56 | Call the five moves "Recommended five-move plan", not "Fewest moves (within 85%)" | Today's plan already meets the 85% limit with no moves. Five comes from the stopping rule written down first |
| 57 | Say plainly that git also holds the community boundaries. This corrects entry 9 | Entry 9 and the data report spoke only of counts, but the maps need the shapes. The terms of use must cover both |
| 58 | The live demo is one web page with the ready example. Your own list needs the full app | A page opens at once on any device and needs no server. A hosted app would receive people's customer lists |
| 59 | The demo uses the saved moves and only adds up territories in the browser | The solver's answers can't drift from the study. A test compares the page's sums and rules with the Python code |
| 60 | No single facility is named anywhere | The study needs counts only |
