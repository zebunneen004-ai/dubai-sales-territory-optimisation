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
    allowed_reps, example_case, join_pieces, loose_pieces, move_table, ranks, rules_broken, sampled_gaps_for,
    saved_stop, tradeoff_line, uploaded_case, with_plan,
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
    assert shown["Clinics that change rep"] == f"{facts.clinics_moved:,}"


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


def test_suggestions_never_break_a_rule_on_100_random_plans():
    from territory.sample import sample_plans
    from territory.local_search import search

    run = sample_plans(STUDY.graph, STUDY.clinics, 6, 0.25, 1000, 7)
    dice = np.random.default_rng(1)
    for number in range(100):
        plan = dict(zip(run.areas, map(int, run.labels[number * 10])))
        case = with_plan(CASE, plan)
        locked = frozenset(int(a) for a in dice.choice(run.areas, 30, replace=False))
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
    pages = pypdf.PdfReader(io.BytesIO(exports.memo_pdf(STUDY, case, plan, headline(case, plan), above, below))).pages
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
