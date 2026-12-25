"""Uploaded lists: good ones are read correctly, bad ones get a clear message."""

import io

import pandas as pd
import pytest

from territory.paths import REFERENCE
from territory.study import load_study
from territory.upload import UploadError, find_area, guess_columns, known_names, names_to_check, read_file, read_list, similar_reps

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
    assert load(text).value_left_out == pytest.approx(3 / 1018)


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
        ("Community,Rep\nباريس,Sara\nروما,Omar\n", "a.csv", "No row could be used"),
        ("Colour,Size\nred,1\n", "a.csv", "Choose the column"),
        ("Community,Rep\nAl Karama,Sara\nDubai Marina,Sara\n", "a.csv", "Only one rep"),
        ("Community,Rep\nParis,Sara\nRome,Omar\n", "a.csv", "No row could be used"),
        ("Community,Rep,Potential\nAl Karama,Sara,0\nDubai Marina,Omar,0\n", "a.csv", "is zero"),
        ("Community,Rep,Potential\nAl Karama,Sara,\nDubai Marina,Omar,-1\n", "a.csv", "No row could be used"),
        ("Community,Community\nAl Karama,Sara\n", "a.csv", "same heading|Choose the column"),
    ],
)
def test_twelve_bad_files_each_get_a_clear_message(content, name, message):
    with pytest.raises(UploadError, match=message):
        load(content, name)


def test_arabic_area_names_work():
    found = load("Community,Rep\nالكرامة,Sara\nالقرهود,Omar\n")
    assert found.rows_used == 2 and {STUDY.names[a] for a in found.points if found.points[a]} == {"Al Karama", "Al Garhoud"}


def test_columns_are_guessed_by_what_is_in_them():
    table = read_file("a.csv", b"Customer,Location,Account Manager,Annual Sales (AED)\nClinic A,Karama,Omar,\"1,000\"\n")
    assert guess_columns(table) == {
        "area": "Location", "rep": "Account Manager", "value": "Annual Sales (AED)", "visits": None}


def test_everyday_names_are_asked_about_and_never_guessed_in_silence():
    names = pd.Series(["Deira", "Deira", "Busines Bay", "Atlantis", "JVC", "Karama", ""])
    asked = names_to_check(STUDY, names).set_index("name")
    assert set(asked.index) == {"Deira", "Busines Bay", "Atlantis"} and asked.loc["Deira", "rows"] == 2
    assert STUDY.names[asked.loc["Busines Bay", "area"]] == "Business Bay" and pd.isna(asked.loc["Atlantis", "area"])
    assert not {"DEIRA", "AL BARSHA", "BARSHA"} & set(known_names(STUDY))


def test_answers_about_names_are_used():
    table = read_file("a.csv", b"Community,Rep\nDeira,Sara\nMirdif,Omar\n")
    found = read_list(STUDY, table, guess_columns(table), {"Deira": 129})
    assert found.rows_used == 2 and found.points[129] == 1


def test_every_name_we_know_is_an_area_in_the_study():
    for name in pd.read_csv(REFERENCE / "upload_names.csv")["area_id"]:
        assert name in STUDY.graph


def test_names_that_look_like_one_rep_spelled_two_ways():
    assert similar_reps(["Fatima Hasan", "Fatima Hassan", "Omar Said", "Rep 11", "Rep 12"]) == [("Fatima Hasan", "Fatima Hassan")]


@pytest.mark.parametrize("amounts", [("1,5", "12"), ("1.234,56", "10"), ("2,25", "1,000")])
def test_a_comma_that_may_be_a_decimal_stops_with_a_message(amounts):
    with pytest.raises(UploadError, match="decimal"):
        load("Area;Rep;Sales\nAl Karama;Omar;{}\nMirdif;Sara;{}\n".format(*amounts))


def test_amounts_people_write():
    found = load('Area,Rep,Sales\nAl Karama,Omar,"AED 12,34,500"\nMirdif,Sara,"1,200.50"\nMirdif,Sara,5 or 6\nMirdif,Sara,$20\n')
    assert sorted(v for v in found.points.values() if v) == [1220.5, 1234500]
    assert found.amounts_unread == 1


def test_row_numbers_and_double_headings():
    found = load("Area,Rep\n\nAl Karama,Omar\n\nAtlantis,Omar\nMirdif,Sara\n")
    assert found.left_out["row"].tolist() == [5] and found.rows == 3
    with pytest.raises(UploadError, match="same heading"):
        load("Area,Rep,Rep\nAl Karama,Omar,Sara\n")


def test_names_with_numbers_or_other_spellings_are_the_right_area():
    known = known_names(STUDY)
    for name, area in {"Umm Suqeim 2": "Umm Suqeim Second", "Qusais Industrial 2": "Al Qusais Ind. Second",
                       "Al Quoz Industrial Area 3": "Al Qouz Ind. Third", "Barsha South 4": "Al Barsha South Fourth"}.items():
        assert STUDY.names[find_area(name, known, set())] == area


def test_two_spellings_with_only_capitals_different_are_asked_about():
    assert similar_reps(["OMAR", "Omar", "Sara"]) == [("OMAR", "Omar")]


def test_letters_that_excel_and_pdf_cannot_hold_are_removed():
    assert load("Area,Rep\nAl Karama,Om\x01ar\nMirdif,Sa\ufffera\n").reps == ["Omar", "Sara"]
