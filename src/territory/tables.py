"""The tables on the page, the memo and the results write-up. All numbers come from results/."""

from html import escape

from territory.estimate import VERSIONS
from territory.facts import LEAD_PLAN, LOOSE, STRICT, count_word, largest_swing, other_versions, percent, rank_of, tradeoff_rows
from territory.plans import PLAN_NAMES
from territory.suggest import rep_name


def markdown_table(header: list[str], rows: list[list], numeric: set[int]) -> str:
    """The same table for a Markdown file."""
    marks = ["---:" if i in numeric else "---" for i in range(len(header))]
    lines = [header, marks, *rows]
    return "\n".join("| " + " | ".join(str(value) for value in line) + " |" for line in lines)


def html_table(header: list[str], rows: list[list], numeric: set[int]) -> str:
    """A plain table. Columns listed in numeric are lined up on the right."""

    def cells(tag: str, row: list) -> str:
        return "".join(
            f'<{tag}{" class=n" if i in numeric else ""}>{escape(str(value))}</{tag}>'
            for i, value in enumerate(row)
        )

    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    return f'<div class="scroll"><table><tr>{cells("th", header)}</tr>{body}</table></div>'


def move_rows(f: dict) -> list[list]:
    """Each move, in an order that keeps every territory in one piece."""
    study, points = f["study"], f["study"].points()
    rows, moved = [], {}
    for area, rep in f["moves"]:
        waits_for = [study.names[n] for n in study.graph[area] if moved.get(n) == rep]
        touches_now = any(f["lead"][n] == rep for n in study.graph[area])
        rows.append(
            [
                study.names[area],
                f"{rep_name(f['lead'][area])} to {rep_name(rep)}",
                f"{points[area]:.0f}",
                study.clinics[area],
                "any time" if touches_now or not waits_for else f"after {waits_for[0]}",
            ]
        )
        moved[area] = rep
    return rows


MOVE_HEADER = ["Area", "Move", "Points", "Facilities", "When"]
HARD_HEADER = ["Map", "Rule", "Valid plans", "Exact rank", "Sampled rank", "Off by, in points"]
PLAN_HEADER = ["Plan", "Gap today", "Loose rule", "Strict rule", "Sensible stop", "Gap after", "Facilities moved"]


def marked_rank(f: dict, plan: str, limit: float) -> str:
    """The rank, with a star if the plan breaks the rule it is being compared under."""
    row = rank_of(f["ranking"], plan, limit)
    return percent(row["less_fair_than"]) + (" *" if row["breaks_limit"] else "")


def plan_rows(f: dict) -> list[list]:
    rows = []
    for plan, name in PLAN_NAMES.items():
        line = tradeoff_rows(f["tradeoff"], plan)
        stop = line.iloc[f["tradeoff_checks"]["where_to_stop"][plan]]
        rows.append(
            [
                name,
                f"{line['gap'].iloc[0]:.0%}",
                marked_rank(f, plan, LOOSE),
                marked_rank(f, plan, STRICT),
                f"{stop['moves_allowed']} moves",
                f"{stop['gap']:.0%}",
                stop["clinics_moved"],
            ]
        )
    return rows


def version_rows(f: dict) -> list[list]:
    return [
        [name]
        + [
            percent(rank_of(f["ranking"], plan, limit, version)["less_fair_than"])
            for limit in (LOOSE, STRICT)
            for plan in PLAN_NAMES
        ]
        for version, name in VERSIONS.items()
    ]


def swing_rows(f: dict) -> list[list]:
    """How far each plan's rank moves under the other estimates, at both workload rules."""
    rows = []
    for limit in (LOOSE, STRICT):
        row = [f"{limit:.0%} rule"]
        for plan in PLAN_NAMES:
            row.append(f"{largest_swing(f['ranking'], plan, limit) * 100:.0f}")
        rows.append(row)
    return rows


def team_rows(f: dict) -> list[list]:
    rows = []
    for reps in (4, 6, 8):
        for plan, name in PLAN_NAMES.items():
            gap_row = rank_of(f["ranking"], plan, LOOSE, reps=reps)
            spread_row = rank_of(f["ranking"], plan, LOOSE, reps=reps, measure="spread")
            rows.append(
                [
                    reps,
                    name,
                    f"{gap_row['value']:.0%}",
                    percent(gap_row["less_fair_than"]),
                    percent(spread_row["less_fair_than"]),
                    "breaks the limit, not comparable" if gap_row["breaks_limit"] else "",
                ]
            )
    return rows


def limit_rows(f: dict) -> list[list]:
    return [
        [f"{limit:.0%}"] + [marked_rank(f, plan, limit) for plan in PLAN_NAMES]
        for limit in (0.15, 0.25, 0.35, 0.85)
    ]


def hard_map_rows(f: dict) -> list[list]:
    """The harder small maps, added after the results."""
    return [
        [m["map"], f"{m['limit']:.0%}", f"{m['plans']:,}", f"{m['exact']:.0%}", f"{m['sampled']:.0%}", f"{round(m['difference'] * 100):+d}".replace("+0", "0")]
        for m in f["checks"]["hard_maps_added_after_review"]
    ]


def other_weight_rows(f: dict) -> list[list]:
    """What the recommended moves do to the gap under each set of estimates."""
    return [
        [VERSIONS[row.version], f"{row.before:.0%}", f"{row.after:.0%}", f"{row.cut:.0%}"]
        for row in f["other_weights"].itertuples()
    ]


def check_rows(f: dict) -> list[list]:
    checks, simple, best, stress = f["checks"], f["simple_test"], f["tradeoff_checks"], f["stress_checks"]
    word = {True: "Pass", False: "Miss"}
    maps = checks["small_maps"]
    worst = max(abs(m["difference"]) for m in maps)
    return [
        ["Three small maps against a full list of every plan", "within 3 points",
         f"furthest is {worst * 100:.1f} points", word[all(checks["small_maps_pass"])]],
        ["Four runs from different starting plans", "within 2 points",
         f"{checks['largest_difference_between_runs'] * 100:.1f} points", word[checks["runs_agree_pass"]]],
        ["Independent samples each run is worth", "at least 1,000",
         f"smallest is {checks['smallest_effective_sample_size']:,.0f}",
         word[checks["effective_sample_size_pass"]]],
        ["Same seed twice", "identical", "identical" if checks["same_seed_same_result_pass"] else "different",
         word[checks["same_seed_same_result_pass"]]],
        ["Sampled plans that break a rule", "none",
         f"{checks['plans_breaking_a_rule']} of {checks['plans_checked']:,}",
         word[checks["no_broken_plans_pass"]]],
        ["Up to 3 moves: checking every combination beats the simple fix", "gap 10% smaller",
         f"{simple['average_improvement']:.1%} smaller", word[simple["passed"]]],
        ["Up to 10 moves: the optimiser beats the simple fix", "gap 10% smaller",
         f"{best['average_improvement']:.1%} smaller", word[best["passed"]]],
        ["The optimiser agrees with the full search for 1 to 3 moves", "same gaps",
         "same" if best["matches_stage_one_search"] else "different", word[best["matches_stage_one_search"]]],
        ["Suggested plans that break a rule", "none", str(best["plans_breaking_a_rule"]),
         word[best["plans_breaking_a_rule"] == 0]],
        ["A \"safer\" plan, chosen for bad cases, beats the best plan", "bad case 10% smaller, typical at most 5% larger",
         f"{stress['less_bad']:.0%} smaller, {stress['more_typical']:.0%} larger", word[stress["passed"]]],
    ]


OPTION_HEADER = ["Choice", "Areas moved", "Facilities moved", "Gap after", "Furthest rep from average", "Cut with other weights",
                 "Less fair than, strict plans", "How sure"]


def option_rows(f: dict) -> list[list]:
    """The recommended moves beside the ones that keep every rep within 25%. Added after the results."""
    rows = [
        ["Leave it as it is", 0, 0, f"{f['gap']:.0%}", f"{f['furthest']:.0%}", "", f"{percent(f['strict'])} *", ""],
        [f"Recommended {count_word(len(f['moves']))}-move plan", len(f["moves"]), f["clinics_moved"], f"{f['after_gap']:.0%}", f"{f['furthest_after']:.0%}",
         f"{f['least_cut']:.0%} to {f['most_cut']:.0%}", f"{percent(f['five_strict'])} *", "proven best" if f["proven"] else "best found"],
    ]
    for option in f["strict_option"]["options"]:
        cuts = other_versions(option["cut"])
        rows.append(
            [f"Even workloads (within {STRICT:.0%})", option["areas_moved"], option["clinics_moved"], f"{option['gap']:.0%}",
             f"{option['furthest_from_average_clinics']:.0%}", f"{min(cuts):.0%} to {max(cuts):.0%}",
             percent(option["less_fair_than_strict"]), "proven best" if option["proven"] else "best found"])
    return rows


def simple_fix_rows(f: dict) -> list[list]:
    """Every result of the simple-fix test, not only the best case."""
    tested = {
        "dubai": "The three Dubai plans (the formal test)",
        "background_200_sampled_plans": "200 sampled Dubai plans",
        "background_2000_random_12_area_maps": "2,000 random 12-area maps",
    }
    rows = []
    for key, name in tested.items():
        for moves in (2, 3):
            found = f["simple_test"][key][f"{moves} moves"]
            rows.append([name, moves, *(f"{found[k]:.0%}" for k in ("average", "median", "ours_wins"))])
    return rows


def tradeoff_table(f: dict) -> list[list]:
    """Each number of moves for the lead plan."""
    best = tradeoff_rows(f["tradeoff"], LEAD_PLAN)
    simple = tradeoff_rows(f["tradeoff"], LEAD_PLAN, "simple")
    return [
        [
            ours.moves_allowed,
            f"{ours.gap:.0%}",
            "proven best" if ours.proven else f"best found, {ours.lowest_possible:.0%} not ruled out",
            f"{plain.gap:.0%}",
            ours.clinics_moved,
            f"{ours.average_km:.1f} km",
        ]
        for ours, plain in zip(best.itertuples(), simple.itertuples())
    ]


STRESS_HEADER = ["If our estimates are wrong by", "Today, typical", "Today, bad case", "After, typical", "After, bad case"]
KINDS = {"separate": "each facility on its own", "district": "whole districts", "type": "whole facility types"}


def stress_rows(f: dict) -> list[list]:
    """The lead plan's gap when the estimates are wrong, today and after the moves."""
    table = f["stress"].query("plan == @LEAD_PLAN").set_index(["kind", "error", "version"])
    rows = []
    for kind, words in KINDS.items():
        for error in (0.1, 0.2, 0.3):
            today, after = (table.loc[(kind, error, version)] for version in ("today", "best"))
            rows.append([f"{error:.0%}, {words}", *(f"{v:.0%}" for v in (
                today["typical"], today["bad_case"], after["typical"], after["bad_case"]))])
    return rows


ALL_ERRORS_HEADER = ["Plan", "All three errors at once", "Today, typical", "After, typical", "After, bad case", "Fairer than today"]


def all_errors_rows(f: dict) -> list[list]:
    """Clinic, district and type errors on top of each other. Added after the results."""
    return [
        [PLAN_NAMES[row["plan"]], f"{row['error']:.0%} each", *(f"{row[k]:.0%}" for k in (
            "today_typical", "after_typical", "after_bad_case")), percent(row["fairer_than_today"])]
        for row in f["reviews"]["every_error_at_once"]
    ]


CURVE_HEADER = ["Only count sampled plans where every rep is within", "Less fair than", "Plans left"]


def curve_rows(f: dict) -> list[list]:
    """The lead plan's rank as we stop counting very uneven plans. Added after the results."""
    return [[f"{p['cap']:.0%} of the average", percent(p["rank"]), f"{p['plans']:,}"]
            for p in f["reviews"]["rank_by_unevenness"]["curve"]]


RANDOM_HEADER = ["Rule", "Random maps", "Sampled rank too low in", "Off by more than 3 points in", "Typical miss", "Worst miss"]


def random_map_rows(f: dict) -> list[list]:
    """How far sampled ranks are from the truth on small maps. Added after the results."""
    return [[f"{r['limit']:.0%}", r["maps"], f"{r['too_low']:.0%}", f"{r['missed_3_points']:.0%}",
             f"{r['typical_miss'] * 100:.1f} points", f"{r['worst_miss'] * 100:.0f} points"]
            for r in f["reviews"]["random_small_maps"]]


EVENT_HEADER = ["If this happens", "Today", "After the moves"]


def event_rows(f: dict) -> list[list]:
    """The lead plan's gap after each event. The hospital row is the worst single case for each plan."""
    table = f["events"].query("plan == @LEAD_PLAN").pivot_table(
        index=["event", "case"], columns="version", values="gap", sort=False)
    names = {
        "hospital_large counts for half": "Large hospitals are worth half as much",
        "small counts for half": "Small clinics and pharmacies are worth half as much",
    }
    rows = [[case, today, after] for (event, case), (today, after) in
            zip(table.index, table[["today", "best"]].to_numpy()) if event in ("rep_leaves", "new_rep_joins")]
    hospitals = table.loc["big_hospital_closes"]
    rows.append(["The worst single large hospital closes", hospitals["today"].max(), hospitals["best"].max()])
    types = table.loc["one_type_shrinks"]
    rows += [[words, types.loc[case, "today"], types.loc[case, "best"]] for case, words in names.items()]
    return [[case, f"{today:.0%}", f"{after:.0%}"] for case, today, after in rows]


def clinic_limit_rows(f: dict) -> list[list]:
    """The best plan when only so many facilities may change rep."""
    limited = f["tradeoff"].query("clinic_limit != ''")
    return [
        [PLAN_NAMES[row.plan], row.clinic_limit, f"{row.gap:.0%}", row.areas_moved, row.clinics_moved,
         "proven best" if row.proven else "best found"]
        for row in limited.itertuples()
    ]
