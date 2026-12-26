"""The small files every later step reads.

They hold counts per community, simplified community boundaries and nothing
about any single clinic, so the analysis can be rerun without the raw downloads.
"""

from dataclasses import dataclass
from functools import cached_property

import duckdb
import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely import coverage_simplify

from territory.estimate import MAIN, points_by_area
from territory.load import only_file, read_communities
from territory.paths import DATABASE, RAW, STUDY

SIMPLIFY_METRES = 60


@dataclass
class Study:
    """The city, the clinic counts, the fictional reps and the everyday plans."""

    graph: nx.Graph
    counts: pd.DataFrame
    homes: dict[int, list[int]]
    plans: dict[str, dict[int, int]]

    @cached_property
    def names(self) -> dict[int, str]:
        return dict(self.graph.nodes(data="name"))

    @cached_property
    def clinics(self) -> dict[int, int]:
        """Clinics to visit in each area. This is the workload."""
        active = self.counts[self.counts["status"] == "FAC_ACT"]
        per_area = active.groupby("area_id")["clinics"].sum()
        return {area: int(per_area.get(area, 0)) for area in self.graph}

    def points(self, version: str = MAIN) -> dict[int, float]:
        """Estimated potential of each area."""
        per_area = points_by_area(self.counts, version)
        return {area: float(per_area.get(area, 0.0)) for area in self.graph}


def nice_name(name: str) -> str:
    """AL QOUZ IND.FIRST -> Al Qouz Ind. First."""
    return " ".join(word.capitalize() for word in name.replace(".", ". ").split())


def export_study() -> None:
    """Write the small files from the database."""
    STUDY.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        tables = {
            "areas": "SELECT area_id, name, sector, round(x) AS x, round(y) AS y, note "
            "FROM areas WHERE in_study ORDER BY area_id",
            "links": "SELECT l.* REPLACE (round(l.km, 3) AS km) FROM area_links AS l "
            "JOIN areas AS a ON a.area_id = l.area_a JOIN areas AS b ON b.area_id = l.area_b "
            "WHERE a.in_study AND b.in_study ORDER BY area_a, area_b",
            "counts": "SELECT area_id, status, size_group, count(*) AS clinics FROM clinics "
            "WHERE area_id IS NOT NULL GROUP BY ALL ORDER BY ALL",
            "reps": "SELECT * FROM reps ORDER BY team_size, rep_id",
            "plans": "SELECT * FROM assignments ORDER BY plan_id, area_id",
        }
        frames = {name: connection.sql(query).df() for name, query in tables.items()}
    frames["areas"]["name"] = frames["areas"]["name"].map(nice_name)
    for name, frame in frames.items():
        frame.to_csv(STUDY / f"{name}.csv", index=False, lineterminator="\n")

    shapes = read_communities(only_file(RAW, "*.kml"))[["area_id", "geometry"]]
    shapes["geometry"] = coverage_simplify(shapes.geometry.array, SIMPLIFY_METRES)
    shapes["in_study"] = shapes["area_id"].isin(frames["areas"]["area_id"])
    shapes = shapes.to_crs(4326)
    shapes.to_file(STUDY / "shapes.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)


def load_study() -> Study:
    """Read the small files."""
    areas = pd.read_csv(STUDY / "areas.csv")
    links = pd.read_csv(STUDY / "links.csv")
    reps = pd.read_csv(STUDY / "reps.csv")
    plans = pd.read_csv(STUDY / "plans.csv")

    graph = nx.Graph()
    for row in areas.itertuples():
        graph.add_node(row.area_id, name=row.name, sector=row.sector, x=row.x, y=row.y)
    for row in links.itertuples():
        graph.add_edge(row.area_a, row.area_b, km=row.km, reason=row.reason)

    homes = {size: group["home_area_id"].tolist() for size, group in reps.groupby("team_size")}
    number = {rep: "ABCDEFGHIJKLMNOPQRSTUVWXYZ".index(rep[-1]) for rep in reps["rep_id"]}
    return Study(
        graph=graph,
        counts=pd.read_csv(STUDY / "counts.csv"),
        homes=homes,
        plans={
            plan: dict(zip(group["area_id"], group["rep_id"].map(number)))
            for plan, group in plans.groupby("plan_id")
        },
    )


def load_shapes() -> gpd.GeoDataFrame:
    """Simplified community shapes, for drawing only."""
    return gpd.read_file(STUDY / "shapes.geojson")
