"""A locked area keeps the rep it has in the list as given. Tidying up a list must not move it either."""

import io

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from territory.app import exports
from territory.app.case import (
    LockError, join_pieces, loose_pieces, moved_locks, rules_broken, tradeoff_line, uploaded_case,
)
from territory.app.locks import lock_problems
from territory.paths import ROOT
from territory.study import load_study
from territory.upload import guess_columns, read_file, read_list

STUDY = load_study()
CODE = {name: area for area, name in STUDY.names.items()}
MAIN = str(ROOT / "src" / "territory" / "app" / "main.py")
# Al Karama has two reps. Each rep's areas are far apart, so some are cut off.
MESSY = """Area,Rep,Sales
Al Karama,Omar,100
Al Karama,Sara,60
Al Karama,Sara,30
Mirdif,Sara,200
Marsa Dubai,Omar,90
Al Garhoud,Zed,150
Al Safa First,Zed,40
"""


def uploaded(content: str):
    table = read_file("list.csv", content.encode())
    found = read_list(STUDY, table, guess_columns(table))
    return table, found, uploaded_case(found)


def open_list(content: str) -> AppTest:
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    app.segmented_control[0].set_value("My own list").run()
    return app.file_uploader[0].set_value(("mine.csv", content.encode(), "text/csv")).run()


def cut_off(case) -> set[int]:
    listed = {area for area, _ in case.holdings}
    return {area for areas in loose_pieces(STUDY, case).values() for area in areas} & listed


def test_a_locked_area_with_two_reps_stops_and_explains():
    app = open_list(MESSY)
    app.multiselect[0].set_value([CODE["Al Karama"]]).run()
    assert not app.exception and len(app.error) == 1
    words = app.error[0].value
    assert "Al Karama is locked, but it has 2 reps in your list" in words
    assert "Omar (potential 100, customers 1), Sara (potential 90, customers 2)" in words
    assert "unlock it" in words and "one rep in your file" in words and "keep it as it is" in words
    assert not app.metric and not any("Join them up" in box.label for box in app.checkbox)  # no plan is shown
    app.multiselect[0].set_value([]).run()
    assert not app.error and any("Join them up" in box.label for box in app.checkbox)


def test_a_locked_area_that_is_cut_off_stops_and_explains():
    case = uploaded(MESSY)[2]
    area = min(cut_off(case) - {CODE["Al Karama"]})
    app = open_list(MESSY)
    app.multiselect[0].set_value([area]).run()
    assert not app.exception and len(app.error) == 1 and not app.metric
    assert "is locked, but it is cut off from the rest of" in app.error[0].value
    with pytest.raises(LockError, match=STUDY.names[area]):
        join_pieces(STUDY, case, frozenset({area}))


def test_locked_areas_keep_their_rep_with_zero_moves_and_with_more():
    table, found, case = uploaded(MESSY)
    listed = {area for area, _ in case.holdings}
    locked = frozenset(listed - cut_off(case) - {CODE["Al Karama"]})
    assert locked and not lock_problems(STUDY, case, locked)
    joined = join_pieces(STUDY, case, locked)
    best, simple = tradeoff_line(STUDY, joined, locked)
    for fix in [*(answer.fix for answer in best), *simple]:
        assert not moved_locks(joined, fix.plan, locked)
        back = pd.read_csv(io.BytesIO(exports.crm_csv(STUDY, joined, fix.plan, (table, found))))
        kept = back[back["Area"].map(CODE).isin(locked)]
        assert len(kept) and (kept["Rep"] == kept["New rep"]).all()


@pytest.mark.parametrize("seed", range(12))
def test_locks_hold_on_random_messy_lists(seed):
    """Random reps in random areas, with some areas shared. Every row in a locked area keeps its rep, or we stop."""
    dice = np.random.default_rng(seed)
    areas = dice.choice(sorted(STUDY.graph), 25, replace=False)
    rows = [(area, f"Rep {dice.integers(4)}", dice.integers(0, 50)) for area in [*areas, *areas[:6]]]
    content = pd.DataFrame(rows, columns=["Area", "Rep", "Sales"]).to_csv(index=False)
    table, found, case = uploaded(content)
    if set(found.rep_values) - set(found.reps):
        pytest.skip("a rep has no area, so the app stops before this")
    loose = cut_off(case)
    for area in areas:
        lock = frozenset({int(area)})
        blocked = len(case.holders[area]) > 1 or area in loose
        assert bool(lock_problems(STUDY, case, lock)) == blocked
        if len(case.holders[area]) > 1:
            with pytest.raises(LockError):
                tradeoff_line(STUDY, join_pieces(STUDY, case), lock)
    locked = frozenset(int(area) for area in areas if len(case.holders[area]) == 1 and area not in loose)
    joined = join_pieces(STUDY, case, locked)
    for answer in tradeoff_line(STUDY, joined, locked)[0][:4]:
        back = pd.read_csv(io.BytesIO(exports.crm_csv(STUDY, joined, answer.fix.plan, (table, found))))
        kept = back[back["Area"].isin(locked)]
        assert len(kept) and (kept["Rep"] == kept["New rep"]).all()
        assert not any("Locked" in problem for problem in rules_broken(STUDY, joined, answer.fix.plan, locked))


def test_a_locked_area_moved_by_tidying_up_breaks_a_rule():
    """This was the bug: the check compared with the tidied-up list, where the area had already moved."""
    joined = join_pieces(STUDY, uploaded(MESSY)[2])
    moved = {area for area, *_ in joined.changes(joined.plan)}
    assert moved
    for area in moved:
        assert any("Locked areas have moved" in problem
                   for problem in rules_broken(STUDY, joined, joined.plan, frozenset({area})))
        with pytest.raises(LockError):
            tradeoff_line(STUDY, joined, frozenset({area}))


def test_only_areas_in_the_list_can_be_locked():
    app = open_list(MESSY)
    assert len(app.multiselect[0].options) == 5


def test_the_comparison_table_counts_customers_moved_by_tidying_up():
    app = open_list(MESSY)
    next(box for box in app.checkbox if "Join them up" in box.label).check().run()
    assert not app.exception
    case = join_pieces(STUDY, uploaded(MESSY)[2])
    tidied = sum(customers for *_, customers in case.changes(case.plan))
    table = next(d.value for d in app.dataframe if "Simple fix" in d.value.columns)
    best = tradeoff_line(STUDY, case)[0]
    assert table["Customers moved"].tolist() == [sum(c for *_, c in case.changes(b.fix.plan)) for b in best]
    assert table["Customers moved"].iloc[0] == tidied > 0
    assert any(f"({tidied:,.0f} before any other move)" in caption.value for caption in app.caption)


def test_a_row_worth_nothing_still_counts_as_a_changed_area():
    content = "Area,Rep,Sales,Customers\nAl Karama,Omar,100,5\nAl Karama,Sara,0,0\nMirdif,Sara,50,4\n"
    case = uploaded(content)[2]
    assert [(STUDY.names[area], case.reps[rep]) for area, rep, *_ in case.changes(case.plan)] == [("Al Karama", "Sara")]
