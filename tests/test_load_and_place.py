"""Reading the raw files: good input is read correctly, bad input gets a clear message."""

import pandas as pd
import pytest
from conftest import clinic, write_clinics, write_communities

from territory.estimate import add_size_group, points_by_area, read_weights
from territory.load import DataError, only_file, read_clinics, read_communities
from territory.neighbours import areas_to_keep, neighbour_map
from territory.place import place_clinics, read_aliases

NO_LINKS = pd.DataFrame(columns=["area_a", "area_b", "reason"])


def _aliases(tmp_path, text="Nickname,313,everyday name,test"):
    path = tmp_path / "aliases.csv"
    path.write_text(f"name_in_clinic_file,area_id,kind,reason\n{text}\n", encoding="utf-8")
    return path


def test_keeps_active_clinics_once_and_the_newest_row(tmp_path):
    rows = [
        clinic(1, "Middle", load_timestamp="2025-01-01", facilitysubcategorynameenglish="Drug store"),
        clinic(1, "Middle", load_timestamp="2026-01-01"),
        clinic(2, "Middle", status="FAC_CAN"),
    ]
    clinics = read_clinics(write_clinics(tmp_path / "c.csv", rows))
    assert clinics["clinic_id"].tolist() == ["0001"]
    assert clinics["clinic_type"].tolist() == ["General Clinic"]


def test_bad_points_are_not_used(tmp_path):
    rows = [
        clinic(1, "Middle"),
        clinic(2, "Middle", xcoordinate="25.17", ycoordinate="55.150404000000"),
        clinic(3, "Middle", xcoordinate="", ycoordinate="text"),
        clinic(4, "Middle", xcoordinate="25.20", ycoordinate="55.215"),
    ]
    clinics = read_clinics(write_clinics(tmp_path / "c.csv", rows))
    assert clinics["good_point"].tolist() == [False, False, False, True]


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([], "no clinics with status"),
        ([clinic(1, "Middle", status="FAC_CAN")], "no clinics with status"),
        ([clinic(1, "Middle", id="  ")], "no ID"),
    ],
)
def test_unusable_clinic_files_say_why(tmp_path, rows, message):
    with pytest.raises(DataError, match=message):
        read_clinics(write_clinics(tmp_path / "c.csv", rows))


def test_missing_columns_are_named(tmp_path):
    path = tmp_path / "c.csv"
    path.write_text("id,status\n1,FAC_ACT\n", encoding="utf-8")
    with pytest.raises(DataError, match="areaenglish"):
        read_clinics(path)


def test_missing_raw_file_says_what_is_expected(tmp_path):
    with pytest.raises(DataError, match="Expected one"):
        only_file(tmp_path, "*.csv")


def test_communities_are_read_with_clean_names(tmp_path, squares):
    communities = read_communities(write_communities(tmp_path / "m.kml", squares))
    assert communities["name"].tolist()[0] == "WEST END"
    assert communities.geometry.is_valid.all()


@pytest.mark.parametrize("content", ["not xml", "<kml/>"])
def test_unusable_maps_say_why(tmp_path, content):
    path = tmp_path / "m.kml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(DataError):
        read_communities(path)


def test_the_same_community_code_twice_is_refused(tmp_path, squares):
    with pytest.raises(DataError, match="twice"):
        read_communities(write_communities(tmp_path / "m.kml", [*squares, squares[0]]))


def test_each_way_of_placing_a_clinic(tmp_path, squares):
    rows = [
        clinic(1, "Middle"),
        clinic(2, "NICKNAME"),
        clinic(3, "Somewhere", xcoordinate="25.205", ycoordinate="55.205"),
        clinic(4, "", addresslinetwoenglish="East-End"),
        clinic(5, "Somewhere"),
    ]
    communities = read_communities(write_communities(tmp_path / "m.kml", squares))
    clinics = read_clinics(write_clinics(tmp_path / "c.csv", rows))
    aliases = read_aliases(_aliases(tmp_path), set(communities["area_id"]))
    placed = place_clinics(clinics, communities, aliases)
    assert placed["area_id"].fillna(0).tolist() == [312, 313, 311, 313, 0]
    assert placed["placed_by"].tolist() == [
        "exact name",
        "everyday name",
        "coordinates",
        "address line",
        "unplaced",
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Nickname,999,everyday name,test", "do not exist"),
        ("Nick,313,spelling,a\nNICK,312,spelling,b", "same name twice"),
    ],
)
def test_bad_alias_lists_are_refused(tmp_path, text, message):
    with pytest.raises(DataError, match=message):
        read_aliases(_aliases(tmp_path, text), {312, 313})


def test_corners_are_not_neighbours(tmp_path, squares):
    communities = read_communities(write_communities(tmp_path / "m.kml", squares))
    graph = neighbour_map(communities, NO_LINKS)
    assert set(graph.edges) == {(311, 312), (312, 313)}


def test_empty_areas_are_kept_only_to_join_the_map(tmp_path, squares):
    communities = read_communities(write_communities(tmp_path / "m.kml", squares))
    graph = neighbour_map(communities, NO_LINKS)
    assert areas_to_keep(graph, {311, 313}) == ({311, 312, 313}, {312})
    with pytest.raises(DataError, match="cannot be reached"):
        areas_to_keep(graph, {311, 891})


def test_an_unknown_clinic_type_is_named():
    with pytest.raises(DataError, match="Moon Clinic"):
        add_size_group(pd.DataFrame({"clinic_type": ["Moon Clinic"]}))


def test_points_add_up_and_follow_the_weights():
    counts = pd.DataFrame(
        {
            "area_id": [1, 2, 2],
            "status": ["FAC_ACT", "FAC_ACT", "FAC_ACT_AEX"],
            "size_group": ["hospital_large", "small", "small"],
            "clinics": [1, 1, 5],
        }
    )
    main = points_by_area(counts)
    assert main.sum() == pytest.approx(1000)
    assert main[1] / main[2] == pytest.approx(120)
    assert points_by_area(counts, "with_aex")[1] / points_by_area(counts, "with_aex")[2] == 20
    assert points_by_area(counts, "no_big_hospitals")[1] == 0
    assert read_weights().loc["hospital_large", "capped"] == 30
