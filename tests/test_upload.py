"""Uploaded lists: good ones are read correctly, bad ones get a clear message."""

import io

import pandas as pd
import pytest

from territory.study import load_study
from territory.upload import UploadError, guess_columns, read_file, read_list

STUDY = load_study()
GOOD = "Community,Rep,Potential,Visits\nAl Barsha First,Sara,10,3\nAL KARAMA,Omar,\"1,000\",2\nDubai Marina,Sara,5,1\n"


def load(text: str | bytes, name: str = "list.csv", **columns):
    content = text if isinstance(text, bytes) else text.encode("utf-8-sig")
    table = read_file(name, content)
    return read_list(STUDY, table, {**guess_columns(table), **columns})


def test_a_good_list():
    found = load(GOOD)
    area = {name: number for number, name in STUDY.names.items()}
    assert found.reps == ["Omar", "Sara"] and (found.rows, found.rows_used) == (3, 3)
    assert found.plan[area["Al Karama"]] == 0 and found.points[area["Al Karama"]] == 1000
    assert found.plan[area["Al Barsha First"]] == 1 and found.visits[area["Al Barsha First"]] == 3
    assert set(found.plan) == set(STUDY.graph)  # every area has a rep
    assert len(found.filled) == len(STUDY.graph) - 3


def test_excel_and_semicolons_give_the_same_list():
    book = io.BytesIO()
    pd.read_csv(io.StringIO(GOOD)).to_excel(book, index=False)
    assert load(book.getvalue(), "list.xlsx").plan == load(GOOD).plan
    assert load(GOOD.replace('"1,000"', "1000").replace(",", ";")).points == load(GOOD).points


def test_rows_we_cannot_use_are_listed_with_their_row_number():
    text = GOOD + "Atlantis,Sara,1,1\n,Sara,1,1\nAl Karama,,1,1\nAl Karama,Omar,lots,1\nAl Karama,Omar,-5,1\n"
    left_out = load(text).left_out
    assert left_out["row"].tolist() == [5, 6, 7, 8, 9]
    assert left_out["reason"].tolist()[:3] == ["area not recognised", "no area", "no rep"]
    assert left_out["reason"].str.startswith("value").sum() == 2


def test_an_area_with_two_reps_is_reported():
    shared = load(GOOD + "Al Karama,Sara,1,1\n").shared
    assert shared.values.tolist() == [["Al Karama", "Omar", "Sara"]]


def test_arabic_rep_names_work():
    assert "سارة" in load(GOOD.replace("Sara", "سارة")).reps


@pytest.mark.parametrize(
    ("content", "name", "message"),
    [
        (b"", "a.csv", "is empty"),
        (b"Community,Rep\n", "a.csv", "no rows"),
        (b"%PDF-1.4 nonsense", "a.pdf", "CSV or an Excel"),
        (b"not really excel", "a.xlsx", "does not look like"),
        ("Community,Rep\nوسط,سارة\n".encode("cp1256"), "a.csv", "CSV UTF-8"),
        ("Community,Rep\nالكرامة,Sara\nديرة,Omar\n", "a.csv", "No row could be used"),
        ("Colour,Size\nred,1\n", "a.csv", "Choose the column"),
        ("Community,Rep\nAl Karama,Sara\nDubai Marina,Sara\n", "a.csv", "Only one rep"),
        ("Community,Rep\nParis,Sara\nRome,Omar\n", "a.csv", "No row could be used"),
        ("Community,Rep,Potential\nAl Karama,Sara,0\nDubai Marina,Omar,0\n", "a.csv", "is zero"),
        ("Community,Rep,Potential\nAl Karama,Sara,\nDubai Marina,Omar,n/a\n", "a.csv", "No row could be used"),
        ("Community,Community\nAl Karama,Sara\n", "a.csv", "same heading|Choose the column"),
    ],
)
def test_twelve_bad_files_each_get_a_clear_message(content, name, message):
    with pytest.raises(UploadError, match=message):
        load(content, name)
