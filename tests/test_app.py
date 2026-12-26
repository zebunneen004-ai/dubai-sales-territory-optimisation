"""The app shows the same numbers as the Python results, and its downloads can be trusted."""

import io
import json
import time

import numpy as np
import openpyxl
import pandas as pd
import pypdf
import pytest
from streamlit.testing.v1 import AppTest

from territory.app import exports
from territory.app.case import (
    allowed_reps, choose_stop, example_case, join_pieces, loose_pieces, move_table, plain, prove, ranks, tidying_words, rules_broken, sampled_gaps_for,
    saved_stop, sensible_stop, tradeoff_line, uploaded_case, with_plan,
)
from territory.app.main import _notes, headline
from territory.app.upload_view import template_csv
from territory.facts import LEAD_PLAN, tradeoff_rows
from territory.measures import gap, is_connected, territory_totals
from territory.paths import RESULTS, ROOT
from territory.study import load_study
from territory.tradeoff import read_tradeoff
from territory.upload import guess_columns, read_file, read_list

STUDY = load_study()
CASE = example_case(STUDY)
MAIN = str(ROOT / "src" / "territory" / "app" / "main.py")


def uploaded(content: bytes, **columns):
    table = read_file("list.csv", content)
    found = read_list(STUDY, table, {**guess_columns(table), **columns})
    return table, found


@pytest.fixture(scope="module")
def saved():
    return tradeoff_rows(read_tradeoff(), LEAD_PLAN)


def test_example_matches_the_results_for_every_number_of_moves(saved):
    best, _ = tradeoff_line(STUDY, CASE)
    sampled = sampled_gaps_for(STUDY, CASE)
    for answer, row in zip(best, saved.itertuples(), strict=True):
        assert answer.fix.gap == pytest.approx(row.gap, abs=1e-5)
        assert answer.proven == row.proven and answer.fix.clinics_moved == row.clinics_moved
        loose, strict = ranks(CASE, answer.fix.plan, sampled)
        assert loose.share == pytest.approx(row.less_fair_than, abs=1e-6)
        assert strict.share == pytest.approx(row.less_fair_than_strict, abs=1e-6)


def test_the_page_opens_on_the_example(saved):
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    assert not app.exception
    facts = saved.iloc[saved_stop()]
    shown = {metric.label: metric.value for metric in app.metric}
    assert app.title[0].value == headline(CASE, tradeoff_line(STUDY, CASE)[0][saved_stop()].fix.plan).format(*CASE.reps)
    assert shown["Gap now"] == f"{saved.iloc[0].gap:.0%}" and shown["Gap after"] == f"{facts.gap:.0%}"
    assert shown["Health facilities that change rep"] == f"{facts.clinics_moved:,}"


def test_the_headline_and_the_memo_say_whose_gap_it_is(after):
    """63% is the gap between the highest and lowest rep in the team. After the moves the lowest is not Rep B."""
    assert headline(CASE, after).format(*CASE.reps) == (
        "Rep C has 2.3 times the potential of Rep B. Moving 5 areas cuts the gap between the team's highest and lowest rep by 63%.")
    pages, text = pdf_text(CASE, after)
    text = " ".join(text.split())
    assert pages == 1 and "the gap between the team's highest and lowest rep by 63%" in text
    assert "Then the highest is Rep C with 194 and the lowest is Rep E with 138." in text
    assert "We have no staff data" in text and "health facilities would get a new rep" in text and "clinic" not in text
    book = openpyxl.load_workbook(io.BytesIO(exports.moves_excel(STUDY, CASE, after, [headline(CASE, after), *_notes(CASE, after, "", None)[0]])))
    notes = " ".join(str(row[0]) for row in book["Read me"].values)
    assert "highest and lowest rep by 63%" in notes and "Health facilities" in [cell.value for cell in book["Moves"][1]]


def test_moving_an_area_by_hand_and_undoing_it():
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    app.slider[0].set_value(0).run()
    after = dict(CASE.plan)
    area = next(a for a in sorted(after) if allowed_reps(STUDY, CASE, after, a, frozenset()) and CASE.points[a] > 5)
    app.selectbox(key=f"area-{CASE.key}").set_value(area).run()
    started = time.perf_counter()
    next(b for b in app.button if b.label == "Move it").click().run()
    assert time.perf_counter() - started < 3  # the pass mark, 1 second, is checked in a real browser
    assert not app.exception and {m.label: m.value for m in app.metric}["Areas moved"] == "1"
    next(b for b in app.button if b.label == "Undo my own moves").click().run()
    assert {m.label: m.value for m in app.metric}["Areas moved"] == "0"


def test_a_locked_area_never_moves():
    first = tradeoff_line(STUDY, CASE)[0][saved_stop()].fix.change
    locked = frozenset(area for area, _ in first[:2])
    for answer in tradeoff_line(STUDY, CASE, locked)[0]:
        assert not locked & {area for area, _ in answer.fix.change}


@pytest.mark.parametrize("quarter", range(4))  # so the parts can run side by side
def test_suggestions_never_break_a_rule_on_100_random_plans(quarter):
    from territory.sample import sample_plans
    from territory.local_search import search

    run = sample_plans(STUDY.graph, STUDY.clinics, 6, 0.25, 1000, 7)
    dice = np.random.default_rng(1)
    for number in range(100):
        plan = dict(zip(run.areas, map(int, run.labels[number * 10])))
        case = with_plan(CASE, plan)
        locked = frozenset(int(a) for a in dice.choice(run.areas, 30, replace=False))
        if number % 4 != quarter:
            continue
        for fix in search(case.city(STUDY, locked), plan, 4):
            assert not rules_broken(STUDY, case, fix.plan, locked)


def test_hand_moves_on_offer_never_break_a_rule():
    for area in sorted(CASE.plan):
        for rep in allowed_reps(STUDY, CASE, CASE.plan, area, frozenset()):
            after = {**CASE.plan, area: rep}
            assert is_connected(after, STUDY.graph) and not rules_broken(STUDY, CASE, after, frozenset())


def test_cut_off_areas_are_joined_up():
    table, found = uploaded(b"Community,Rep\nAl Karama,A\nMarsa Dubai,A\nMirdif,B\nAl Barsha First,B\n")
    case = uploaded_case(found)
    if not loose_pieces(STUDY, case):  # force a cut-off area
        far = next(a for a in sorted(case.plan) if case.plan[a] == 0 and not any(case.plan[n] == 1 for n in STUDY.graph[a]))
        case = with_plan(case, {**case.plan, far: 1})
    joined = join_pieces(STUDY, case)
    assert not loose_pieces(STUDY, joined) and set(joined.plan) == set(STUDY.graph)


@pytest.fixture(scope="module")
def after():
    return tradeoff_line(STUDY, CASE)[0][saved_stop()].fix.plan


def pdf_text(case, plan) -> tuple[int, str]:
    above, below = _notes(case, plan, "How sure.", None)
    pages = pypdf.PdfReader(io.BytesIO(exports.memo_pdf(STUDY, case, plan, headline(case, plan), above, below, "1 May 2030"))).pages
    return len(pages), " ".join(page.extract_text() for page in pages)


def test_the_memo_is_one_page_with_the_right_numbers(after):
    pages, text = pdf_text(CASE, after)
    assert pages == 1
    assert headline(CASE, after).format(*CASE.reps).split(". ")[0] in " ".join(text.split())
    for name in move_table(STUDY, CASE, after)["Area"]:
        assert name in " ".join(text.split())


@pytest.mark.parametrize("names", [["سارة", "عمر"], ["Zoë <b>", "A & B {0}"], ["李雷", "=cmd()"], ["A" * 80, "B"]])
def test_the_memo_copes_with_unusual_names(names):
    rows = f'Community,Rep\nAl Karama,"{names[0]}"\nMarsa Dubai,"{names[1]}"\n'
    case = uploaded_case(uploaded(rows.encode("utf-8-sig"))[1])
    answer = tradeoff_line(STUDY, case)[0][10].fix.plan
    assert pdf_text(case, answer)[0] == 1
    exports.moves_excel(STUDY, case, answer, [headline(case, answer)])


def test_excel_numbers_equal_the_apps(after):
    book = openpyxl.load_workbook(io.BytesIO(exports.moves_excel(STUDY, CASE, after, ["note"])))
    moves = move_table(STUDY, CASE, after)
    rows = list(book["Moves"].values)
    assert list(rows[0]) == list(moves.columns) and len(rows) == len(moves) + 1
    for mine, theirs in zip(rows[1:], moves.values.tolist()):
        assert all(a == (pytest.approx(b) if isinstance(b, float) else b) for a, b in zip(mine, theirs, strict=True))
    assert [row[1] for row in list(book["Gap"].values)[1:]] == pytest.approx(
        [gap(CASE.totals.values()), gap(territory_totals(after, CASE.points).values())])


def test_the_example_csv_loads_back_as_the_same_plan(after):
    found = uploaded(exports.crm_csv(STUDY, CASE, after, None))[1]
    assert [found.reps[found.plan[a]] for a in sorted(after)] == [CASE.reps[after[a]] for a in sorted(after)]
    assert found.points == pytest.approx(CASE.points, abs=1e-6) and found.visits == CASE.clinics


def test_an_uploaded_csv_keeps_its_rows_and_loads_back_as_the_same_plan():
    content = template_csv(STUDY) + "Atlantis,Rep 9,-5,1\r\nAl Karama,=Bad,1,1\r\n".encode()
    table, found = uploaded(content)
    case = uploaded_case(found)
    case = join_pieces(STUDY, case)
    after = tradeoff_line(STUDY, case)[0][5].fix.plan
    content = exports.crm_csv(STUDY, case, after, (table, found))
    back = pd.read_csv(io.BytesIO(content), dtype=str)
    assert len(back) == len(table) and back.columns.tolist() == [*table.columns, "New rep"]
    assert back["Rep"].iloc[-1] == "'=Bad" and back["Potential"].iloc[-2] == "-5"
    again = uploaded(content)[1]
    listed = set(STUDY.graph) - set(found.filled)
    assert all(again.reps[again.plan[a]] == case.reps[after[a]] for a in listed)


def test_the_saved_stop_is_the_one_in_the_results():
    checks = json.loads((RESULTS / "tradeoff_checks.json").read_text(encoding="utf-8"))
    assert saved_stop() == checks["where_to_stop"][LEAD_PLAN]


def test_a_list_with_a_big_hole_says_so_on_the_screen_and_in_the_memo():
    """A first-time run got a confident wrong answer from a list where most rows were left out."""
    rows = "Area,Account Manager,Yearly Sales\nKarama,Omar Said,100\nMirdif,Fatima Hassan,50\nAtlantis,Priya Nair,500\n"
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    app.segmented_control[0].set_value("My own list").run()
    app.file_uploader[0].set_value(("mine.csv", rows.encode(), "text/csv")).run()
    assert app.session_state["columns"][("Area", "Account Manager", "Yearly Sales")]["rep"] == "Account Manager"
    assert not app.error and len(app.metric) == 0  # it asks about Atlantis before showing any answer
    next(b for b in app.button if b.label == "Use these areas and carry on").click().run()
    assert not app.exception
    assert "77%" in app.error[0].value and "Priya Nair" in app.error[0].value
    assert len(app.metric) == 0  # a rep is missing, so there is still no answer to misuse
    case = uploaded_case(uploaded(rows.encode())[1])
    text = " ".join(pdf_text(case, case.plan)[1].split())
    assert "1 of the 3 rows in the list could not be used. They hold 77% of its total." in text


def test_the_stop_looks_past_moves_that_do_nothing_alone():
    assert sensible_stop([1.27, 1.27, 0.61, 0.50, 0.31, 0.30, 0.30]) == 4
    assert sensible_stop([1.0, 0.6, 0.58, 0.3]) == 1  # the study's rule: stop at the first small gain
    assert sensible_stop([1.0, 0.99, 0.98]) == 0 and sensible_stop([0.0, 0.0]) == 0


def test_a_rep_spelled_two_ways_can_be_joined():
    rows = "Area,Rep,Sales\nKarama,Omar Said,100\nMirdif,Fatima Hassan,50\nMirdif,Fatima Hassan,50\nAl Garhoud,Fatima Hasan,20\n"
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    app.segmented_control[0].set_value("My own list").run()
    app.file_uploader[0].set_value(("mine.csv", rows.encode(), "text/csv")).run()
    assert "Fatima Hassan has 5.0 times the potential of Fatima Hasan." in app.title[1].value
    next(c for c in app.checkbox if "same person" in c.label).check().run()
    assert not app.exception and "Fatima Hassan has 1.2 times the potential of Omar Said." in app.title[1].value


MESSY = """Area,Rep,Sales
Al Karama,Omar,100
Al Karama,Sara,60
Al Karama,Sara,30
Mirdif,Sara,200
Dubai Marina,Omar,90
Al Garhoud,Zed,150
Al Safa First,Zed,40
"""


def test_today_is_the_list_as_given_and_every_customer_who_changes_rep_is_counted():
    """A realistic list was tidied up in silence, and the app then called a worse plan fairer."""
    table, found = uploaded(MESSY.encode())
    case = join_pieces(STUDY, uploaded_case(found))
    assert sum(case.totals.values()) == 670
    assert {case.reps[r]: v for r, v in case.totals.items()} == {"Omar": 190, "Sara": 290, "Zed": 190}
    after = tradeoff_line(STUDY, case)[0][0].fix.plan  # no moves chosen, only the tidying up
    back = pd.read_csv(io.BytesIO(exports.crm_csv(STUDY, case, after, (table, found))))
    changed = back[back["New rep"] != back["Rep"]]
    assert len(changed) == sum(customers for *_, customers in case.changes(after)) > 0
    moves = move_table(STUDY, case, after)
    assert moves["Potential"].sum() == changed["Sales"].sum()
    book = openpyxl.load_workbook(io.BytesIO(exports.moves_excel(STUDY, case, after, ["note"], (table, found))))
    assert book["Customers"].max_row - 1 == len(changed)
    new_totals = back.groupby("New rep")["Sales"].sum().to_dict()
    shown = exports.rep_table(case, after).set_index("Rep")["Potential after"].to_dict()
    assert shown == pytest.approx(new_totals)


def test_the_cost_of_tidying_up_a_list_is_stated():
    case = join_pieces(STUDY, uploaded_case(uploaded(MESSY.encode())[1]))
    words = tidying_words(case)
    moved = {area for area, *_ in case.changes(case.plan)}
    assert f"include {len(moved)} area" in words
    assert f"from {gap(case.totals.values()):.0%} to {gap(territory_totals(case.plan, case.points).values()):.0%}" in words
    assert tidying_words(CASE) == ""


def test_the_slider_starts_where_the_plan_beats_the_list_as_it_is_today():
    case = uploaded_case(uploaded(MESSY.encode())[1])
    today = gap(case.totals.values())
    assert choose_stop(case, [today + 0.5, today + 0.2, today - 0.01, today - 0.2, today - 0.2]) == 3
    assert choose_stop(case, [today + 0.5, today + 0.4]) == 1  # nothing beats today, so the page says keep your plan


def test_a_perfect_list_has_nothing_to_complain_about():
    found = uploaded(template_csv(STUDY))[1]
    assert found.left_out.empty and uploaded_case(found).notes == ()


def test_the_page_works_when_the_richest_rep_has_one_area():
    rows = "Area,Rep,Sales\nAl Mizhar Second,Rich,1000\nAl Mizhar First,Bo,1\nAl Khwaneej First,Al,1\n"
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    app.segmented_control[0].set_value("My own list").run()
    app.file_uploader[0].set_value(("mine.csv", rows.encode(), "text/csv")).run()
    assert not app.exception


def test_odd_names_cannot_add_links_or_pictures_to_the_page():
    assert plain("![x](https://a.b/c.png)") == "\\!\\[x\\]\\(https\\://a.b/c.png\\)"


def test_odd_headings_are_made_safe_in_the_csv():
    table, found = uploaded(b'Area,Rep,"=HYPERLINK(1)"\nAl Karama,Omar,x\nMirdif,Sara,y\n')
    case = uploaded_case(found)
    assert b"'=HYPERLINK" in exports.crm_csv(STUDY, case, case.plan, (table, found))


def test_trying_to_prove_never_forgets_what_was_known():
    start = tradeoff_line(STUDY, CASE)[0][6]
    assert start.lowest_possible > 0.2
    import territory.app.case as module
    module.SOLVER_SECONDS, before = 0.2, module.SOLVER_SECONDS
    try:
        assert prove(STUDY, CASE, start, frozenset()).lowest_possible >= start.lowest_possible
    finally:
        module.SOLVER_SECONDS = before


def test_the_rep_table_on_screen_shows_the_same_numbers_as_the_map():
    app = AppTest.from_file(MAIN, default_timeout=60).run()
    table = next(d.value for d in app.dataframe if "Potential now" in d.value.columns)
    assert table["Potential now"].tolist() == [round(value) for value in CASE.totals.values()]


def test_the_memo_lists_only_the_reps_whose_numbers_change():
    stop = saved_stop()
    after = tradeoff_line(STUDY, CASE)[0][stop].fix.plan
    text = " ".join(pdf_text(CASE, after)[1].split())
    assert "Rep B 114.4 187.5 526 854" in text and "Rep C 266.7 193.6" in text
    assert "Rep A 141" not in text and "Rep F 173" not in text
