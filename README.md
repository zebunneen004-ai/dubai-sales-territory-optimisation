# Dubai Territory Fairness

**A company splits a city between its sales reps. Is the split fair, and what is the smallest change that would fix it?**

In this example one rep has 2.3 times the potential of another. Moving five areas cuts that gap by 63%, and 328 clinics get a new rep. It is proven that no plan within five moves does better.

[Results page](docs/index.html) (download it and open it in a browser) · [One-page memo](docs/memo.md) · [All results](docs/results.md) · [Limits](docs/limits.md)

## Is that plan unusual?

A gap means little by itself, because the city is uneven. So the code makes 200,000 other ways to split Dubai and checks where the plan ranks.

- **If uneven workloads are fine** (up to 85% from average), the plan is less fair than 1% of the plans we sampled.
- **If each rep must be within 25% of the average number of clinics**, it is less fair than 96%. The plan breaks that rule itself.

So the answer depends on what a manager would accept. It also depends on the estimates. That is the main finding, and it is a warning about quoting any single rank.

## What is real and what is not

| | |
|---|---|
| **Real** | 4,632 licensed clinics and 224 community shapes from Dubai's open data. 97.5% of the clinics are placed in a community |
| **Estimated** | Potential. Each clinic type has a weight we chose. Dubai adds up to 1,000 points, not money |
| **Made up** | The company, its reps, where they live and the three plans. The 12-area example too |

## How it works

1. Score each community from the clinics in it.
2. Measure the gap: the richest territory minus the poorest, divided by the average.
3. Make thousands of other plans. Join two neighbouring territories, split them again at random, repeat. This is ReCom, a method used to check whether election maps are fair. I haven't seen it done for sales territories.
4. See how many of those plans have a smaller gap.
5. Find the fairest plan for each number of moves, with a solver that can prove when nothing better exists.
6. Test the moves against wrong estimates, reps leaving and joining, and a hospital closing.

## The app

It opens on the example. You can also load your own list, lock areas, move areas on the map, set targets, work out headcount, and download a memo, an Excel file and a CSV. It runs on your computer and sends nothing out. An AI tester found a bad fault with everyday area names, now fixed. [What it found](docs/app_checks.md)

```bash
python -m territory.app
```

## What went well and what didn't

- The best plan's gap is 22% smaller than you get by repeating the single best move, on average over 2 to 10 moves. The mark was 10%.
- For up to three moves it was only 6.6% smaller. **That is a miss.** For a few moves, the simple way is good enough.
- The moves still help when the estimates are wrong by 10% to 30% at random. A special "safer" plan turned out to be the same plan. **That is a miss too.**
- The app's quick rank for your own list takes 31 seconds. The mark was 30. **A miss.**
- The sampling passed the checks written down first. A review then showed those checks were too easy. **On harder small maps most ranks came out too low, by up to 20 points.** So treat a rank as rough.

## What it can't do

It can't show that a fairer plan earns more money. It doesn't know what any clinic buys. See [limits](docs/limits.md).

## Run it

You need Python 3.12 or newer. The commands are the same in Windows PowerShell and on Linux. Both are tested automatically.

```bash
python -m pip install -e ".[dev]"
```

```bash
python -m pytest
```

```bash
python -m territory
```

The last one rebuilds everything in about 40 minutes on four cores. It uses the counts per community in `data/study`. To start from the raw files, download the two files listed in the [data report](docs/data_report.md) into `data/raw` first.

The rebuild also recalculates the numbers with separately written code. To do only that:

```bash
python checks/check_dubai.py
```

## Where things are

| Folder | What |
|---|---|
| `src/territory` | The code. The app is in `src/territory/app` |
| `sql` | One readable file per query |
| `checks` | A second version of the maths that shares no code with the first |
| `results` | The numbers behind every claim |
| `docs` | [Data report](docs/data_report.md), [test plan](docs/test_plan.md), [decisions](docs/decisions.md), [similar work](docs/similar_work.md) |
