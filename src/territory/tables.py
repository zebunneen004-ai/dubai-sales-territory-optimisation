"""The tables on the page, the memo and the results write-up. All numbers come from results/."""

from html import escape

from territory.estimate import VERSIONS
from territory.facts import LOOSE, STRICT, largest_swing, percent, rank_of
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
    study, points = f["study"], f["study"].points()
    return [
        [
            study.names[area],
            f"{rep_name(f['lead'][area])} to {rep_name(rep)}",
            f"{points[area]:.0f}",
            study.clinics[area],
        ]
        for area, rep in f["moves"]
    ]


def plan_rows(f: dict) -> list[list]:
    rows = []
    for plan, name in PLAN_NAMES.items():
        best = f["fixes"].query("plan == @plan and method == 'best' and allowed == '3 moves'").iloc[0]
        rows.append(
            [
                name,
                f"{rank_of(f['ranking'], plan, LOOSE)['value']:.0%}",
                percent(rank_of(f["ranking"], plan, LOOSE)["less_fair_than"]),
                percent(rank_of(f["ranking"], plan, STRICT)["less_fair_than"]),
                f"{best['gap']:.0%}",
                int(best["clinics_moved"]),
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
    rows = []
    for limit in (0.15, 0.25, 0.35, 0.85):
        row = [f"{limit:.0%}"]
        for plan in PLAN_NAMES:
            found = rank_of(f["ranking"], plan, limit)
            row.append(percent(found["less_fair_than"]) + (" *" if found["breaks_limit"] else ""))
        rows.append(row)
    return rows


def check_rows(f: dict) -> list[list]:
    checks, simple = f["checks"], f["simple_test"]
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
        ["Checking combinations of moves beats the simple fix", "gap 10% smaller",
         f"{simple['average_improvement']:.1%} smaller", word[simple["passed"]]],
    ]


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
