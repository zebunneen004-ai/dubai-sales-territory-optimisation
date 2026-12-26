"""The live demo shows the study's own numbers, and its few lines of maths agree with the Python code."""

import json
import random
import re
import shutil
import subprocess

import pytest

from territory.app.case import allowed_reps, example_case
from territory.facts import collect
from territory.live_page import TEMPLATES, live_data, live_page
from territory.measures import gap, territory_totals
from territory.paths import ROOT
from territory.plans import furthest_from_average


@pytest.fixture(scope="module")
def facts():
    return collect()


def test_the_saved_demo_is_up_to_date(facts):
    assert live_page(facts) == (ROOT / "docs" / "app.html").read_text(encoding="utf-8")


def test_the_demo_loads_nothing_from_anywhere(facts):
    page = live_page(facts)
    assert "default-src 'none'" in page
    assert not re.search(r"<(script|img|iframe|link)[^>]*(src|href)=|@import|url\(|fetch\(|XMLHttpRequest|WebSocket", page)


def test_the_demo_names_no_single_facility_and_says_what_is_estimated(facts):
    page = live_page(facts)
    assert "There is no staff data" in page and "made up" in page and "assumptions" in page
    keys = {key for area in live_data(facts)["areas"].values() for key in area}
    assert keys == {"name", "rep", "points", "count", "next", "spot"}


def test_the_saved_moves_give_the_saved_gaps(facts):
    data, case = live_data(facts), example_case(facts["study"])
    assert [option["proven"] for option in data["options"]] == [True] * 7 + [False] * 4
    for option in data["options"]:
        plan = {**case.plan, **{area: rep for area, rep in option["moves"]}}
        assert gap(territory_totals(plan, case.points).values()) == pytest.approx(option["gap"], abs=1e-5)


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node to run the page's own code")
def test_the_page_and_python_agree_on_random_hand_moves(facts, tmp_path):
    """Same gaps, same workload and the same allowed moves, for the saved plans and for 40 random walks from them."""
    study, chance = facts["study"], random.Random(5)
    data, case = live_data(facts), example_case(study)
    plans, areas, expected = [], [], []
    for walk in range(40):
        plan = {**case.plan, **{area: rep for area, rep in data["options"][walk % 11]["moves"]}}
        for _ in range(4):
            area = chance.choice(sorted(plan))
            options = allowed_reps(study, case, plan, area, frozenset())
            plans.append([[a, r] for a, r in plan.items()])
            areas.append(area)
            expected.append([gap(territory_totals(plan, case.points).values()), furthest_from_average(plan, case.clinics), options])
            if options:
                plan = {**plan, area: chance.choice(options)}
    (tmp_path / "task.json").write_text(json.dumps({"data": data, "plans": plans, "areas": areas}), encoding="utf-8")
    code = (
        "const [rules, task] = process.argv.slice(1); const { data, plans, areas } = JSON.parse(require('fs').readFileSync(task));"
        "const use = require(rules)(data); console.log(JSON.stringify(plans.map((list, i) => { const plan = Object.fromEntries(list);"
        "return [use.gap(use.totals(plan, 'points')), use.furthest(plan),"
        "use.choices(plan, areas[i]).filter((c) => !c.problem).map((c) => c.rep)]; })))"
    )
    run = subprocess.run(["node", "-e", code, str(TEMPLATES / "live_rules.js"), str(tmp_path / "task.json")],
                         capture_output=True, text=True, check=True)
    found = json.loads(run.stdout)
    assert sum(len(options) for *_, options in expected) > 40
    for (gap_js, far_js, options_js), (gap_py, far_py, options_py) in zip(found, expected, strict=True):
        assert gap_js == pytest.approx(gap_py, abs=1e-5) and far_js == pytest.approx(far_py) and options_js == options_py
