# Dubai Sales Territory Optimisation

**A company splits a city between its sales reps. Is the split fair, and what is the smallest change that would fix it?**

### [Open the live demo](https://zebunneen004-ai.github.io/dubai-sales-territory-optimisation/app.html) · [Results](https://zebunneen004-ai.github.io/dubai-sales-territory-optimisation/) · [One-page memo](docs/memo.md) · [Install the full app](#install-the-full-app)

[![tests](https://github.com/zebunneen004-ai/dubai-sales-territory-optimisation/actions/workflows/tests.yml/badge.svg)](https://github.com/zebunneen004-ai/dubai-sales-territory-optimisation/actions/workflows/tests.yml) Python 3.12 and 3.13, Windows and Linux. Nothing to install for the demo.

**Read this first.** There is no staff data, so the real size of each facility is not known. Potential comes from the type of facility and size weights that are my assumptions. It is not sales.

## The problem

In this example Rep C has 2.3 times the potential of Rep B. **Moving five areas cuts the gap between the team's highest and lowest rep by 63%.** Today that is Rep C and Rep B. After the moves it is Rep C and Rep E. 328 health facilities get a new rep, 7% of the total. "Smallest" here means the fewest areas. Moving seven smaller areas does almost as well with 200 facilities.

Two reps can cover the same number of customers and still have very different chances to sell. Counting customers doesn't show it.

![The live demo: today's six territories beside the plan after five moves](screenshots/app.png)

| | |
|---|---|
| **Real** | 4,632 licensed health facilities (clinics, pharmacies, opticians, laboratories, hospitals and more) and 224 community shapes from Dubai's open data |
| **Estimated** | Potential. Each type of facility has a weight I chose. Dubai adds up to 1,000 points, not money |
| **Made up** | The company, its reps, where they live and the plan |

## What it does

- **Measures the gap.** The highest rep's potential minus the lowest, divided by the average.
- **Finds the best few moves.** Territories stay in one piece, and no rep gets too much of the workload.
- **Says how sure it is.** Each answer is marked "proven best" or "best found".
- **Compares the plan with 200,000 others** under each of two workload rules.
- **Tests the moves** against wrong estimates, reps leaving and joining, and a hospital closing.
- **Reads your own list** in the full app. It asks about names it doesn't know, keeps the areas you lock, and downloads a memo, an Excel file and a CSV.

## A choice for the manager

The five moves come from a stopping rule I wrote down before the results. The other options were added after. Five moves leave one rep with 31% more facilities than average. If every rep must be within 25%, it takes at least seven moves.

| Choice | Areas moved | Facilities moved | Gap after | Furthest rep from average | Cut with other weights | Less fair than, strict plans | How sure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Leave it as it is | 0 | 0 | 91% | 75% |  | 96% * |  |
| Recommended five-move plan | 5 | 328 | 34% | 31% | 38% to 66% | 5% * | proven best |
| Even workloads (within 25%) | 7 | 402 | 34% | 25% | 37% to 62% | 5% | best found |
| Even workloads (within 25%) | 8 | 448 | 27% | 25% | 44% to 70% | 2% | best found |

\* Breaks the 25% rule itself. The solver showed that six moves can't meet the rule. The seven and eight are the best I found, not proven best. The seven are the same five moves plus two more. They even out the workload and leave the gap about the same.

## How it works

```mermaid
flowchart TB
    A["<b>10,287 facility records</b><br/>Dubai Health Authority"] --> C["<b>Clean and place</b><br/>Python: by area name, then by coordinates"]
    B["<b>224 community shapes</b><br/>Dubai Municipality"] --> C
    C --> D["<b>Database</b><br/>DuckDB: SQL checks and totals"]
    D --> E["<b>Potential and workload</b><br/>for each area"]
    E --> F["<b>200,000 other plans</b><br/>under each of two rules"]
    E --> G["<b>Best moves</b><br/>solver, one move at a time"]
    G --> H["<b>Stress tests</b><br/>wrong estimates, team changes"]
    F --> I["<b>Results, memo, demo and app</b>"]
    H --> I
    I --> J["<b>Separate check</b><br/>the same numbers from different code"]
```

1. **Clean and place the data.** 97.5% of the facilities are matched to a community in Python, mostly by area name, and by coordinates (GeoPandas) when the name isn't enough. The cleaned tables go into DuckDB, where SQL checks them and adds up each territory.
2. **Compare the plan with thousands of others.** Join two neighbouring territories, split them again at random, repeat. This is ReCom, a method used to check whether election maps are fair. I haven't seen it done for sales territories ([similar work](docs/similar_work.md)).
3. **Find the best moves** with HiGHS, a free solver, for one move, two moves and so on.

## Main decisions

| Decision | Alternative | Why, and what it costs |
|---|---|---|
| Score potential in points | Dirhams | There is no sales data, so an amount in money would be invented |
| Fix the plan a company already has | Draw new territories from scratch | Every move breaks a customer relationship. A fresh plan could be fairer |
| A solver that can prove its answer | Make the best single move, again and again | At five moves it leaves an 11% smaller gap. It takes longer, and past six moves it ran out of time to prove its answers |
| Write the pass marks before the results | Decide afterwards what counts as good | Three checks missed, and they are published as misses |
| Show the rank under two workload rules | Pick one | The two answers are 1% and 96%. One alone would mislead |

[All decisions](docs/decisions.md)

## What the evidence shows

**No company has used this, and it can't show that a fairer plan earns more money.**

- **The 63% depends on my estimates.** With other weights, the same moves cut the gap by 38% to 66%.
- **Under my estimates and rules, no plan within five moves is fairer.** A solver proved it.
- **It mostly survives wrong estimates.** In at least 98% of made-up cases with one kind of error, the moves still helped. With every kind of error at once, at 50%, that fell to 87%.
- **Equal numbers aren't enough.** Give six reps about the same number of facilities, each within 15% of the average. The typical plan I sampled then has a 24% gap in the number of facilities but a 53% gap in potential (47% to 82% with other weights). Added after the results. The sampling leans towards some plans, so typical means typical of the plans it draws.
- **Is this plan unusual?** That depends on how uneven a workload you accept. If uneven workloads are fine, this plan is less fair than 1% of the plans I sampled, so it looks fine, but that rule is generous. If each rep must be within 25% of the average number of facilities, it is less fair than 96%, and it breaks that rule itself. After the moves Rep C is still 31% away.
- **Three checks missed their pass mark,** and harder versions of a fourth missed too. See the [results](docs/results.md) and the [app checks](docs/app_checks.md).

**How the tests were run.** The [pass marks](docs/test_plan.md) were written before the results, except where a result says it was added after. Plan and results came from the same project, and nobody outside it has reviewed them.

## Install the full app

The live demo shows the ready example. The full app also loads your own list. You need Python 3.12 or later and Git.

**Windows (PowerShell)**

```powershell
git clone https://github.com/zebunneen004-ai/dubai-sales-territory-optimisation.git
cd dubai-sales-territory-optimisation
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m territory.app
```

**Linux**

```bash
git clone https://github.com/zebunneen004-ai/dubai-sales-territory-optimisation.git
cd dubai-sales-territory-optimisation
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m territory.app
```

It opens in your browser, runs on your computer and sends nothing out. Your list needs a column for the area and one for the rep. Add an amount and a number of customers if you have them. Follow your employer's rules before using real customer data.

<details>
<summary>Run the tests, or rebuild every number</summary>

With the environment above activated:

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m territory
```

The last command rebuilds everything from the counts and map shapes in `data/study`, in about an hour on four cores. It also recalculates the numbers with separately written code. To start from the raw files, first download the two files listed in the [data report](docs/data_report.md) into `data/raw`.

</details>

## Limits

| Limit | What the project does about it | Can it be fixed? |
|---|---|---|
| **Potential is a guess** | Tries five other estimates and random errors | Yes, with real sales or account data |
| **The sampling favours compact territories** | Says so beside every rank, and shows the size of the miss on small maps | Only on small maps |
| **About one licensed facility in five may be missing** | Adds them as a side check | Yes, if the health authority explains one status code |
| **It needs one rep per area** | The app says so and lists the shared areas | It would be a different tool |
| **It only knows Dubai** | Nothing | Yes, with another city's map |
| **It can't see relationships, open deals or commission** | The memo lists what to check first | No. Ask the reps |

[All limits, and what went wrong along the way](docs/limits.md)

## Find your way around

| If you have | Read |
|---|---|
| **5 minutes** | The [live demo](https://zebunneen004-ai.github.io/dubai-sales-territory-optimisation/app.html), then the [memo](docs/memo.md) |
| **30 minutes** | The [results](docs/results.md), the [limits](docs/limits.md) and the [data report](docs/data_report.md) |
| **Code to review** | [`optimise.py`](src/territory/optimise.py), [`sample.py`](src/territory/sample.py), [`sql/`](sql) and [`tests/`](tests) |

| Folder | Contents |
|---|---|
| `src/territory/` | The code. The full app is in `src/territory/app` |
| `sql/` | One readable file per query |
| `checks/` | A second version of the maths that shares no code with the first |
| `results/` | The numbers behind every claim |
| `docs/` | The demo, results page, memo, test plan and decisions |

## Data

Facilities come from the Dubai Health Authority and community shapes from Dubai Municipality, both through Dubai's open data site. Neither had a part in this project. The repository holds counts for each community and simplified shapes, not the raw files. [What is stored, and the terms of use](docs/data_report.md)
