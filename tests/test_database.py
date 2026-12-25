"""The database is built from raw files, and its own data checks pass. The city is made up."""

import duckdb
import pytest

from conftest import clinic, write_clinics, write_communities
from territory import database
from territory.measures import gap, territory_totals


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A made-up city of 48 squares, each about 3 km wide."""
    folder = tmp_path_factory.mktemp("city")
    raw, reference = folder / "raw", folder / "reference"
    raw.mkdir()
    reference.mkdir()
    squares = [
        (100 + 10 * (col // 2) + 5 * (col % 2) + row // 2 + 100 * (row % 2), f"AREA {row} {col}",
         55.0 + col * 0.03, 25.0 + row * 0.03)
        for row in range(6)
        for col in range(8)
    ]
    write_communities(raw / "areas.kml", squares, width=0.03)
    names = [name for _, name, _, _ in squares]
    rows = [clinic(n, names[(n * 7) % 48]) for n in range(400)]
    rows += [clinic(900, "NOWHERE"), rows[0], clinic(901, names[0], status="FAC_CLOSED")]
    write_clinics(raw / "clinics.csv", rows)
    (reference / "area_aliases.csv").write_text("name_in_clinic_file,area_id,kind,reason\n")
    (reference / "road_links.csv").write_text("area_a,area_b,reason\n")
    patch = pytest.MonkeyPatch()
    patch.setattr(database, "REFERENCE", reference)
    target = database.build_database(raw, folder / "city.duckdb")
    patch.undo()
    with duckdb.connect(str(target), read_only=True) as connection:
        yield connection


def test_data_checks_pass(built):
    checks = database.run_query(built, "05_data_checks.sql").set_index("check_name")["problems"]
    assert checks.pop("clinics with no area") == 1  # the one we put nowhere
    assert (checks == 0).all()


def test_repeats_and_closed_clinics_are_left_out(built):
    assert built.sql("SELECT count(*) FROM clinics").fetchall() == [(401,)]


def test_sql_gap_matches_python(built):
    from_sql = database.run_query(built, "03_plan_gap.sql").set_index("plan_id")["gap"]
    potential = database.run_query(built, "01_area_potential.sql")
    points = dict(zip(potential["area_id"], potential["potential"]))
    plans = built.sql("SELECT * FROM assignments").df()
    assert len(from_sql) == 9  # three plans for each of 4, 6 and 8 reps
    for plan_id, group in plans.groupby("plan_id"):
        plan = dict(zip(group["area_id"], group["rep_id"]))
        assert gap(territory_totals(plan, points).values()) == pytest.approx(from_sql[plan_id])


def test_shares_of_a_territory_add_up(built):
    shares = database.run_query(built, "04_area_share.sql")
    totals = shares.groupby(["plan_id", "rep_id"])["share_of_territory"].sum()
    assert totals.round(9).eq(1).all()
