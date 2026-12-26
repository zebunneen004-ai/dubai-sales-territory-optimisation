"""Recalculate the Dubai numbers with separately written code.

Nothing here imports the project. It uses plain Python (and its own simple
version of the ReCom sampling) and compares the answers with results/.

Run it with:  python checks/check_dubai.py
         or:  python checks/check_dubai.py --quick   (leaves out the long sampling check)
"""

import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEIGHT_COLUMN = {"main": "main", "equal": "equal", "bigger_gap": "bigger_gap"}
REPS, LIMIT, STEPS = 6, 0.85, 25_000


def rows(path: str) -> list[dict]:
    with open(ROOT / path, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def close(mine: float, theirs: float, allowed: float = 1e-4) -> bool:
    return abs(mine - float(theirs)) <= allowed * max(1, abs(mine))


def weights(version: str) -> dict[str, float]:
    table = {}
    for row in rows("data/reference/weights.csv"):
        value = float(row[WEIGHT_COLUMN.get(version, "main")])
        if version == "no_big_hospitals" and row["size_group"] == "hospital_large":
            value = 0.0
        if version == "capped":
            value = min(value, 30.0)
        table[row["size_group"]] = value
    return table


def city(version: str = "main") -> tuple[dict, dict, dict]:
    """Points, clinics and neighbours for each area."""
    areas = [int(row["area_id"]) for row in rows("data/study/areas.csv")]
    points, clinics = dict.fromkeys(areas, 0.0), dict.fromkeys(areas, 0)
    size = weights(version)
    for row in rows("data/study/counts.csv"):
        area, count = int(row["area_id"]), int(row["clinics"])
        if area not in points:
            continue
        if row["status"] == "FAC_ACT":
            clinics[area] += count
        if row["status"] == "FAC_ACT" or version == "with_aex":
            points[area] += count * size[row["size_group"]]
    near = defaultdict(set)
    for row in rows("data/study/links.csv"):
        a, b = int(row["area_a"]), int(row["area_b"])
        near[a].add(b)
        near[b].add(a)
    return points, clinics, near


def plans() -> dict[str, dict[int, str]]:
    found = defaultdict(dict)
    for row in rows("data/study/plans.csv"):
        found[row["plan_id"]][int(row["area_id"])] = row["rep_id"][-1]
    return found


def totals(plan: dict, values: dict) -> dict:
    result = Counter()
    for area, rep in plan.items():
        result[rep] += values[area]
    return result


def gap(plan: dict, values: dict) -> float:
    t = list(totals(plan, values).values())
    return (max(t) - min(t)) / (sum(t) / len(t))


def spread(plan: dict, values: dict) -> float:
    t = list(totals(plan, values).values())
    mean = sum(t) / len(t)
    return (sum((v - mean) ** 2 for v in t) / len(t)) ** 0.5 / mean


def one_piece(areas: set, near: dict) -> bool:
    start = next(iter(areas))
    seen, waiting = {start}, [start]
    while waiting:
        for other in near[waiting.pop()]:
            if other in areas and other not in seen:
                seen.add(other)
                waiting.append(other)
    return seen == areas


def follows_rules(plan: dict, clinics: dict, near: dict, limit: float) -> bool:
    groups = defaultdict(set)
    for area, rep in plan.items():
        groups[rep].add(area)
    average = sum(clinics.values()) / len(groups)
    return all(
        one_piece(areas, near) and abs(sum(clinics[a] for a in areas) / average - 1) <= limit + 1e-9
        for areas in groups.values()
    )


def check_raw_counts() -> None:
    """Count placed clinics again from the raw file, by a simpler route."""
    files = list((ROOT / "data/raw").glob("*.csv"))
    if not files:
        print("skipped  raw counts (the raw file is not here)")
        return
    active = {}
    for row in rows(str(files[0].relative_to(ROOT))):
        if row["status"] == "FAC_ACT":
            active[row["id"]] = row

    def key(name: str) -> str:
        return " ".join(re.findall(r"[A-Z0-9]+", name.upper()))

    kml = next((ROOT / "data/raw").glob("*.kml")).read_text(encoding="utf-8")
    names = re.findall(r'<SimpleData name="CNAME_E">([^<]*)<', kml)
    codes = re.findall(r'<SimpleData name="COMM_NUM">(\d+)<', kml)
    lookup = {key(name.replace("&apos;", "'")): int(code) for name, code in zip(names, codes)}
    for row in rows("data/reference/area_aliases.csv"):
        lookup.setdefault(key(row["name_in_clinic_file"]), int(row["area_id"]))
    by_name = Counter(lookup[key(r["areaenglish"])] for r in active.values() if key(r["areaenglish"]) in lookup)

    report = json.loads((ROOT / "results/data_report.json").read_text(encoding="utf-8"))
    how = report["placed_by"]
    assert len(active) == report["active_clinics"] == 4632
    named = sum(how[k] for k in ("exact name", "spelling", "everyday name", "old name"))
    assert sum(by_name.values()) == named, (sum(by_name.values()), named)
    _, clinics, _ = city()
    assert sum(clinics.values()) == report["placed"]
    extra = {a: clinics[a] - by_name[a] for a in clinics}
    assert min(extra.values()) >= 0
    assert sum(extra.values()) == how["coordinates"] + how["address line"]
    print(f"matches  raw counts ({len(active)} active, {named} placed by name)")


def check_ranking_values() -> None:
    every, count = plans(), 0
    ranking = rows("results/ranking.csv")
    cities = {version: city(version) for version in {row["version"] for row in ranking}}
    for row in ranking:
        points, clinics, near = cities[row["version"]]
        plan = every[f"{row['plan']}-{row['reps']}"]
        mine = (gap if row["measure"] == "gap" else spread)(plan, points)
        assert close(mine, row["value"]), row
        fits = follows_rules(plan, clinics, near, float(row["limit"]))
        assert fits == (row["breaks_limit"] == "False"), row
        runs = [float(row[f"run_{seed}"]) for seed in (1, 2, 3, 4)]
        assert close(sum(runs) / 4, row["less_fair_than"])
        count += 1
    print(f"matches  gap, spread and rules for {count} rows of ranking.csv")


def check_fixes() -> None:
    points, clinics, near = city()
    every, table = plans(), rows("results/fixes.csv")
    for row in table:
        before = every[f"{row['plan']}-6"]
        after = dict(before)
        for move in filter(None, row["moves"].split("; ")):
            area, rep = move.split(">")
            after[int(area)] = "ABCDEF"[int(rep)]
        moved = [area for area in before if before[area] != after[area]]
        assert follows_rules(after, clinics, near, LIMIT), row
        assert close(gap(after, points), row["gap"]) and close(spread(after, points), row["spread"])
        assert len(moved) == int(row["areas_moved"])
        assert sum(clinics[a] for a in moved) == int(row["clinics_moved"])
        assert close(sum(points[a] for a in moved) / sum(points.values()), row["points_share_moved"])
    print(f"matches  every rule and number for {len(table)} suggested fixes")


def check_tradeoff() -> None:
    """Stage 2: every rule, gap, clinic count and distance, from the saved moves alone."""
    points, clinics, near = city()
    every, table = plans(), rows("results/tradeoff.csv")
    place = {int(r["area_id"]): (float(r["x"]), float(r["y"])) for r in rows("data/study/areas.csv")}
    home = {r["rep_id"][-1]: int(r["home_area_id"]) for r in rows("data/study/reps.csv") if r["team_size"] == "6"}
    best = {}
    for row in table:
        before = every[f"{row['plan']}-6"]
        after = dict(before)
        for move in filter(None, row["moves"].split("; ")):
            area, rep = move.split(">")
            after[int(area)] = "ABCDEF"[int(rep)]
        moved = [area for area in before if before[area] != after[area]]
        assert follows_rules(after, clinics, near, LIMIT), row
        assert close(gap(after, points), row["gap"]) and close(spread(after, points), row["spread"])
        assert len(moved) == int(row["areas_moved"]) <= int(row["moves_allowed"])
        moved_clinics = sum(clinics[a] for a in moved)
        assert moved_clinics == int(row["clinics_moved"]) <= float(row["clinic_limit"] or "inf")
        far = sum(clinics[a] * math.dist(place[a], place[home[rep]]) for a, rep in after.items())
        assert close(far / sum(clinics.values()) / 1000, row["average_km"], 1e-3), row
        best[row["plan"], row["method"], row["moves_allowed"], row["clinic_limit"]] = float(row["gap"])
        if row["method"] == "best":
            assert float(row["lowest_possible"]) <= float(row["gap"]) + 1e-6
    better = [
        1 - best[plan, "best", str(n), ""] / best[plan, "simple", str(n), ""]
        for plan in ("district", "nearest", "equal")
        for n in range(2, 11)
    ]
    published = json.loads((ROOT / "results/tradeoff_checks.json").read_text(encoding="utf-8"))
    assert close(sum(better) / len(better), published["average_improvement"], 1e-3)
    print(f"matches  every rule and number for {len(table)} rows of tradeoff.csv")


def check_stress() -> None:
    """Stage 3: the event gaps by our own route, and the wrong-estimate gaps with our own random numbers."""
    points, clinics, near = city()
    every, stops = plans(), json.loads((ROOT / "results/tradeoff_checks.json").read_text(encoding="utf-8"))["where_to_stop"]
    versions = {}
    for row in rows("results/tradeoff.csv"):
        if row["method"] == "best" and not row["clinic_limit"] and int(row["moves_allowed"]) in (0, stops[row["plan"]]):
            after = dict(every[f"{row['plan']}-6"])
            for move in filter(None, row["moves"].split("; ")):
                area, rep = move.split(">")
                after[int(area)] = "ABCDEF"[int(rep)]
            versions[row["plan"], "best" if int(row["moves_allowed"]) else "today"] = after

    def leaves(plan: dict, leaver: str) -> float:
        kept = {a: r for a, r in plan.items() if r != leaver}
        free = {a for a, r in plan.items() if r == leaver}
        while free:
            have = totals(kept, points)
            for rep in sorted(have, key=lambda r: (have[r], r)):
                reach = [a for a in free if any(kept.get(n) == rep for n in near[a])]
                if reach:
                    area = min(reach, key=lambda a: (-points[a], a))
                    kept[area] = rep
                    free.discard(area)
                    break
        return gap(kept, points)

    count = 0
    names = {int(r["area_id"]): r["name"] for r in rows("data/study/areas.csv")}
    size = weights("main")
    active = [r for r in rows("data/study/counts.csv") if r["status"] == "FAC_ACT" and int(r["area_id"]) in points]
    raw = Counter()
    for r in active:
        raw[int(r["area_id"])] += int(r["clinics"]) * size[r["size_group"]]
    for row in rows("results/events.csv"):
        if row["version"] == "safer":
            continue
        plan = versions[row["plan"], row["version"]]
        if row["event"] == "rep_leaves":
            mine = leaves(plan, row["case"].split()[1])
        elif row["event"] == "big_hospital_closes":
            area = next(a for a, name in names.items() if row["case"].endswith(f"closes in {name}"))
            mine = gap(plan, {**{a: raw[a] for a in plan}, area: raw[area] - size["hospital_large"]})
        elif row["event"] == "one_type_shrinks":
            half, group = Counter(raw), row["case"].split()[0]
            for r in active:
                if r["size_group"] == group:
                    half[int(r["area_id"])] -= int(r["clinics"]) * size[group] / 2
            mine = gap(plan, half)
        else:
            continue  # the new rep's territory is only checked by the tests
        assert close(mine, row["gap"]), row
        count += 1

    dice, tries, furthest = random.Random(5), 1000, 0.0
    reviews = json.loads((ROOT / "results/review_checks.json").read_text(encoding="utf-8"))
    settings = [(kind, error) for kind in ("separate", "district", "type") for error in (0.1, 0.2, 0.3)]
    for kind, error in [*settings, ("all", 0.3), ("all", 0.5)]:
        sigma = math.log(1 + error**2) ** 0.5
        found = defaultdict(list)
        for _ in range(tries):
            shared = defaultdict(lambda: dice.lognormvariate(-(sigma**2) / 2, sigma))
            truth = Counter()
            for r in active:
                area, clinics_here, worth = int(r["area_id"]), int(r["clinics"]), size[r["size_group"]]
                here = worth * clinics_here
                if kind in ("separate", "all"):
                    here = worth * sum(dice.lognormvariate(-(sigma**2) / 2, sigma) for _ in range(clinics_here))
                if kind in ("district", "all"):
                    here *= shared[area // 10]
                if kind in ("type", "all"):
                    here *= shared[r["size_group"]]
                truth[area] += here
            for key, plan in versions.items():
                found[key].append(gap(plan, truth))
        for row in rows("results/stress.csv"):
            if row["version"] != "safer" and row["kind"] == kind and float(row["error"]) == error:
                typical = sorted(found[row["plan"], row["version"]])[tries // 2]
                furthest = max(furthest, abs(typical - float(row["typical"])))
        for row in reviews["every_error_at_once"]:
            if kind == "all" and row["error"] == error:
                before, after = found[row["plan"], "today"], found[row["plan"], "best"]
                mine = sum(b < a for a, b in zip(before, after)) / tries
                assert abs(mine - row["fairer_than_today"]) <= 0.05, (row, mine)
                assert abs(sorted(after)[tries // 2] - row["after_typical"]) <= 0.08, row
    assert furthest <= 0.04, furthest
    print(f"matches  {count} events, and typical gaps with wrong estimates within {furthest * 100:.1f} points")


def strict_options() -> list[dict]:
    """The plans that keep every rep within 25%. Their gaps are recalculated in check_added."""
    return json.loads((ROOT / "results/added_checks.json").read_text(encoding="utf-8"))["strict_workload"]["options"]


def check_added() -> None:
    """The strict workload options, added after the results: every rule and number from the saved moves alone."""
    points, clinics, near = city()
    today = plans()["district-6"]
    found = json.loads((ROOT / "results/added_checks.json").read_text(encoding="utf-8"))["strict_workload"]
    assert found["one_move_fewer"] == {"moves": found["options"][0]["moves_allowed"] - 1, "possible": False}
    for option in found["options"]:
        after = dict(today)
        for move in option["moves"].split("; "):
            area, rep = move.split(">")
            after[int(area)] = "ABCDEF"[int(rep)]
        moved = [area for area in today if today[area] != after[area]]
        assert follows_rules(after, clinics, near, 0.25) and len(moved) == option["areas_moved"] == option["moves_allowed"]
        assert sum(clinics[a] for a in moved) == option["clinics_moved"] and close(gap(after, points), option["gap"])
        assert option["lowest_possible"] <= option["gap"] + 1e-6
        for version, cut in option["cut"].items():
            other = city(version)[0]
            assert close(1 - gap(after, other) / gap(today, other), cut), (version, cut)
        work = totals(after, clinics)
        furthest = max(abs(w * REPS / sum(work.values()) - 1) for w in work.values())
        assert close(furthest, option["furthest_from_average_clinics"])
    print(f"matches  every rule and number for {len(found['options'])} plans that keep every rep within 25%")


CAPS = (0.75, 0.65, 0.55, 0.45)
EVEN = 0.15  # the workload rule for the equal-numbers check
EVEN_VERSIONS = ("equal", "main", "bigger_gap", "no_big_hospitals", "capped", "with_aex")


def own_recom(task: tuple[int, str, float]) -> dict:
    """A separate, simple version of the sampling. Returns each plan's rank.

    Also counts, for each tighter workload limit, the sampled plans inside it and how many are fairer than By city district.

    A random tree often has several links that would split the work acceptably.
    "last" cuts the one that joined the tree last, as GerryChain does.
    "any" picks one at random, which is an equally sensible rule.
    """
    seed, which_link, limit = task
    dice = random.Random(1000 + seed)
    points, clinics, near = city()
    average = sum(clinics.values()) / REPS
    low, high = average * (1 - limit), average * (1 + limit)
    own = {name: gap(plans()[f"{name}-{REPS}"], points) for name in ("district", "nearest", "equal")}
    own |= {f"{option['moves_allowed']} strict moves": option["gap"] for option in strict_options()}

    def cut(areas: list, low_a: float, high_a: float, low_b: float, high_b: float):
        """Draw random trees until one has a link that splits the work acceptably."""
        everything = sum(clinics[a] for a in areas)
        inside = set(areas)
        links = [(a, b) for a in areas for b in near[a] if a < b and b in inside]
        while True:
            dice.shuffle(links)
            leader = {a: a for a in areas}

            def top(a):
                while leader[a] != a:
                    leader[a] = leader[leader[a]]
                    a = leader[a]
                return a

            tree = defaultdict(list)
            joined = {}
            for turn, (a, b) in enumerate(links):
                x, y = top(a), top(b)
                if x != y:
                    joined[a, b] = joined[b, a] = turn
                    leader[x] = y
                    tree[a].append(b)
                    tree[b].append(a)
            root = areas[0]
            order, parent = [root], {root: None}
            for a in order:
                for b in tree[a]:
                    if b != parent[a]:
                        parent[b] = a
                        order.append(b)
            below = {a: clinics[a] for a in areas}
            for a in reversed(order[1:]):
                below[parent[a]] += below[a]
            good = [
                a
                for a in order[1:]
                if low_a <= below[a] <= high_a and low_b <= everything - below[a] <= high_b
            ]
            if good:
                if which_link == "last":
                    branch = {max(good, key=lambda a: joined[a, parent[a]])}
                else:
                    branch = {dice.choice(good)}
                for a in order:
                    if parent[a] in branch:
                        branch.add(a)
                return branch

    # Starting plan: cut off one territory at a time.
    label, left = {}, sorted(points)
    for rep in range(REPS - 1):
        rest = REPS - rep - 1
        branch = cut(left, low, high, low * rest, high * rest)
        label.update(dict.fromkeys(branch, rep))
        left = [a for a in left if a not in branch]
    label.update(dict.fromkeys(left, REPS - 1))

    fairer = Counter()
    others = {version: city(version)[0] for version in EVEN_VERSIONS} if limit == EVEN else {}
    even = defaultdict(list)
    for _ in range(STEPS):
        pairs = sorted({tuple(sorted((label[a], label[b]))) for a in near for b in near[a] if label[a] != label[b]})
        one, two = dice.choice(pairs)
        merged = sorted(a for a in label if label[a] in (one, two))
        branch = cut(merged, low, high, low, high)
        for a in merged:
            label[a] = one if a in branch else two
        now = gap(label, points)
        for name, value in own.items():
            fairer[name] += now < value - 1e-9
        for version, values in others.items():
            even[version].append(gap(label, values))
        uneven = max(abs(work / average - 1) for work in totals(label, clinics).values())
        for cap in CAPS:
            if uneven <= cap + 1e-9:
                fairer["inside", cap] += 1
                fairer["better", cap] += now < own["district"] - 1e-9
    if limit == EVEN:
        return dict(even)
    return {name: fairer[name] / STEPS for name in [*own, *((word, cap) for word in ("inside", "better") for cap in CAPS)]}


def check_ranks() -> None:
    """Compare ranks at the main and the strict limit, and save how much the cutting rule matters."""
    tasks = [
        (seed, rule, limit) for limit in (LIMIT, 0.25) for rule in ("last", "any") for seed in range(4)
    ] + [(seed, "last", EVEN) for seed in range(4)]
    with ProcessPoolExecutor() as pool:
        runs = dict(zip(tasks, pool.map(own_recom, tasks)))
    saved = []
    for row in rows("results/ranking.csv"):
        limit, name = float(row["limit"]), row["plan"]
        if (row["reps"], row["version"], row["measure"]) != ("6", "main", "gap"):
            continue
        if limit not in (LIMIT, 0.25):
            continue
        theirs = float(row["less_fair_than"])
        same, other = (
            sum(runs[seed, rule, limit][name] for seed in range(4)) / 4 for rule in ("last", "any")
        )
        print(f"         {name}, limit {limit:.0%}: published {theirs:.1%}, separate code {same:.1%}, ", end="")
        print(f"with the other cutting rule {other:.1%}")
        assert abs(same - theirs) <= 0.02, name
        saved.append(
            {"plan": name, "limit": limit, "published": theirs, "separate_code": same, "other_rule": other}
        )
    curve = json.loads((ROOT / "results/review_checks.json").read_text(encoding="utf-8"))["rank_by_unevenness"]["curve"]
    for point in curve:
        if point["cap"] in CAPS:
            inside, better = (sum(runs[seed, "last", LIMIT][word, point["cap"]] for seed in range(4)) for word in ("inside", "better"))
            print(f"         By city district, only plans within {point['cap']:.0%}: published {point['rank']:.1%}, separate code {better / inside:.1%}")
            assert abs(better / inside - point["rank"]) <= 0.05, point
    added = json.loads((ROOT / "results/added_checks.json").read_text(encoding="utf-8"))
    for version in EVEN_VERSIONS:
        every = sorted(value for seed in range(4) for value in runs[seed, "last", EVEN][version])
        mine, theirs = every[len(every) // 2], added["equal_numbers"]["potential"][version]["typical_gap"]
        print(f"         typical gap when facilities are within {EVEN:.0%}, weights {version}: published {theirs:.1%}, separate code {mine:.1%}")
        assert abs(mine - theirs) <= 0.03, version
    for option in strict_options():
        mine = sum(runs[seed, "last", 0.25][f"{option['moves_allowed']} strict moves"] for seed in range(4)) / 4
        print(f"         {option['moves_allowed']} strict moves, limit 25%: published {option['less_fair_than_strict']:.1%}, separate code {mine:.1%}")
        assert abs(mine - option["less_fair_than_strict"]) <= 0.02, option
    text = json.dumps(saved, indent=2) + "\n"
    (ROOT / "results/separate_sampling.json").write_text(text, encoding="utf-8")
    print(f"matches  ranks within 2 points, using {4 * STEPS:,} plans per setting from separate code")


if __name__ == "__main__":
    check_raw_counts()
    check_ranking_values()
    check_fixes()
    check_tradeoff()
    check_stress()
    check_added()
    if "--quick" not in sys.argv:
        check_ranks()
