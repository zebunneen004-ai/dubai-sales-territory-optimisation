"""Write the results page and the memo from the files in results/.

Run it with:  python -m territory.report
"""

from pathlib import Path
from string import Template

import pandas as pd

from territory.charts import histogram, map_definitions, settling_chart, territory_map
from territory.facts import LEAD_PLAN, LOOSE, STRICT, percent, stage_one
from territory.paths import RESULTS, ROOT
from territory.plans import PLAN_NAMES
from territory.suggest import rep_name
from territory.tables import (
    check_rows,
    html_table,
    limit_rows,
    markdown_table,
    move_rows,
    plan_rows,
    simple_fix_rows,
    swing_rows,
    team_rows,
    version_rows,
)

TEMPLATE = Path(__file__).parent / "templates" / "page.html"
PAGE = ROOT / "docs" / "index.html"
MEMO = ROOT / "docs" / "memo.md"
WRITE_UP = ROOT / "docs" / "results.md"

MAP_KEY = (
    '<div class="key"><span><i style="background:var(--low2)"></i>over 25% below average</span>'
    '<span><i style="background:var(--low1)"></i>below</span>'
    '<span><i style="background:var(--mid)"></i>about average</span>'
    '<span><i style="background:var(--high1)"></i>above</span>'
    '<span><i style="background:var(--high2)"></i>over 25% above</span></div>'
)


def page_body(f: dict) -> str:
    study, bins = f["study"], pd.read_csv(RESULTS / "histogram.csv")
    settling = pd.read_csv(RESULTS / "settling.csv")
    points = study.points()
    moved = {area for area, _ in f["moves"]}
    rich, poor = rep_name(f["richest"]), rep_name(f["poorest"])
    markers = [("After 3 moves", f["after_gap"]), ("This plan", f["gap"])]
    nearest = next(r for r in f["separate"] if r["plan"] == "nearest" and r["limit"] == LOOSE)
    lead = next(r for r in f["separate"] if r["plan"] == LEAD_PLAN and r["limit"] == LOOSE)
    names = list(PLAN_NAMES.values())
    return f"""
<span class="badge">Real Dubai clinics and communities. Fictional company. Estimated potential.</span>
<h1>One rep has {f['times']:.1f} times the potential of another. Three moves cut that gap by {f['cut']:.0%}.</h1>
<p class="lead">A company splits Dubai between six sales reps, one group of city districts each.
{rich} gets the most to sell to and {poor} the least.</p>

<div class="two">
<figure class="card"><h3>Now</h3>
{territory_map(study, f['lead'], points, set(), 'Map of the current plan')}
</figure>
<figure class="card"><h3>After three moves</h3>
{territory_map(study, f['after'], points, moved, 'Map after three moves')}
</figure>
</div>
{MAP_KEY}
<p class="soft">Each label shows a rep and their potential in points. All of Dubai is 1,000 points, so an even share is 167.
Thick outlines mark the areas that moved. Desert areas and Hatta are outside the picture.</p>

<h2>The three moves</h2>
{html_table(["Area", "Move", "Points", "Clinics"], move_rows(f), {2, 3})}
<p>All three go from the richest territory to the poorest, and already border both.
{f['clinics_moved']} clinics get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total.</p>

<h2>Is this plan unfair? It depends on what you would accept</h2>
<p>A gap means little by itself, because the city is uneven. So we made 200,000 other ways to split Dubai under each of two rules, and looked at where this plan falls.</p>
<div class="two">
<figure class="card"><h3>If uneven workloads are fine</h3>
<div class="big">{percent(f['loose'])}</div>
<p>This plan is less fair than {percent(f['loose'])} of the plans we sampled. Those plans let a rep have up to 85% more or fewer clinics than average.</p>
{histogram(bins[bins['limit'] == LOOSE], markers, 'Gaps of plans sampled under the loose rule')}
</figure>
<figure class="card"><h3>If clinics must be shared fairly evenly</h3>
<div class="big">{percent(f['strict'])}</div>
<p>This plan is less fair than {percent(f['strict'])} of the plans we sampled. Those plans keep every rep within 25% of the average number of clinics.</p>
{histogram(bins[bins['limit'] == STRICT], markers, 'Gaps of plans sampled under the strict rule')}
</figure>
</div>
<p><strong>The left one is our official result.</strong> We planned to use 25%. But this plan gives one rep {f['furthest']:.0%} more clinics than average, so it breaks that rule itself. Our written rule was to loosen the limit until all three everyday plans fit, and that gave 85%.</p>
<p>Most plans in the left chart are ones no manager would accept, so beating them is not much praise. After three moves the ranks become {percent(f['after_loose'])} and {percent(f['after_strict'])}.</p>
<p><strong>The estimates matter too.</strong> If large clinics count for much more than small ones, {percent(f['strict'])} on the right becomes {percent(f['strict_bigger_gap'])}. No single rank should be read as the answer.</p>

<h2>Three everyday ways to split the city</h2>
{html_table(["Plan", "Gap", "Less fair than, 85% rule", "Less fair than, 25% rule", "Gap after 3 moves", "Clinics moved"], plan_rows(f), {1, 2, 3, 4, 5})}
<p class="soft">Gap is the richest territory minus the poorest, divided by the average. Smaller is fairer.</p>

<h2>What is real and what is not</h2>
<div class="three">
<div class="card"><h3>Real</h3><p>{f['data']['active_clinics']:,} licensed clinics and {f['data']['communities']} community shapes from Dubai's open data. We placed {f['data']['placed_share']:.1%} of the clinics.</p></div>
<div class="card"><h3>Estimated</h3><p>Potential. We gave each type of clinic a weight, from 0.5 for a school nurse's room to 120 for a large hospital. These are assumptions, not sales.</p></div>
<div class="card"><h3>Made up</h3><p>The company, its six reps, where they live and all three plans.</p></div>
</div>

<h2>What this cannot tell you</h2>
<ul>
<li><strong>That a fairer plan earns more.</strong> It shows a plan is fairer, nothing else.</li>
<li><strong>What each clinic buys.</strong> Two clinics of the same type can be very different sizes.</li>
<li><strong>One rank that holds everywhere.</strong> It moves with the workload rule and, for some plans, with the clinic weights. The tables below show how much.</li>
<li><strong>The full list of licensed clinics.</strong> Another {f['data']['clinics_with_aex'] - f['data']['active_clinics']:,} have a status we could not find a definition for. They are probably licensed too. Adding them hardly changes this plan's rank.</li>
</ul>

<h2>The details</h2>
<details><summary>How it works, in plain words</summary>
<ol>
<li>Give each community a potential score from the clinics in it.</li>
<li>Add up each rep's score. The gap is richest minus poorest, divided by the average.</li>
<li>Make another plan: join two neighbouring territories, then split them again at random. Every territory must stay in one piece and inside the workload rule. Repeat 200,000 times.</li>
<li>Count how many of those plans have a smaller gap than ours.</li>
<li>Try every set of up to three moves and keep the one that leaves the smallest gap.</li>
</ol>
<p>The method (ReCom, a Markov chain) is used to check whether election maps are fair. I haven't seen it done for sales territories. The sample leans towards compact territories, and it is not every possible plan.</p>
</details>
<details><summary>The checks, set before the results</summary>
{html_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}
<p><strong>One miss.</strong> Checking every combination of moves was meant to beat repeating the single best move. For two of the three plans it gave exactly the same answer. For Dubai, the simple fix is good enough, and that is our advice.</p>
<p>Matching small maps is a health check. It does not prove the method works on every map.</p>
{settling_chart(settling, LEAD_PLAN)}
<p class="soft">This plan's rank as each of the four runs gets longer. The lines should settle and come together.</p>
</details>
<details><summary>Does the answer change with other estimates?</summary>
{html_table(["Less fair than", *(f"{n}, 85% rule" for n in names), *(f"{n}, 25% rule" for n in names)], version_rows(f), set(range(1, 7)))}
<p>We called a plan "dependent on the weights" if its rank moves by more than 10 points, leaving out the side check. The largest moves are below.</p>
{html_table(["Largest move, in points", *names], swing_rows(f), {1, 2, 3})}
</details>
<details><summary>Does it change with the workload rule, or the number of reps?</summary>
{html_table(["Workload rule", *names], limit_rows(f), {1, 2, 3})}
<p class="soft">* This plan breaks that rule itself, so the rank only says how it compares with stricter plans.</p>
{html_table(["Reps", "Plan", "Gap", "Less fair than (gap)", "Less fair than (spread)", ""], team_rows(f), {0, 2, 3, 4})}
<p class="soft">Spread is a second measure that looks at every territory, not only the richest and poorest.</p>
</details>
<details><summary>How sure are the ranks?</summary>
<p>We wrote the sampling a second time from scratch. It matched all six headline ranks, with a largest difference of {f['separate_difference'] * 100:.1f} points.</p>
<p>It also showed that a small technical choice, which link to cut when splitting a territory, moves Nearest rep from {nearest['separate_code']:.0%} to {nearest['other_rule']:.0%}. Both choices are reasonable. So treat ranks in the middle of the range as rough. For By city district the same choice moves the rank by {abs(lead['separate_code'] - lead['other_rule']) * 100:.1f} points.</p>
</details>
<p class="soft">Clinics: Dubai Health Authority. Communities: Dubai Municipality. Both from Dubai's open data site, files dated February and November 2026.</p>
"""


def memo_text(f: dict) -> str:
    rich, poor = rep_name(f["richest"]), rep_name(f["poorest"])
    return f"""# Memo: Dubai sales territories

*Fictional company. Real clinics and communities. Potential is an estimate in points, not money.*

**Recommendation: move three areas from {rich} to {poor}.**

{rich} has {f['times']:.1f} times the potential of {poor}: {f['totals'][f['richest']]:.0f} points against {f['totals'][f['poorest']]:.0f}. An even share would be 167.

{markdown_table(["Area", "Move", "Points", "Clinics"], move_rows(f), {2, 3})}

**What you get.** The gap falls by {f['cut']:.0%}. The richest territory would have {f['after_times']:.1f} times the poorest.

**What it costs.** {f['clinics_moved']} clinics get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total.

**Is today's plan unusual?** It depends on what you would accept.

- If uneven workloads are fine (up to 85% from average), it is less fair than only {percent(f['loose'])} of the plans we sampled.
- If every rep should be within 25% of the average number of clinics, it is less fair than {percent(f['strict'])}. After the three moves, {percent(f['after_strict'])}.

**Before you decide**

- Check the three areas with the reps. We don't know who has strong relationships there.
- Replace our estimates with your own sales or account data if you have it.
- This shows the plan would be fairer. It does not show it would sell more.
"""


def results_text(f: dict) -> str:
    """Pass marks and results, good or bad."""
    names = list(PLAN_NAMES.values())
    return f"""# Results

Written by `python -m territory.report` from the files in `results/`. The pass marks are in `test_plan.md` and were committed first.
Real clinics and communities. Estimated potential. Made-up company.

## Stage 1: the checks

{markdown_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}

## Stage 1: how each plan ranks

Six reps. "Less fair than" means the share of sampled plans with a smaller gap.

{markdown_table(["Plan", "Gap", "Less fair than, 85% rule", "Less fair than, 25% rule", "Gap after 3 moves", "Clinics moved"], plan_rows(f), {1, 2, 3, 4, 5})}

**What it means**

- The rank depends mostly on how uneven a workload you would accept. That is the main finding.
- The 85% rule is the official one, because it was fixed in writing before any ranking. It is generous, so a low number there is not much praise.
- The estimates matter too. The table shows the most each rank moves, in points, when the weights change.

{markdown_table(["", *names], swing_rows(f), {1, 2, 3})}

## Stage 1: the simple fix is good enough

The simple fix repeats the single best move. Ours checks every combination. The pass mark was a gap 10% smaller on average. **It missed.**

{markdown_table(["Tested on", "Moves", "Average improvement", "Median", "Ours wins in"], simple_fix_rows(f), {1, 2, 3, 4})}

Only Nearest rep gained. For the other two plans both ways gave the same moves.
The slowest search took {f['simple_test']['slowest_search_seconds']} seconds, so checking every combination costs little. It is still not worth much here.
"""


def main() -> None:
    f = stage_one()
    page = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        map_definitions=map_definitions(f["study"]), body=page_body(f)
    )
    PAGE.write_text(page, encoding="utf-8")
    MEMO.write_text(memo_text(f), encoding="utf-8")
    WRITE_UP.write_text(results_text(f), encoding="utf-8")
    print(f"Wrote {PAGE.relative_to(ROOT)} ({len(page) // 1024} KB), {MEMO.relative_to(ROOT)} and {WRITE_UP.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
