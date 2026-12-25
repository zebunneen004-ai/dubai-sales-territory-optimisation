# Dubai Territory Fairness

**A company splits a city between its sales reps. Is the split fair, and what is the smallest change that would fix it?**

![Dubai split between six reps, now and after five moves](docs/maps.svg)

In this example Rep C has 2.3 times the potential of Rep B. **Moving five areas cuts that gap by 63%.** 328 clinics get a new rep, 7% of the total. "Smallest" here means the fewest areas. Moving seven smaller areas does almost as well with 200 clinics.

[One-page memo](docs/memo.md) · [All results](docs/results.md) · [Limits](docs/limits.md) · [AI reviews](docs/ai_reviews.md) · [Results page](docs/index.html) (download it and open it in a browser)

| | |
|---|---|
| **Real** | 4,632 licensed clinics and 224 community shapes from Dubai's open data |
| **Estimated** | Potential. Each clinic type has a weight I chose. Dubai adds up to 1,000 points, not money |
| **Made up** | The company, its reps, where they live and the plan |

## How sure is it?

- **The 63% depends on my estimates.** With other clinic weights, the same moves cut the gap by 38% to 66%.
- **Under my estimates and rules, no plan within five moves is fairer.** A solver proved it.
- **It mostly survives wrong estimates.** In at least 98% of made-up cases with one kind of error, the moves still helped. With every kind of error at once, at 50%, that fell to 87%.
- **Is the plan unusual?** That depends on how uneven a workload you accept. I drew 200,000 other plans under each of two rules. If uneven workloads are fine, this plan is less fair than 1% of them, so it looks fine, but that rule is generous. If each rep must be within 25% of the average number of clinics, it is less fair than 96%, and it breaks that rule itself. After the moves Rep C is still 31% away.
- **Three checks missed their pass mark,** and harder versions of a fourth missed too. The marks were written down first. See the [results](docs/results.md) and the [app checks](docs/app_checks.md).
- It can't show that a fairer plan earns more money.

## How it works

1. **Clean and place the data.** 97.5% of the clinics are matched to a community, in SQL (DuckDB).
2. **Score each community** from the clinics in it, and measure the gap: richest territory minus poorest, divided by the average.
3. **Compare the plan with thousands of others.** Join two neighbouring territories, split them again at random, repeat. This is ReCom, a method used to check whether election maps are fair. I haven't seen it done for sales territories.
4. **Find the best moves** with a solver, for one move, two moves and so on.
5. **Test the moves** against wrong estimates, reps leaving and joining, and a hospital closing.

## The app

Load your own list, lock areas, move areas on the map, set targets, work out headcount, and download a memo, an Excel file and a CSV. It runs on your computer and sends nothing out.

```bash
python -m territory.app
```

## Run it

You need Python 3.12 or newer. The commands are the same in Windows PowerShell and on Linux, and both are tested automatically.

```bash
python -m pip install -e ".[dev]"
```

```bash
python -m pytest
```

This rebuilds everything from the counts in `data/study`, in about 40 minutes on four cores. It also recalculates the numbers with separately written code.

```bash
python -m territory
```

To start from the raw files, first download the two files listed in the [data report](docs/data_report.md) into `data/raw`.

| Folder | What |
|---|---|
| `src/territory` | The code. The app is in `src/territory/app` |
| `sql` | One readable file per query |
| `checks` | A second version of the maths that shares no code with the first |
| `results` | The numbers behind every claim |
| `docs` | [Data report](docs/data_report.md), [test plan](docs/test_plan.md), [decisions](docs/decisions.md), [similar work](docs/similar_work.md) |
