"""Which areas touch, and which areas are in the study."""

import geopandas as gpd
import networkx as nx
import pandas as pd

from territory.load import DataError

MIN_BORDER_METRES = 50  # less than this is a corner or a drawing error, not a border
DRAWING_ERROR_METRES = 1  # shapes that nearly touch are treated as touching


def shared_borders(communities: gpd.GeoDataFrame) -> pd.DataFrame:
    """Every pair of communities that touch or nearly touch, with the shared length."""
    shapes = communities.set_index("area_id").geometry
    rows = []
    for area, shape in shapes.items():
        grown = shape.buffer(DRAWING_ERROR_METRES)
        for position in shapes.sindex.query(grown, predicate="intersects"):
            other = shapes.index[position]
            if other > area:
                length = grown.intersection(shapes.iloc[position].boundary).length
                rows.append((area, other, length))
    return pd.DataFrame(rows, columns=["area_a", "area_b", "metres"])


def read_road_links(path, area_ids: set[int]) -> pd.DataFrame:
    """Links added by hand, each with a reason."""
    links = pd.read_csv(path)
    unknown = (set(links["area_a"]) | set(links["area_b"])) - area_ids
    if unknown:
        raise DataError(f"{path.name} links communities that do not exist: {sorted(unknown)}.")
    if links["reason"].isna().any():
        raise DataError(f"{path.name} has a link without a reason.")
    return links


def neighbour_map(communities: gpd.GeoDataFrame, road_links: pd.DataFrame) -> nx.Graph:
    """A network of areas. Each link carries its reason and the distance between centres."""
    graph = nx.Graph()
    centres = communities.geometry.representative_point()
    for area, name, centre in zip(communities["area_id"], communities["name"], centres):
        graph.add_node(area, name=name, x=centre.x, y=centre.y)

    borders = shared_borders(communities)
    for row in borders[borders["metres"] >= MIN_BORDER_METRES].itertuples():
        graph.add_edge(row.area_a, row.area_b, reason="shared border")
    for row in road_links.itertuples():
        graph.add_edge(row.area_a, row.area_b, reason=row.reason)
    for a, b in graph.edges:
        graph.edges[a, b]["km"] = distance_km(graph, a, b)
    return graph


def distance_km(graph: nx.Graph, a: int, b: int) -> float:
    """Straight-line distance between two area centres."""
    dx = graph.nodes[a]["x"] - graph.nodes[b]["x"]
    dy = graph.nodes[a]["y"] - graph.nodes[b]["y"]
    return (dx**2 + dy**2) ** 0.5 / 1000


def areas_to_keep(graph: nx.Graph, with_clinics: set[int]) -> tuple[set[int], set[int]]:
    """Areas with clinics, plus the fewest empty areas we need to join them up.

    Start from the biggest joined-up block. Add the nearest separate block through
    as few empty areas as possible (shorter distance breaks ties). Repeat until
    everything is joined. This is a simple rule, not a proven minimum.
    """
    kept = set(with_clinics)

    def cost(_a: int, b: int, link: dict) -> float:
        empty = 0 if b in kept else 1
        return empty * 1_000_000 + link["km"]

    while True:
        blocks = sorted(nx.connected_components(graph.subgraph(kept)), key=lambda s: (-len(s), min(s)))
        if len(blocks) == 1:
            break
        costs, paths = nx.multi_source_dijkstra(graph, blocks[0], weight=cost)
        outside = [area for block in blocks[1:] for area in block if area in costs]
        if not outside:
            raise DataError(f"These areas cannot be reached: {sorted(set().union(*blocks[1:]))}.")
        nearest = min(outside, key=lambda area: (costs[area], area))
        kept |= set(paths[nearest])
    return kept, kept - with_clinics
