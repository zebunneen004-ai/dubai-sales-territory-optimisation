# Checks on the app

The pass marks are in `test_plan.md`, stage 4, and were written before the app. Checked on 25 December 2026 with a real browser on a Linux computer with four cores.

| Check | Pass mark | Result | |
|---|---|---|---|
| From opening the app to a downloaded memo, no help | A simulated first-time user does it with no hints | Did it on the ready example, in one click after reading the page | Pass, but see below |
| Numbers on the ready example | Identical to the Python results | Identical for 0 to 10 moves | Pass |
| Opening the example | 3 seconds | 2.9 seconds the first time, 0.5 after that | Pass, only just |
| Moving an area by hand | 1 second | 0.5 to 0.97 seconds | Pass, only just |
| Suggesting moves, with locked areas | 15 seconds | 0.3 to 2.9 seconds | Pass |
| Quick rank for an uploaded list | 30 seconds on four cores | 31 seconds on the slowest list we timed, 18 on another | **Miss** |
| Moves on 100 random plans with random locks | No rule broken | None broken | Pass |
| 12 bad files | A clear message each | A clear message each | Pass |
| Downloads | One page, same numbers, CSV loads back | All three | Pass |
| Privacy | The browser contacts only this computer | No outside requests | Pass |

We could make the quick rank faster by drawing fewer plans, but that would make it rougher just to pass. The app says "about half a minute" instead.

We changed the app after the last checks and timed it again. Opening took 2.0 seconds, a hand move 0.3 to 0.9, locking 2.3, each download under 0.4, and there were still no outside requests.

**Locks, after the author's review.** Checked again on 26 December 2026 in a real browser, with a list where one area has two reps and one is cut off. Locking either of them stops with an explanation and shows no plan. Locking a third area works, and it keeps its rep with zero moves and with more. Tests repeat this on 12 random lists.

## What the first-time run found

This was a simulated run as a busy manager, not a real person. A real one still has to try the app.

On a made-up list of 41 customers it produced a memo, but **the memo was wrong**. The app did not know 21 everyday names such as Deira, Al Barsha and DIFC, left out 29 rows, and still gave a confident answer in green. One rep had vanished and the memo did not say so. The 12 bad files we had planned did not catch this, because each was bad in only one way.

| What was wrong | What we did |
|---|---|
| Most rows left out, confident answer | The app now asks about every name it does not know before it shows an answer. If more than 5% of the total is left out, or a rep is missing, it says not to use the result. The memo says what was left out |
| Everyday names not known | 21 more names are read straight away. Another 40 are recognised but always asked about, because they cover several official areas or because too few clinics use them to be sure. Arabic area names from the official file work too |
| "Account Manager" was guessed as a number of clinics | Columns are now guessed by what is in them as well as by the heading |
| "A sensible place to stop is 0", when two moves halved the gap | If the first moves do nothing alone, the app now starts counting from where they begin to help. The study's own results are not affected |
| Two spellings of one rep counted as two people | The app asks if they are the same person |
| "Is today's plan unusual?" seemed to contradict itself | Reworded, with the stricter rule first |
| Reasons for moves were vague, and empty areas were moved with no reason | Each move now says what it does to both reps, and says when it only links two areas |
| "Clinics" everywhere, official names nobody uses, no date on the memo | Uploaded lists say "customers", well-known names are shown beside the official ones, and the memo has a date |

**Still open.** The example stops at 5 moves although 8 would cut the gap further. The stopping rule was written before the results, so we kept it. The table in the app shows every option.
