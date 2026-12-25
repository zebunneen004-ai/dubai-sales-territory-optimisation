"""Build the database from the raw files, and run the readable queries in sql/.

Run it with:  python -m territory.database
"""

from pathlib import Path

import duckdb
import geopandas as gpd
import networkx as nx
import pandas as pd

from territory.estimate import MAIN, add_size_group, read_weights
from territory.load import (
    ACTIVE,
    ACTIVE_AEX,
    DUBAI_BOX,
    LOCAL_METRES,
    only_file,
    read_clinics,
    read_communities,
)
from territory.neighbours import areas_to_keep, neighbour_map, read_road_links
from territory.paths import DATABASE, RAW, REFERENCE, SQL
from territory.place import place_clinics, read_aliases
from territory.plans import PLAN_NAMES, everyday_plans

TEAM_SIZES = (4, 6, 8)
REP_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _query_text(name: str) -> str:
    return (SQL / name).read_text(encoding="utf-8")


def run_query(connection: duckdb.DuckDBPyConnection, name: str) -> pd.DataFrame:
    """Run one of the files in sql/ and return the rows."""
    return connection.sql(_query_text(name)).df()


def _areas_table(communities: gpd.GeoDataFrame, graph: nx.Graph, kept: set, joining: set) -> pd.DataFrame:
    areas = pd.DataFrame({"area_id": communities["area_id"], "name": communities["name"]})
    areas["sector"] = areas["area_id"] // 100
    areas["district"] = areas["area_id"] // 10
    areas["x"] = [graph.nodes[a]["x"] for a in areas["area_id"]]
    areas["y"] = [graph.nodes[a]["y"] for a in areas["area_id"]]
    areas["in_study"] = areas["area_id"].isin(kept)
    areas["note"] = None
    areas.loc[areas["area_id"].isin(joining), "note"] = "no clinics, kept to join the map"
    areas.loc[~areas["in_study"], "note"] = "no clinics, left out"
    return areas


def _clinics_table(clinics: pd.DataFrame) -> pd.DataFrame:
    points = gpd.GeoSeries(
        gpd.points_from_xy(clinics["longitude"], clinics["latitude"]), index=clinics.index, crs=4326
    )
    # Bad points are blanked. Moving them inside the box first keeps the conversion quiet.
    points[~clinics["good_point"]] = gpd.points_from_xy([DUBAI_BOX[0]], [DUBAI_BOX[1]])[0]
    points = points.to_crs(LOCAL_METRES)
    table = pd.DataFrame(
        {
            "clinic_id": clinics["clinic_id"],
            "status": clinics["status"],
            "area_id": clinics["area_id"],
            "category": clinics["clinic_type"],
            "size_group": clinics["size_group"],
            "size_weight": clinics["size_group"].map(read_weights()[MAIN]),
            "x": points.x.where(clinics["good_point"]),
            "y": points.y.where(clinics["good_point"]),
            "staff_count": pd.Series(pd.NA, clinics.index, dtype="Int64"),
            "placed_by": clinics["placed_by"],
        }
    )
    return table


def _plan_tables(graph: nx.Graph, clinics: dict[int, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    reps, assignments = [], []
    for size in TEAM_SIZES:
        homes, plans = everyday_plans(graph, clinics, size)
        for number, home in enumerate(homes):
            letter = REP_LETTERS[number]
            reps.append((f"{size}-{letter}", f"Rep {letter}", size, home))
        for name, plan in plans.items():
            for area, rep in sorted(plan.items()):
                assignments.append((f"{name}-{size}", area, f"{size}-{REP_LETTERS[rep]}"))
    return (
        pd.DataFrame(reps, columns=["rep_id", "label", "team_size", "home_area_id"]),
        pd.DataFrame(assignments, columns=["plan_id", "area_id", "rep_id"]),
    )


def build_database(raw: Path = RAW, target: Path = DATABASE) -> Path:
    """Rebuild everything from the two raw files."""
    communities = read_communities(only_file(raw, "*.kml"))
    area_ids = set(communities["area_id"])
    clinics = read_clinics(only_file(raw, "*.csv"), (ACTIVE, ACTIVE_AEX))
    clinics = place_clinics(clinics, communities, read_aliases(REFERENCE / "area_aliases.csv", area_ids))
    clinics = add_size_group(clinics)

    full_map = neighbour_map(communities, read_road_links(REFERENCE / "road_links.csv", area_ids))
    counts = clinics.loc[clinics["status"] == ACTIVE, "area_id"].value_counts()
    kept, joining = areas_to_keep(full_map, set(counts.index.astype(int)))
    study_map = full_map.subgraph(sorted(kept)).copy()
    reps, assignments = _plan_tables(study_map, {a: int(counts.get(a, 0)) for a in study_map})

    tables = {
        "areas": _areas_table(communities, full_map, kept, joining),
        "area_links": pd.DataFrame(
            [(min(a, b), max(a, b), d["km"], d["reason"]) for a, b, d in full_map.edges(data=True)],
            columns=["area_a", "area_b", "km", "reason"],
        ),
        "clinics": _clinics_table(clinics),
        "reps": reps,
        "assignments": assignments,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    with duckdb.connect(str(target)) as connection:
        connection.execute(_query_text("schema.sql"))
        for name, table in tables.items():
            connection.register("incoming", table)
            connection.execute(f"INSERT INTO {name} BY NAME SELECT * FROM incoming")
            connection.unregister("incoming")
    return target


def main() -> None:
    build_database()
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        print(run_query(connection, "05_data_checks.sql").to_string(index=False))
        totals = run_query(connection, "02_territory_totals.sql")
        print(totals[["plan_id", "rep", "lives_in", "areas", "clinics"]].to_string(index=False))
    print(f"Built {DATABASE}. Plans: {', '.join(PLAN_NAMES.values())}.")


if __name__ == "__main__":
    main()
