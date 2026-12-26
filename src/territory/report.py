"""Write the results page and the memo from the files in results/.

Run it with:  python -m territory.report
"""

from pathlib import Path
from string import Template

import pandas as pd

from territory.charts import (
    MAP_EAST, MAP_NORTH, MAP_SOUTH, MAP_WEST, MAP_WIDTH, histogram, map_definitions, settling_chart, territory_map, tradeoff_chart,
)
from territory.estimate import VERSIONS
from territory.facts import LEAD_PLAN, LOOSE, STRICT, at_least, collect, count_word, percent, tradeoff_rows
from territory.live_page import live_page
from territory.paths import RESULTS, ROOT
from territory.plans import PLAN_NAMES
from territory.suggest import rep_name
from territory.tables import (
    ALL_ERRORS_HEADER,
    CURVE_HEADER,
    EVENT_HEADER,
    HARD_HEADER,
    MOVE_HEADER,
    OPTION_HEADER,
    PLAN_HEADER,
    RANDOM_HEADER,
    STRESS_HEADER,
    all_errors_rows,
    check_rows,
    clinic_limit_rows,
    curve_rows,
    event_rows,
    hard_map_rows,
    html_table,
    limit_rows,
    markdown_table,
    move_rows,
    option_rows,
    other_weight_rows,
    plan_rows,
    random_map_rows,
    simple_fix_rows,
    stress_rows,
    swing_rows,
    team_rows,
    tradeoff_table,
    version_rows,
)

TEMPLATE = Path(__file__).parent / "templates" / "page.html"
PAGE = ROOT / "docs" / "index.html"
LIVE = ROOT / "docs" / "app.html"
PICTURE = ROOT / "docs" / "maps.svg"
MEMO = ROOT / "docs" / "memo.md"
WRITE_UP = ROOT / "docs" / "results.md"

STOP_LOOK_AHEAD = 8  # the number of moves we show beside our stopping point
MAP_KEY = (
    '<div class="key"><span><i style="background:var(--low2)"></i>over 25% below average</span>'
    '<span><i style="background:var(--low1)"></i>below</span>'
    '<span><i style="background:var(--mid)"></i>about average</span>'
    '<span><i style="background:var(--high1)"></i>above</span>'
    '<span><i style="background:var(--high2)"></i>over 25% above</span></div>'
)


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
    worst = after["bad_case"].idxmax()
    together = {row["error"]: row for row in f["reviews"]["every_error_at_once"] if row["plan"] == LEAD_PLAN}
    return {
        "worst_after": f"{after.loc[worst, 'bad_case']:.0%}",
        "worst_typical": f"{after.loc[worst, 'typical']:.0%}",
        "worst_today": f"{today.set_index(['kind', 'error']).loc[(after.loc[worst, 'kind'], after.loc[worst, 'error']), 'typical']:.0%}",
        "every_plan": at_least(f["stress_checks"]["best_beats_today_at_least"]),
        "together": together,
        "fairer": at_least(after["fairer_than_today"].min()),
        "joins_today": events.loc["new_rep_joins", "today"].iloc[0],
        "joins_after": events.loc["new_rep_joins", "best"].iloc[0],
        "leaver": events.loc["rep_leaves", "best"].idxmax(),
        "leaves_after": events.loc["rep_leaves", "best"].max(),
        "leaves_today": events.loc["rep_leaves", "today"].max(),
    }


def lean(f: dict) -> str:
    """Why the sample leans, and what that means for the Dubai ranks."""
    loose, strict = f["reviews"]["random_small_maps"]
    return (
        "The reason is known. The method draws a plan more often when its territories can be linked up in more ways, which "
        f"favours compact shapes. Allowing for that cuts the typical miss under the loose rule from {loose['typical_miss'] * 100:.1f} "
        f"points to {loose['typical_miss_once_trees_are_counted'] * 100:.1f}, but we can only do it on small maps. Under the loose "
        f"rule the sampled rank was too low on {loose['too_low']:.0%} of these maps, so our Dubai ranks there are probably too low as "
        f"well. Under the strict rule it was too low on {strict['too_low']:.0%}, so we can't say which way those are off."
    )


def rep_changes(f: dict) -> str:
    """How many facilities each rep gains or loses. Reps with no change are left out."""
    changed = [rep for rep in f["clinics"] if f["clinics"][rep] != f["clinics_after"][rep]]
    parts = [f"{rep_name(rep)} goes from {f['clinics'][rep]:,.0f} facilities to {f['clinics_after'][rep]:,.0f}"
             for rep in sorted(changed, key=lambda rep: f["clinics"][rep] - f["clinics_after"][rep])]
    return " and ".join(parts) + "."


def why_stop(f: dict) -> str:
    """The stopping rule, how sure we are, and what going on would give."""
    line, longer = tradeoff_rows(f["tradeoff"], LEAD_PLAN), f["reviews"]["one_more_move"]
    stop, more = line.iloc[len(f["moves"])], line.iloc[STOP_LOOK_AHEAD]
    sure = f"The solver proved that {count_word(longer['moves'])} moves can't remove more than that." if longer["stopping_point_proven"] else \
        "That is the best we found. We could not prove that nothing better exists."
    return (
        f"We wrote a rule down first: stop when one more move would remove less than 5% of today's gap. {sure} "
        f"The rule looks only one move ahead. Going to {count_word(STOP_LOOK_AHEAD)} moves would cut the gap to {more['gap']:.0%}, "
        f"for {more['clinics_moved'] - stop['clinics_moved']} more facilities."
    )


def fewer_clinics(f: dict) -> str:
    option = f["fewer_clinics"]
    return (f"By smallest change we mean the fewest areas. If you would rather move fewer facilities, {count_word(option['areas_moved'])} "
            f"areas with {option['clinics_moved']} facilities bring the gap to {option['gap']:.0%}, almost the same as {f['after_gap']:.0%}.")


def strict_note(f: dict) -> str:
    alike = f["reviews"]["rank_by_unevenness"]["as_uneven_as_this_plan"]
    return (f"One rep has {f['furthest']:.0%} more facilities than average, so the {percent(f['strict'])} compares it with a group it "
            f"could never be in. Among sampled plans about as uneven as itself, {percent(alike['rank'])} are fairer.")


def assumptions(whose: str = "my") -> str:
    """Said near the top of everything we publish."""
    return (f"There is no staff data, so the real size of each facility is not known. Potential comes from the type of facility and size "
            f"weights that are {whose} assumptions. It is not sales.")


def across_the_team(f: dict) -> str:
    """The cut is about the highest and lowest rep, and those are not the same two reps before and after."""
    high, low = f["after_richest"], f["after_poorest"]
    return (f"The gap is between the highest and lowest rep in the whole team. Today that is {rep_name(f['richest'])} and "
            f"{rep_name(f['poorest'])}. After the moves it is {rep_name(high)} with {f['after_totals'][high]:.0f} points and "
            f"{rep_name(low)} with {f['after_totals'][low]:.0f}.")


def equal_numbers(f: dict) -> str:
    e = f["even"]
    return (f"Give six reps about the same number of health facilities, each within {e['limit']:.0%} of the average. The typical plan "
            f"we sampled then has a gap of {e['number_gap']:.0%} in the number of facilities, but {e['potential_gap']:.0%} in potential. "
            f"With the other weights we tried, the gap in potential is {e['least']:.0%} to {e['most']:.0%}.")


SAMPLE_LEANS = ("The sampling leans towards some plans, mostly ones with compact territories. So \"typical\" means typical of the plans "
                "this method draws, not of all possible plans.")


def strict_choice(f: dict) -> str:
    """What it takes to keep every rep within 25%, as a choice and not as a replacement for the recommendation."""
    found, count = f["strict_option"], len(f["moves"])
    first, second = found["options"]
    fewer = found["one_move_fewer"]
    assert fewer["possible"] is False and first["moves_allowed"] == fewer["moves"] + 1  # so "at least" is proven
    same = {f"{area}>{rep}" for area, rep in f["moves"]} <= set(first["moves"].split("; "))
    extra = f"They are the {count_word(count)} moves above plus {count_word(first['areas_moved'] - count)} more. " if same else ""
    proven = [option["proven"] for option in (first, second)]
    sure = "Both are proven to be the fairest for that many moves." if all(proven) else \
        "Neither is proven to be the best for that many moves." if not any(proven) else \
        f"Only the {count_word((first if proven[0] else second)['areas_moved'])}-move plan is proven to be the fairest for that many moves."
    return (
        f"The {count_word(count)} moves leave {rep_name(f['furthest_after_rep'])} with {f['furthest_after']:.0%} more facilities than average. "
        f"If every rep must be within {found['limit']:.0%}, it takes at least {count_word(first['moves_allowed'])} moves. "
        f"The solver showed that {count_word(fewer['moves'])} can't do it. "
        f"The best {count_word(first['areas_moved'])} moves we found give {first['clinics_moved']} facilities a new rep and leave a gap of "
        f"{first['gap']:.1%}. {extra}With {count_word(second['areas_moved'])} moves and {second['clinics_moved']} facilities the gap is {second['gap']:.1%}. {sure}"
    )


def strict_rank(f: dict) -> str:
    first, second = f["strict_option"]["options"]
    return (f"Among the plans we sampled that keep every rep within {STRICT:.0%}, the {count_word(first['areas_moved'])}-move plan is less fair than "
            f"{percent(first['less_fair_than_strict'])} and the {count_word(second['areas_moved'])}-move plan than {percent(second['less_fair_than_strict'])}.")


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
        max([abs(m["difference"]) for m in hard if m["limit"] == limit]
            + [r["worst_miss"] for r in f["reviews"]["random_small_maps"] if r["limit"] == limit]) * 100
        for limit in (LOOSE, STRICT)
    )
    extra = f["data"]["clinics_with_aex"] - f["data"]["active_clinics"]
    curve, together = f["reviews"]["rank_by_unevenness"]["curve"], h["together"]
    one_case = f["simple_test"]["per_plan"]["nearest"]["3 moves"]
    return f"""
<span class="badge">Real Dubai health facilities and communities. Fictional company. Estimated potential.</span>
<h1>One rep has {f['times']:.1f} times the potential of another. {number.capitalize()} moves cut the gap between the team's highest and lowest rep by {f['cut']:.0%}.</h1>
<p class="lead">A company splits Dubai between six sales reps, one group of city districts each.
{rich} gets the most to sell to and {poor} the least.</p>
<p><a href="app.html">Open the live demo</a> to move areas yourself.</p>
<p><strong>Read this first.</strong> {assumptions()} "Health facilities" means everything with a licence: clinics, pharmacies, opticians, laboratories, hospitals and more.</p>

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
<p>{moves_sentence(f)} {f['clinics_moved']} health facilities get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total. {rep_changes(f)}</p>
<p>{across_the_team(f)}</p>
<p>These moves depend on our estimates. With the other facility weights we tried, the same moves cut the gap by {f['least_cut']:.0%} to {f['most_cut']:.0%}.</p>

<h2>What each extra move buys</h2>
{tradeoff_chart(best, simple, len(f['moves']))}
<p>{why_stop(f)}</p>
<p>{fewer_clinics(f)}</p>
<p class="soft">The simple fix means making the single best move, again and again. At {number} moves ours leaves a gap {f['better_at_stop']:.0%} smaller. "Proven" means proven under our weights, with every territory in one piece and every rep within 85% of the average number of facilities.</p>

<h2>Your choice: the recommended plan, or even workloads</h2>
<p class="soft">Added after the results were known, so it has no pass mark. The recommendation above has not changed.</p>
<p>{strict_choice(f)}</p>
{html_table(OPTION_HEADER, option_rows(f), {1, 2, 3, 4, 5, 6})}
<p class="soft">* This plan breaks the 25% rule itself, so it could never be in that group.</p>
<p>{strict_rank(f)} So the choice is yours. The recommended plan moves fewer areas. It has {number} moves because of the stopping rule we wrote down first, not because of the 85% limit, which today's plan already meets. Even workloads costs more moves and keeps every rep within 25% of the average number of facilities.</p>

<h2>Is this plan unfair?</h2>
<h3>Equal numbers aren't enough</h3>
<div class="two">
<div class="card"><h3>Typical gap in the number of facilities</h3><div class="big">{f['even']['number_gap']:.0%}</div></div>
<div class="card"><h3>Typical gap in potential, same plans</h3><div class="big">{f['even']['potential_gap']:.0%}</div></div>
</div>
<p>{equal_numbers(f)} <strong>So counting facilities doesn't tell you if a split is fair.</strong> Some areas hold bigger facilities than others.</p>
<p class="soft">Added after the results were known, so it has no pass mark. It uses {f['even']['plans']:,} plans we had already sampled. {SAMPLE_LEANS}</p>

<h3>How this plan ranks depends on what you would accept</h3>
<p>A gap means little by itself, because the city is uneven. So we drew 200,000 other ways to split Dubai under each of two rules, and looked at where this plan falls.</p>
<div class="two">
<figure class="card"><h3>Loose rule: uneven workloads are fine</h3>
<div class="big">{percent(f['loose'])}</div>
<p>This plan is less fair than {percent(f['loose'])} of the plans we sampled. Those plans let a rep have up to 85% more or fewer facilities than average.</p>
{histogram(bins[bins['limit'] == LOOSE], markers, 'Gaps of plans sampled under the loose rule')}
</figure>
<figure class="card"><h3>Strict rule: facilities must be shared evenly</h3>
<div class="big">{percent(f['strict'])}</div>
<p>This plan is less fair than {percent(f['strict'])} of the plans we sampled. Those plans keep every rep within 25% of the average number of facilities.</p>
{histogram(bins[bins['limit'] == STRICT], markers, 'Gaps of plans sampled under the strict rule')}
</figure>
</div>
<p><strong>Don't quote either number alone.</strong></p>
<ul>
<li><strong>The loose rule flatters the plan.</strong> {f['checks']['sampled_plans_with_more_uneven_work']:.0%} of those sampled plans share out the facilities even less evenly than this one does. Count only those within {curve[2]['cap']:.0%} of the average and {percent(f['loose'])} becomes {percent(curve[2]['rank'])}. Within {curve[-1]['cap']:.0%}, it becomes {percent(curve[-1]['rank'])}.</li>
<li><strong>The plan breaks the strict rule.</strong> {strict_note(f)} After the moves, {rep_name(f['furthest_after_rep'])} is still {f['furthest_after']:.0%} away from the average.</li>
<li><strong>The estimates matter.</strong> If large facilities count for much more than small ones, {percent(f['strict'])} becomes {percent(f['strict_bigger_gap'])}.</li>
</ul>
<p>We had planned to use the strict rule. We had also written down that we would loosen it for everyone until all three everyday plans fit, and that gave 85%.</p>

<h2>Does it still help if our estimates are wrong?</h2>
<p><strong>Mostly yes.</strong> We made up 1,000 versions of the truth for each of nine settings, with random errors of 10% to 30% for single facilities, whole districts or whole facility types. The moves made this plan fairer in at least {h['fairer']} of them, and {h['every_plan']} across all three everyday plans. These are shares of made-up cases, not the chance that it works for you.</p>
<p>The benefit can shrink a lot. In the worst setting the typical gap fell from {h['worst_today']} to {h['worst_typical']}, and 1 case in 10 was still above {h['worst_after']}. With all three kinds of error at once, the moves helped in {together[0.3]['fairer_than_today']:.0%} of cases at 30% and {together[0.5]['fairer_than_today']:.0%} at 50%, where the typical cut was {together[0.5]['typical_cut']:.0%}.</p>
<p>Changes in the team matter more than errors. If {h['leaver'].replace(' leaves', '')} leaves and the neighbours share the areas, the gap goes to {h['leaves_after']:.0%}, with or without these moves. Plan again when a rep leaves or joins.</p>
<p>We also looked for a "safer" plan, chosen for its bad cases. It turned out to be the same plan, so there is nothing to trade off.</p>

<h2>Three everyday ways to split the city</h2>
{html_table(PLAN_HEADER, plan_rows(f), {1, 2, 3, 4, 5, 6})}
<p class="soft">Gap is the richest territory minus the poorest, divided by the average. Smaller is fairer. The two rule columns say what share of sampled plans each one is less fair than. * The plan itself breaks that rule.</p>

<h2>What is real and what is not</h2>
<div class="three">
<div class="card"><h3>Real</h3><p>{f['data']['active_clinics']:,} licensed facilities and {f['data']['communities']} community shapes from Dubai's open data. We placed {f['data']['placed_share']:.1%} of the facilities.</p></div>
<div class="card"><h3>Estimated</h3><p>Potential. We gave each type of facility a weight, from 0.5 for a school nurse's room to 120 for a large hospital. These are assumptions, not sales.</p></div>
<div class="card"><h3>Made up</h3><p>The company, its six reps, where they live and all three plans.</p></div>
</div>

<h2>What this cannot tell you</h2>
<ul>
<li><strong>That a fairer plan earns more.</strong> It shows a plan is fairer, nothing else.</li>
<li><strong>What each facility buys.</strong> Two facilities of the same type can be very different sizes.</li>
<li><strong>How it ranks among all possible plans.</strong> Our method draws some kinds of plan more often than others. On small maps that moved a rank by up to {worst_loose:.0f} points under the loose rule and {worst_strict:.0f} under the strict one. We can't correct for it on a map the size of Dubai.</li>
<li><strong>The full list of licensed facilities.</strong> Another {extra:,} have a status we could not find a definition for. They are probably licensed too.</li>
</ul>

<h2>The details</h2>
<details><summary>How it works, in plain words</summary>
<ol>
<li>Give each community a potential score from the facilities in it.</li>
<li>Add up each rep's score. The gap is richest minus poorest, divided by the average.</li>
<li>Make another plan: join two neighbouring territories, then split them again at random. Every territory must stay in one piece and inside the workload rule. Repeat 200,000 times.</li>
<li>Count how many of those plans have a smaller gap than ours.</li>
<li>Look for the fairest plan within one move, two moves and so on. A quick search finds it, and a solver (HiGHS) proves whether a fairer one could exist. For Dubai the solver never found anything better than the quick search.</li>
</ol>
<p>The sampling method (ReCom, a Markov chain) is used to check whether election maps are fair. I haven't seen it done for sales territories.</p>
</details>
<details><summary>Every number of moves, one by one</summary>
{html_table(["Moves", "Best gap", "How sure", "Simple fix", "Facilities moved", "Average distance"], tradeoff_table(f), {0, 1, 3, 4, 5})}
<p class="soft">Distance is a straight line from each rep's made-up home to their facilities. It is shown so you can see the cost, and is not part of the score.</p>
<h3>If only so many facilities may change rep</h3>
{html_table(["Plan", "Most facilities", "Gap after", "Areas moved", "Facilities moved", "How sure"], clinic_limit_rows(f), {1, 2, 3, 4})}
</details>
<details><summary>Do the moves still help with other estimates?</summary>
{html_table(["Estimate", "Gap before", "Gap after", "Cut"], other_weight_rows(f), {1, 2, 3})}
</details>
<details><summary>What if the estimates are wrong, or something changes?</summary>
{html_table(STRESS_HEADER, stress_rows(f), {1, 2, 3, 4})}
<p class="soft">Each cell is the gap over 1,000 made-up versions of the truth. A bad case is one that only 1 in 10 versions goes above.</p>
{html_table(ALL_ERRORS_HEADER, all_errors_rows(f), {2, 3, 4, 5})}
<p class="soft">Added after the results, so it has no pass mark. The single errors above were too gentle a test.</p>
{html_table(EVENT_HEADER, event_rows(f), {1, 2})}
<p class="soft">The gap after each event. When a rep leaves, the neighbours share the areas, poorest rep first.</p>
</details>
<details><summary>The checks, set before the results</summary>
{html_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}
<p><strong>Two misses.</strong> The "safer" plan was the same plan, so it could not be better. We had guessed it would miss. And for up to three moves, checking every combination was meant to beat repeating the single best move by 10%. It managed {f['simple_test']['average_improvement']:.1%}. The simple fix is usually as good, but it can get stuck: for Nearest rep, the full search left a gap {one_case:.0%} smaller.</p>
<h3>Harder small maps, added after the results</h3>
<p>The three small maps above are easier than Dubai. So we added {len(hard)} cases with uneven work, under both rules. <strong>{hard_misses} of the {len(hard)} missed the 3-point mark.</strong> The method is stable, but it does not draw all valid plans equally often.</p>
{html_table(HARD_HEADER, hard_map_rows(f), {1, 2, 3, 4, 5})}
<p>Then we made random small maps, each with a plan picked at random.</p>
{html_table(RANDOM_HEADER, random_map_rows(f), {0, 1, 2, 3, 4, 5})}
<p class="soft">{lean(f)}</p>
{settling_chart(settling, LEAD_PLAN)}
<p class="soft">This plan's rank as each of the four Dubai runs gets longer. The lines should settle and come together.</p>
</details>
<details><summary>Does the rank change with other estimates?</summary>
{html_table(["Less fair than", *(f"{n}, loose" for n in names), *(f"{n}, strict" for n in names)], version_rows(f), set(range(1, 7)))}
<p>We said a plan "depends on the weights" if its rank moves by more than 10 points, leaving out the side check. The largest moves are below. Under one of those estimates the four runs for Nearest rep differed by 2.2 points, a little over the 2 points we allow for the main estimates.</p>
{html_table(["Largest move, in points", *names], swing_rows(f), {1, 2, 3})}
</details>
<details><summary>Does it change with the workload rule, or the number of reps?</summary>
{html_table(CURVE_HEADER, curve_rows(f), {1, 2})}
<p class="soft">By city district, using the plans sampled under the loose rule. Added after the results.</p>
{html_table(["Workload rule", *names], limit_rows(f), {1, 2, 3})}
<p class="soft">* This plan breaks that rule itself, so the rank only says how it compares with stricter plans.</p>
{html_table(["Reps", "Plan", "Gap", "Less fair than (gap)", "Less fair than (spread)", ""], team_rows(f), {0, 2, 3, 4})}
<p class="soft">Loose rule. Spread is a second measure that looks at every territory, not only the richest and poorest.</p>
</details>
<details><summary>How sure are the ranks?</summary>
<p>We wrote the sampling a second time from scratch. It matched all six headline ranks, with a largest difference of {f['separate_difference'] * 100:.1f} points.</p>
<p>It also showed that a small technical choice, which link to cut when splitting a territory, moves Nearest rep from {nearest['separate_code']:.0%} to {nearest['other_rule']:.0%}. Both choices are reasonable. So treat ranks in the middle of the range as rough. For By city district the same choice moves the rank by {abs(lead['separate_code'] - lead['other_rule']) * 100:.1f} points.</p>
</details>
<p class="soft">Facilities: Dubai Health Authority. Communities: Dubai Municipality. Both from Dubai's open data site, files dated February and November 2026.</p>
"""


def memo_text(f: dict) -> str:
    h = holds_up(f)
    rich, poor = rep_name(f["richest"]), rep_name(f["poorest"])
    return f"""# Memo: Dubai sales territories

*Fictional company. Real health facilities (clinics, pharmacies, opticians, hospitals and more) and communities. {assumptions("our own")}*

**Recommendation: move {count_word(len(f['moves']))} areas.** {rich} has {f['times']:.1f} times the potential of {poor}: {f['totals'][f['richest']]:.0f} points against {f['totals'][f['poorest']]:.0f}. An even share would be 167.

{markdown_table(MOVE_HEADER, move_rows(f), {2, 3})}

**What you get.** The gap between the team's highest and lowest rep falls by {f['cut']:.0%}, from {f['gap']:.0%} of an even share to {f['after_gap']:.0%}. {across_the_team(f).split('. ', 1)[1]} The richest territory would have {f['after_times']:.1f} times the potential of the poorest. With the other estimates we tried, the same moves cut the gap by {f['least_cut']:.0%} to {f['most_cut']:.0%}.

**What it costs.** {f['clinics_moved']} health facilities get a new rep, {f['clinics_moved'] / f['data']['placed']:.0%} of the total. {rep_changes(f)} The average distance from a rep's home to a facility goes from {f['km_before']:.1f} to {f['km_after']:.1f} km.

**Why stop there.** {why_stop(f)}

**A lighter option.** {fewer_clinics(f)}

**Or choose even workloads.** {strict_choice(f)} {strict_rank(f)} (Added after the results were known.)

**Does it hold up?** We made our estimates wrong by 10% to 30% at random. The moves still made this plan fairer in at least {h['fairer']} of the made-up cases, and {h['every_plan']} across all three plans we tried. With every kind of error at once, at 50%, it was {h['together'][0.5]['fairer_than_today']:.0%}. If a rep leaves or joins, plan again.

**Is today's plan unfair?** Equal numbers aren't enough to tell. {equal_numbers(f)} (Added after the results were known. {SAMPLE_LEANS})

How today's plan ranks depends on what you would accept.

- If uneven workloads are fine (up to 85% from average), it is less fair than only {percent(f['loose'])} of the plans we sampled.
- If every rep should be within 25% of the average number of facilities, it is less fair than {percent(f['strict'])} of them. Today's plan breaks that rule, so it could never be in that group. After these moves it would still break it: {rep_name(f['furthest_after_rep'])} would be {f['furthest_after']:.0%} away from the average.

**Before you decide**

- Check the areas with the reps. We don't know who has strong relationships there.
- Agree how open deals, contracts and commission pass over. None of that is in these numbers.
- Replace our estimates with your own sales or account data if you have it.
- This shows the plan would be fairer. It does not show it would sell more.
"""


def results_text(f: dict) -> str:
    """Pass marks and results, good or bad."""
    names = list(PLAN_NAMES.values())
    best, h = f["tradeoff_checks"], holds_up(f)
    every = pd.read_csv(RESULTS / "fix_other_weights.csv")
    worse = every[every["cut"] < 0]
    assert set(worse["plan"]) == {"equal"}  # the sentence below names this plan
    failures = " and ".join(f"\"{VERSIONS[row.version]}\" ({row.before:.0%} to {row.after:.0%})" for row in worse.itertuples())
    longer = f["reviews"]["one_more_move"]
    return f"""# Results

Written by `python -m territory.report` from the files in `results/`. The pass marks are in `test_plan.md` and were committed first.
Real health facilities and communities. Estimated potential. Made-up company. Loose rule: 85%. Strict rule: 25%.

{assumptions()} "Health facilities" means everything with a licence: clinics, pharmacies, opticians, laboratories, hospitals and more.

## Every check

{markdown_table(["Check", "Pass mark", "Result", ""], check_rows(f), set())}

### Harder small maps, added after the results

The three small maps in the first line give every area the same work and use a 25% limit. Dubai has uneven work. These cases do too, under both of our limits. The mark is the same, 3 points.

{markdown_table(HARD_HEADER, hard_map_rows(f), {1, 2, 3, 4, 5})}

Then we made random 12-area maps with uneven work, each with a plan picked at random. No pass mark, because we knew what to expect.

{markdown_table(RANDOM_HEADER, random_map_rows(f), {0, 1, 2, 3, 4, 5})}

{lean(f)} So a rank compares a plan with the plans this method draws, not with all valid plans.

## Equal numbers aren't enough

Added after the results were known, so it has no pass mark. {equal_numbers(f)} The side check where every facility counts the same is left out, because there potential is the number of facilities. {SAMPLE_LEANS}

## Stage 1: how each plan ranks

Six reps. The two rule columns give the share of sampled plans with a smaller gap. * The plan itself breaks that rule.

{markdown_table(PLAN_HEADER, plan_rows(f), {1, 2, 3, 4, 5, 6})}

- The rank depends mostly on how uneven a workload you would accept. That is the main finding.
- The loose rule was fixed in writing before any ranking. It is generous: {f['checks']['sampled_plans_with_more_uneven_work']:.0%} of the plans sampled under it share out facilities less evenly than By city district. Counting only the more even ones changes the rank a lot (added after the results):

{markdown_table(CURVE_HEADER, curve_rows(f), {1, 2})}

- By city district breaks the strict rule. {strict_note(f)}
- The estimates matter too. This is the most each rank moves, in points, when the weights change:

{markdown_table(["", *names], swing_rows(f), {1, 2, 3})}

## Stage 1: up to three moves, against the simple fix

The simple fix repeats the single best move. Ours checks every combination. The pass mark was a gap 10% smaller on average. **It missed.**

{markdown_table(["Tested on", "Moves", "Average improvement", "Median", "Ours wins in"], simple_fix_rows(f), {1, 2, 3, 4})}

For two of the three plans both ways gave the same moves. For Nearest rep with three moves, the full search left a gap {f['simple_test']['per_plan']['nearest']['3 moves']:.0%} smaller. So the simple fix is usually as good, but it can get stuck. The slowest full search took {f['simple_test']['slowest_search_seconds']} seconds.

## Stage 2: the best plan for each number of moves

{markdown_table(["Moves", "Best gap", "How sure", "Simple fix", "Facilities moved", "Average distance"], tradeoff_table(f), {0, 1, 3, 4, 5})}

This is By city district. All three plans are in `results/tradeoff.csv`.

- Over 2 to 10 moves and three plans, the best plan's gap is {best['average_improvement']:.0%} smaller than the simple fix's (median {best['median_improvement']:.0%}). In plain gap that is {best['average_difference_in_gap'] * 100:.0f} points on average.
- Most of that comes from long lists of moves: {f['better_few']:.0%} for 2 to 5 moves, {f['better_many']:.0%} for 6 to 10. For By city district at {len(f['moves'])} moves it is {f['better_at_stop']:.0%}.
- The solver never beat our own quick search on these plans. What it added is proof. "Proven" means under our weights, the 85% limit and territories in one piece.
- To check our stopping point we gave the solver up to {longer['seconds_allowed'] // 60} minutes on {count_word(longer['moves'])} moves. Going on would need a gap of {longer['gap_needed_to_continue']:.1%} or less. The solver showed that nothing below {longer['lowest_possible']:.1%} is possible{', so the stopping point is proven' if longer['stopping_point_proven'] else ', so the stopping point is not proven'}. {why_stop(f).split('. ', 2)[2]}
- {best['answers_proven']} of {best['answers']} answers are proven best. The rest ran out of the {best['seconds_allowed']} seconds we allowed.

### If every rep must be within 25% of the average number of facilities

Added after the results were known, so it has no pass mark. The recommendation has not changed.

{strict_choice(f)} The solver had up to {f['strict_option']['seconds_allowed'] // 60} minutes for each. It ruled out gaps below {f['strict_option']['options'][0]['lowest_possible']:.0%} for {count_word(f['strict_option']['options'][0]['moves_allowed'])} moves and below {f['strict_option']['options'][1]['lowest_possible']:.0%} for {count_word(f['strict_option']['options'][1]['moves_allowed'])}.

{markdown_table(OPTION_HEADER, option_rows(f), {1, 2, 3, 4, 5, 6})}

\\* This plan breaks the 25% rule itself. {strict_rank(f)} Everything is in `results/added_checks.json`.

### The recommended moves under other estimates

{markdown_table(["Estimate", "Gap before", "Gap after", "Cut"], other_weight_rows(f), {1, 2, 3})}

With these estimates the moves cut the gap for By city district and Nearest rep every time. **For Equal facilities they fail under {count_word(len(worse))} of them, and make the plan less fair:** {failures}. All of it is in `results/fix_other_weights.csv`.

### If only so many facilities may change rep

{markdown_table(["Plan", "Most facilities", "Gap after", "Areas moved", "Facilities moved", "How sure"], clinic_limit_rows(f), {1, 2, 3, 4})}

## Stage 3: does it hold up?

We looked for a "safer" plan with the same number of moves and a smaller gap in bad cases. **It missed**, as we guessed in writing beforehand. For all three everyday plans, the fairest plan also had the smallest bad-case gap among the {sum(f['stress_checks']['plans_considered'].values()):,} plans we tried. So we recommend the simpler one.

By city district, when the estimates are wrong:

{markdown_table(STRESS_HEADER, stress_rows(f), {1, 2, 3, 4})}

By city district, when something changes. There was no pass mark for these.

{markdown_table(EVENT_HEADER, event_rows(f), {1, 2})}

All three kinds of error on top of each other, added after the results, so with no pass mark:

{markdown_table(ALL_ERRORS_HEADER, all_errors_rows(f), {2, 3, 4, 5})}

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
    LIVE.write_text(live_page(f), encoding="utf-8")
    MEMO.write_text(memo_text(f), encoding="utf-8")
    WRITE_UP.write_text(results_text(f), encoding="utf-8")
    print(f"Wrote {PAGE.relative_to(ROOT)} ({len(page) // 1024} KB), docs/app.html, docs/maps.svg, {MEMO.relative_to(ROOT)} and {WRITE_UP.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
