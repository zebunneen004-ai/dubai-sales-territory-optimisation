# Dubai Territory Fairness

**A company splits a city between its sales reps. Is the split fair, and what is the smallest change that would fix it?**

In this example one rep has 2.3 times the potential of another. Moving three areas cuts that gap by 44%, and 135 clinics get a new rep.

[Results page](docs/index.html) (download it and open it in a browser) · [One-page memo](docs/memo.md) · [All results](docs/results.md) · [Limits](docs/limits.md)

## Is that plan unusual?

A gap means little by itself, because the city is uneven. So the code makes 200,000 other ways to split Dubai and checks where the plan ranks.

- **If uneven workloads are fine** (up to 85% from average), the plan is less fair than 1% of the plans we sampled.
- **If each rep must be within 25% of the average number of clinics**, it is less fair than 96%.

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
5. Try every set of up to three moves and keep the best.

## What went well and what didn't

- The sampling passed all its checks, which were written down first.
- Trying every combination of moves was meant to beat repeating the single best move by 10%. It managed 6.6%. **That is a miss**, so for Dubai the simple way is good enough.

## What it can't do

It can't show that a fairer plan earns more money. It doesn't know what any clinic buys. See [limits](docs/limits.md).

## Run it

You need Python 3.12 or newer. The commands are the same in Windows PowerShell and on Linux. So far they have only been tested on Linux.

```bash
python -m pip install -e ".[dev]"
```

```bash
python -m pytest
```

```bash
python -m territory
```

The last one rebuilds everything in about 12 minutes on four cores. It uses the counts per community in `data/study`. To start from the raw files, download the two files listed in the [data report](docs/data_report.md) into `data/raw` first.

To check the numbers with separately written code:

```bash
python checks/check_dubai.py
```

## Where things are

| Folder | What |
|---|---|
| `src/territory` | The code |
| `sql` | One readable file per query |
| `checks` | A second version of the maths that shares no code with the first |
| `results` | The numbers behind every claim |
| `docs` | [Data report](docs/data_report.md), [test plan](docs/test_plan.md), [decisions](docs/decisions.md), [similar work](docs/similar_work.md) |
