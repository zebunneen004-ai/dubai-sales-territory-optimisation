"""Write the results page and the memo from the files in results/.

Run it with:  python -m territory.report
"""

from pathlib import Path
from string import Template

import pandas as pd

from territory.charts import (
    MAP_EAST, MAP_NORTH, MAP_SOUTH, MAP_WEST, MAP_WIDTH, histogram, map_definitions, settling_chart, territory_map, tradeoff_chart,
)
from territory.facts import LEAD_PLAN, LOOSE, STRICT, at_least, at_most, collect, percent, tradeoff_rows
from territory.paths import RESULTS, ROOT
from territory.plans import PLAN_NAMES
from territory.suggest import rep_name
from territory.tables import (
    EVENT_HEADER,
    HARD_HEADER,
    MOVE_HEADER,
    PLAN_HEADER,
    STRESS_HEADER,
    check_rows,
    clinic_limit_rows,
    event_rows,
    hard_map_rows,
    html_table,
    limit_rows,
    markdown_table,
    move_rows,
    other_weight_rows,
    plan_rows,
    simple_fix_rows,
    stress_rows,
    swing_rows,
    team_rows,
    tradeoff_table,
    version_rows,
)

TEMPLATE = Path(__file__).parent / "templates" / "page.html"
PAGE = ROOT / "docs" / "index.html"
PICTURE = ROOT / "docs" / "maps.svg"
MEMO = ROOT / "docs" / "memo.md"
WRITE_UP = ROOT / "docs" / "results.md"

MAP_KEY = (
    '<div class="key"><span><i style="background:var(--low2)"></i>over 25% below average</span>'
    '<span><i style="background:var(--low1)"></i>below</span>'
    '<span><i style="background:var(--mid)"></i>about average</span>'
    '<span><i style="background:var(--high1)"></i>above</span>'
    '<span><i style="background:var(--high2)"></i>over 25% above</span></div>'
)


def count_word(number: int) -> str:
    words = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    return words[number]


def moves_sentence(f: dict) -> str:
    """Who gains and who loses, worked out from the moves themselves."""
    rich, poor = f["richest"], f["poorest"]
    direct = sum(f["lead"][area] == rich and rep == poor for area, rep in f["moves"])
    if direct == len(f["moves"]):
        return "All of them go from the richest territory to the poorest."
    return f"{count_word(direct).capitalize()} of them go from the richest territory to the poorest."


def holds_up(f: dict) -> dict:
    """The few stress-test numbers quoted in sentences. All for the lead plan."""
    lead = f["stress"].query("plan == @LEAD_PLAN")
    after, today = lead.query("version == 'best'"), lead.query("version == 'today'")
    events = f["events"].query("plan == @LEAD_PLAN").pivot_table(index=["event", "case"], columns="version", values="gap")
    return {
        "worst_after": at_most(after["bad_case"].max()),
        "best_today": at_least(today["typical"].min()),
        "fairer": at_least(after["fairer_than_today"].min()),
        "joins_today": events.loc["new_rep_joins", "today"].iloc[0],
        "joins_after": events.loc["new_rep_joins", "best"].iloc[0],
        "leaver": events.loc["rep_leaves", "best"].idxmax(),
        "leaves_after": events.loc["rep_leaves", "best"].max(),
        "leaves_today": events.loc["rep_leaves", "today"].max(),
    }


def page_body(f: dict) -> str:
    h = holds_up(f)
    study, bins = f["study"], pd.read_csv(RESULTS / "histogram.csv")
    settling = pd.read_csv(RESULTS / "settling.csv")
    points = study.points()
    moved = {area for area, _ in f["moves"]}
    number = count_word(len(f["moves"]))
    rich, poor = rep_name(f["richest"]), rep_name(f["poorest"])
    markers = [(f"After {number} moves", f["after_gap"]), ("This plan", f["gap"])]
    nearest = next(r for r in f["separate"] if r["plan"] == "nearest" and r["limit"] == LOOSE)
    lead = next(r for r in f["separate"] if r["plan"] == LEAD_PLAN and r["limit"] == LOOSE)
    names = list(PLAN_NAMES.values())
    best, simple = (tradeoff_rows(f["tradeoff"], LEAD_PLAN, kind) for kind in ("best", "simple"))
    hard = f["checks"]["hard_maps_added_after_review"]
    hard_misses = sum(not ok for ok in f["checks"]["hard_maps_within_3_points"])
    worst_loose, worst_strict = (
        max(abs(m["difference"]) for m in hard if m["limit"] == limit) * 100 for limit in (LOOSE, STRICT)
    )
    extra = f["data"]["clinics_with_aex"] - f["data"]["active_clinics"]
    one_case = f["simple_test"]["per_plan"]["nearest"]["3 moves"]
    return f"""
<span class="badge">Real Dubai clinics and communities. Fictional company. Estimated potential.</span>
<h1>One rep has {f['times']:.1f} times the potential of another. {number.capitalize()} moves cut that gap by {f['cut']:.0%}.</h1>
<p class="lead">A company splits Dubai between six sales reps, one group of city districts each.
{rich} gets the most to sell to and {poor} the least.</p>

<div class="two">
<figure class="card"><h3>Now</h3>
{territory_map(study, f['lead'], points, set(), 'Map of the current plan')}
</figure>
<figure class="card"><h3>After {number} moves</h3>
{territory_map(study, f['after'], points, moved, f'Map after {number} moves')}
</figure>
</div>
{MAP_KEY}
<p class="soft">Each label shows a rep and their potential in points. All of Dubai is 1,000 points, so an even share is 167.
Thick outlines mark the areas that moved. Desert areas and Hatta are outside the picture.</p>

<h2>The {number} moves</h2>
{html_table(MOVE_HEADER, move_rows(f), {2, 3})}
<p>{moves_sentence(f)} {f['clinics_moved']} clinics get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total.</p>
<p>These moves depend on our estimates. With the other clinic weights we tried, the same moves cut the gap by {f['least_cut']:.0%} to {f['most_cut']:.0%}.</p>

<h2>What each extra move buys</h2>
{tradeoff_chart(best, simple, len(f['moves']))}
<p>We chose the stopping point by a rule written down first: stop when one more move would remove less than 5% of today's gap. The simple fix means making the single best move, again and again.</p>

<h2>Is this plan unfair? It depends on what you would accept</h2>
<p>A gap means little by itself, because the city is uneven. So we drew 200,000 other ways to split Dubai under each of two rules, and looked at where this plan falls.</p>
<div class="two">
<figure class="card"><h3>Loose rule: uneven workloads are fine</h3>
<div class="big">{percent(f['loose'])}</div>
<p>This plan is less fair than {percent(f['loose'])} of the plans we sampled. Those plans let a rep have up to 85% more or fewer clinics than average.</p>
{histogram(bins[bins['limit'] == LOOSE], markers, 'Gaps of plans sampled under the loose rule')}
</figure>
<figure class="card"><h3>Strict rule: clinics must be shared evenly</h3>
<div class="big">{percent(f['strict'])}</div>
<p>This plan is less fair than {percent(f['strict'])} of the plans we sampled. Those plans keep every rep within 25% of the average number of clinics.</p>
{histogram(bins[bins['limit'] == STRICT], markers, 'Gaps of plans sampled under the strict rule')}
</figure>
</div>
<p><strong>Don't quote either number alone.</strong></p>
<ul>
<li><strong>The loose rule flatters the plan.</strong> {f['checks']['sampled_plans_with_more_uneven_work']:.0%} of those sampled plans share out the clinics even less evenly than this one does.</li>
<li><strong>The plan breaks the strict rule.</strong> One rep has {f['furthest']:.0%} more clinics than average. After the moves, {rep_name(f['furthest_after_rep'])} is still {f['furthest_after']:.0%} away from it.</li>
<li><strong>The estimates matter.</strong> If large clinics count for much more than small ones, {percent(f['strict'])} becomes {percent(f['strict_bigger_gap'])}.</li>
</ul>
<p>We had planned to use the strict rule. We had also written down that we would loosen it for everyone until all three everyday plans fit, and that gave 85%.</p>

<h2>Does it still help if our estimates are wrong?</h2>
<p><strong>Yes, in every setting we tried.</strong> We made random errors of 10% to 30% in the estimates, for single clinics, whole districts and whole clinic types. The moves made the plan fairer in at least {h['fairer']} of the 1,000 cases in each setting. Even in a bad case, the gap was {h['worst_after']} at most. Today's plan never had a typical gap below {h['best_today']}.</p>
<p>Changes in the team matter more than errors. If {h['leaver'].replace(' leaves', '')} leaves and the neighbours share the areas, the gap goes to {h['leaves_after']:.0%}, with or without these moves. Plan again when a rep leaves or joins.</p>
<p>We also looked for a "safer" plan, chosen for its bad cases. It turned out to be the same plan, so there is nothing to trade off.</p>

<h2>Three everyday ways to split the city</h2>
{html_table(PLAN_HEADER, plan_rows(f), {1, 2, 3, 4, 5, 6})}
<p class="soft">Gap is the richest territory minus the poorest, divided by the average. Smaller is fairer. The two rule columns say what share of sampled plans each one is less fair than. * The plan itself breaks that rule.</p>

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
<li><strong>How it ranks among all possible plans.</strong> Our method draws some kinds of plan more often than others. On small maps that moved a rank by up to {worst_loose:.0f} points under the loose rule and {worst_strict:.0f} under the strict one.</li>
<li><strong>The full list of licensed clinics.</strong> Another {extra:,} have a status we could not find a definition for. They are probably licensed too.</li>
</ul>

<h2>The details</h2>
<details><summary>How it works, in plain words</summary>
<ol>
<li>Give each community a potential score from the clinics in it.</li>
<li>Add up each rep's score. The gap is richest minus poorest, divided by the average.</li>
<li>Make another plan: join two neighbouring territories, then split them again at random. Every territory must stay in one piece and inside the workload rule. Repeat 200,000 times.</li>
<li>Count how many of those plans have a smaller gap than ours.</li>
<li>Look for the fairest plan within one move, two moves and so on. A solver (HiGHS) proves whether a fairer one could exist.</li>
</ol>
<p>The sampling method (ReCom, a Markov chain) is used to check whether election maps are fair. I haven't seen it done for sales territories.</p>
</details>
<details><summary>Every number of moves, one by one</summary>
{html_table(["Moves", "Best gap", "How sure", "Simple fix", "Clinics moved", "Average distance"], tradeoff_table(f), {0, 1, 3, 4, 5})}
<p class="soft">Distance is a straight line from each rep's made-up home to their clinics. It is shown so you can see the cost, and is not part of the score.</p>
<h3>If only so many clinics may change rep</h3>
{html_table(["Plan", "Most clinics", "Gap after", "Areas moved", "Clinics moved", "How sure"], clinic_limit_rows(f), {1, 2, 3, 4})}
</details>
<details><summary>Do the moves still help with other estimates?</summary>
{html_table(["Estimate", "Gap before", "Gap after", "Cut"], other_weight_rows(f), {1, 2, 3})}
</details>
<details><summary>What if the estimates are wrong, or something changes?</summary>
{html_table(STRESS_HEADER, stress_rows(f), {1, 2, 3, 4})}
<p class="soft">Each cell is the gap over 1,000 made-up versions of the truth. A bad case is one that only 1 in 10 versions goes above.</p>
{html_table(EVENT_HEADER, event_rows(f), {1, 2})}
<p class="soft">The gap after each event. When a rep leaves, the neighbours share the areas, poorest rep first.</p>
</details>
<details><summary>The checks, set before the results</summary>
{html_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}
<p><strong>Two misses.</strong> The "safer" plan was the same plan, so it could not be better. We had guessed it would miss. And for up to three moves, checking every combination was meant to beat repeating the single best move by 10%. It managed {f['simple_test']['average_improvement']:.1%}. The simple fix is usually as good, but it can get stuck: for Nearest rep, the full search left a gap {one_case:.0%} smaller.</p>
<h3>Harder small maps, added after a review</h3>
<p>The three small maps above are easier than Dubai. So we added {len(hard)} cases with uneven work, under both rules. <strong>{hard_misses} of the {len(hard)} missed the 3-point mark.</strong> The method is stable, but it does not draw all valid plans equally often.</p>
{html_table(HARD_HEADER, hard_map_rows(f), {1, 2, 3, 4, 5})}
{settling_chart(settling, LEAD_PLAN)}
<p class="soft">This plan's rank as each of the four Dubai runs gets longer. The lines should settle and come together.</p>
</details>
<details><summary>Does the rank change with other estimates?</summary>
{html_table(["Less fair than", *(f"{n}, loose" for n in names), *(f"{n}, strict" for n in names)], version_rows(f), set(range(1, 7)))}
<p>We said a plan "depends on the weights" if its rank moves by more than 10 points, leaving out the side check. The largest moves are below.</p>
{html_table(["Largest move, in points", *names], swing_rows(f), {1, 2, 3})}
</details>
<details><summary>Does it change with the workload rule, or the number of reps?</summary>
{html_table(["Workload rule", *names], limit_rows(f), {1, 2, 3})}
<p class="soft">* This plan breaks that rule itself, so the rank only says how it compares with stricter plans.</p>
{html_table(["Reps", "Plan", "Gap", "Less fair than (gap)", "Less fair than (spread)", ""], team_rows(f), {0, 2, 3, 4})}
<p class="soft">Loose rule. Spread is a second measure that looks at every territory, not only the richest and poorest.</p>
</details>
<details><summary>How sure are the ranks?</summary>
<p>We wrote the sampling a second time from scratch. It matched all six headline ranks, with a largest difference of {f['separate_difference'] * 100:.1f} points.</p>
<p>It also showed that a small technical choice, which link to cut when splitting a territory, moves Nearest rep from {nearest['separate_code']:.0%} to {nearest['other_rule']:.0%}. Both choices are reasonable. So treat ranks in the middle of the range as rough. For By city district the same choice moves the rank by {abs(lead['separate_code'] - lead['other_rule']) * 100:.1f} points.</p>
</details>
<p class="soft">Clinics: Dubai Health Authority. Communities: Dubai Municipality. Both from Dubai's open data site, files dated February and November 2026.</p>
"""


def memo_text(f: dict) -> str:
    h = holds_up(f)
    rich, poor = rep_name(f["richest"]), rep_name(f["poorest"])
    return f"""# Memo: Dubai sales territories

*Fictional company. Real clinics and communities. Potential is an estimate in points, not money.*

**Recommendation: move {count_word(len(f['moves']))} areas.** {rich} has {f['times']:.1f} times the potential of {poor}: {f['totals'][f['richest']]:.0f} points against {f['totals'][f['poorest']]:.0f}. An even share would be 167.

{markdown_table(MOVE_HEADER, move_rows(f), {2, 3})}

**What you get.** The gap falls by {f['cut']:.0%}. The richest territory would have {f['after_times']:.1f} times the poorest. With the other estimates we tried, the same moves cut the gap by {f['least_cut']:.0%} to {f['most_cut']:.0%}.

**What it costs.** {f['clinics_moved']} clinics get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total. The average distance from a rep's home to a clinic goes from {f['km_before']:.1f} to {f['km_after']:.1f} km.

**Why stop there.** One more move would remove less than 5% of today's gap.

**Does it hold up?** We made our estimates wrong by 10% to 30% at random. The moves still made the plan fairer in at least {h['fairer']} of cases. If a rep leaves or joins, plan again.

**Is today's plan unusual?** It depends on what you would accept.

- If uneven workloads are fine (up to 85% from average), it is less fair than only {percent(f['loose'])} of the plans we sampled.
- If every rep should be within 25% of the average number of clinics, it is less fair than {percent(f['strict'])} of them. Today's plan breaks that rule, and it still would after these moves: {rep_name(f['furthest_after_rep'])} would be {f['furthest_after']:.0%} away from the average.

**Before you decide**

- Check the areas with the reps. We don't know who has strong relationships there.
- Replace our estimates with your own sales or account data if you have it.
- This shows the plan would be fairer. It does not show it would sell more.
"""


def results_text(f: dict) -> str:
    """Pass marks and results, good or bad."""
    names = list(PLAN_NAMES.values())
    best, h = f["tradeoff_checks"], holds_up(f)
    every = pd.read_csv(RESULTS / "fix_other_weights.csv")
    worse = every.query("plan == 'equal' and version == 'equal'").iloc[0]
    return f"""# Results

Written by `python -m territory.report` from the files in `results/`. The pass marks are in `test_plan.md` and were committed first.
Real clinics and communities. Estimated potential. Made-up company. Loose rule: 85%. Strict rule: 25%.

## Every check

{markdown_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}

### Harder small maps, added after a review

The three small maps in the first line give every area the same work and use a 25% limit. Dubai has uneven work. These cases do too, under both of our limits. The mark is the same, 3 points.

{markdown_table(HARD_HEADER, hard_map_rows(f), {1, 2, 3, 4, 5})}

So a rank compares a plan with the plans this method draws, not with all valid plans.

## Stage 1: how each plan ranks

Six reps. The two rule columns give the share of sampled plans with a smaller gap. * The plan itself breaks that rule.

{markdown_table(PLAN_HEADER, plan_rows(f), {1, 2, 3, 4, 5, 6})}

- The rank depends mostly on how uneven a workload you would accept. That is the main finding.
- The loose rule was fixed in writing before any ranking. It is generous: {f['checks']['sampled_plans_with_more_uneven_work']:.0%} of the plans sampled under it share out clinics less evenly than By city district.
- The estimates matter too. This is the most each rank moves, in points, when the weights change:

{markdown_table(["", *names], swing_rows(f), {1, 2, 3})}

## Stage 1: up to three moves, against the simple fix

The simple fix repeats the single best move. Ours checks every combination. The pass mark was a gap 10% smaller on average. **It missed.**

{markdown_table(["Tested on", "Moves", "Average improvement", "Median", "Ours wins in"], simple_fix_rows(f), {1, 2, 3, 4})}

For two of the three plans both ways gave the same moves. For Nearest rep with three moves, the full search left a gap {f['simple_test']['per_plan']['nearest']['3 moves']:.0%} smaller. So the simple fix is usually as good, but it can get stuck. The slowest full search took {f['simple_test']['slowest_search_seconds']} seconds.

## Stage 2: the best plan for each number of moves

{markdown_table(["Moves", "Best gap", "How sure", "Simple fix", "Clinics moved", "Average distance"], tradeoff_table(f), {0, 1, 3, 4, 5})}

This is By city district. All three plans are in `results/tradeoff.csv`.

- Over 2 to 10 moves and three plans, the best plan's gap is {best['average_improvement']:.0%} smaller than the simple fix's (median {best['median_improvement']:.0%}). In plain gap that is {best['average_difference_in_gap'] * 100:.0f} points on average.
- {best['answers_proven']} of {best['answers']} answers are proven best. The rest ran out of the {best['seconds_allowed']} seconds we allowed.

### The recommended moves under other estimates

{markdown_table(["Estimate", "Gap before", "Gap after", "Cut"], other_weight_rows(f), {1, 2, 3})}

With these estimates the moves cut the gap for By city district and Nearest rep every time. For Equal clinics they do not: if every clinic is worth the same, that plan is already nearly even and the moves make it worse ({worse['before']:.0%} to {worse['after']:.0%}). All of it is in `results/fix_other_weights.csv`.

### If only so many clinics may change rep

{markdown_table(["Plan", "Most clinics", "Gap after", "Areas moved", "Clinics moved", "How sure"], clinic_limit_rows(f), {1, 2, 3, 4})}

## Stage 3: does it hold up?

We looked for a "safer" plan with the same number of moves and a smaller gap in bad cases. **It missed**, as we guessed in writing beforehand. For all three everyday plans, the fairest plan also had the smallest bad-case gap among the {sum(f['stress_checks']['plans_considered'].values()):,} plans we tried. So we recommend the simpler one.

By city district, when the estimates are wrong:

{markdown_table(STRESS_HEADER, stress_rows(f), {1, 2, 3, 4})}

By city district, when something changes. There was no pass mark for these.

{markdown_table(EVENT_HEADER, event_rows(f), {1, 2})}

- Across all three plans and nine settings, the moves made the plan fairer in at least {at_least(f['stress_checks']['best_beats_today_at_least'])} of cases.
- When a new rep joins, the moves bring no benefit here: the gap is {h['joins_after']:.0%} with them and {h['joins_today']:.0%} without.
- These errors are random and centred on our estimates. If our weights are wrong in one direction, the table of other estimates above is the better guide.
"""


PICTURE_CSS = """
text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; fill: #191919; }
.low2 { fill: #dc5c5d; } .low1 { fill: #f4b3b3; } .mid { fill: #dedede; } .high1 { fill: #9dc8f7; } .high2 { fill: #257de0; }
use { stroke: #fff; stroke-width: .6; } .border { fill: none; stroke: #191919; stroke-width: 2.2; stroke-linejoin: round; }
use.moved { fill: none; stroke: #191919; stroke-width: 3.6; } .tag rect { fill: #fff; stroke: #191919; }
.tag text { font-size: 13.5px; text-anchor: middle; } .strong, .title { font-weight: 700; } .title { font-size: 19px; }
"""


def picture(f: dict) -> str:
    """The two maps in one picture for the README."""
    study, points = f["study"], f["study"].points()
    after = f"After {count_word(len(f['moves']))} moves"
    moved = {area for area, _ in f["moves"]}
    height = MAP_WIDTH * (MAP_NORTH - MAP_SOUTH) / (MAP_EAST - MAP_WEST)
    maps = ""
    for number, (title, plan, marked) in enumerate((("Now", f["lead"], set()), (after, f["after"], moved))):
        left = number * (MAP_WIDTH + 30)
        drawn = territory_map(study, plan, points, marked, title)
        maps += f'<text class="title" x="{left + 10}" y="32">{title}</text>'
        maps += drawn.replace("<svg ", f'<svg x="{left}" y="44" width="{MAP_WIDTH}" height="{height:.0f}" ', 1)
    width, height = 2 * MAP_WIDTH + 30, height + 50
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:.0f}" width="{width}" height="{height:.0f}">'
        f'<style>{PICTURE_CSS}</style><rect width="100%" height="100%" fill="#fff"/>{map_definitions(study)}{maps}</svg>\n'
    )


def main() -> None:
    f = collect()
    PICTURE.write_text(picture(f), encoding="utf-8")
    page = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        map_definitions=map_definitions(f["study"]), body=page_body(f)
    )
    PAGE.write_text(page, encoding="utf-8")
    MEMO.write_text(memo_text(f), encoding="utf-8")
    WRITE_UP.write_text(results_text(f), encoding="utf-8")
    print(f"Wrote {PAGE.relative_to(ROOT)} ({len(page) // 1024} KB), docs/maps.svg, {MEMO.relative_to(ROOT)} and {WRITE_UP.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
