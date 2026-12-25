"""Decide which community each clinic is in, and record how we decided."""

import geopandas as gpd
import pandas as pd

from territory.load import DataError, clean_name

UNPLACED = "unplaced"


def read_aliases(path, area_ids: set[int]) -> pd.DataFrame:
    """The written list of other names for communities."""
    aliases = pd.read_csv(path)
    unknown = set(aliases["area_id"]) - area_ids
    if unknown:
        raise DataError(f"{path.name} points to communities that do not exist: {sorted(unknown)}.")
    aliases["key"] = aliases["name_in_clinic_file"].map(clean_name)
    if aliases["key"].duplicated().any():
        raise DataError(f"{path.name} lists the same name twice.")
    return aliases


def place_clinics(
    clinics: pd.DataFrame, communities: gpd.GeoDataFrame, aliases: pd.DataFrame
) -> pd.DataFrame:
    """Add area_id and placed_by to every clinic.

    We try these in order and stop at the first that works:
    1. the area name is exactly a community name
    2. the area name is on our written list
    3. the coordinates fall inside a community
    4. the address line is exactly a community name, or on our list
    """
    exact = {clean_name(name): area for name, area in zip(communities["name"], communities["area_id"])}
    exact.pop("", None)  # a blank or Arabic-only name must never match anything
    listed = dict(zip(aliases["key"], aliases["area_id"]))
    kind = dict(zip(aliases["key"], aliases["kind"]))

    area_key = clinics["area_name"].map(clean_name)
    address_key = clinics["address"].map(clean_name)
    by_point = area_at_point(clinics, communities)

    steps = [
        (area_key.map(exact), pd.Series("exact name", clinics.index)),
        (area_key.map(listed), area_key.map(kind)),
        (by_point, pd.Series("coordinates", clinics.index)),
        (address_key.map({**listed, **exact}), pd.Series("address line", clinics.index)),
    ]
    placed = clinics.copy()
    placed["area_id"] = pd.Series(pd.NA, clinics.index, dtype="Int64")
    placed["placed_by"] = UNPLACED
    for area, how in steps:
        use = placed["area_id"].isna() & area.notna()
        placed.loc[use, "area_id"] = area[use].astype("Int64")
        placed.loc[use, "placed_by"] = how[use]
    return placed


def area_at_point(clinics: pd.DataFrame, communities: gpd.GeoDataFrame) -> pd.Series:
    """The community each usable point falls in. Empty where there is none."""
    good = clinics[clinics["good_point"]]
    points = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy(good["longitude"], good["latitude"]), index=good.index, crs=4326
    ).to_crs(communities.crs)
    joined = points.sjoin(communities[["area_id", "geometry"]], predicate="within")
    joined = joined[~joined.index.duplicated()]  # a point on a shared line counts once
    return joined["area_id"].reindex(clinics.index).astype("Int64")


def distance_to_named_area(placed: pd.DataFrame, communities: gpd.GeoDataFrame) -> pd.Series:
    """Metres from each usable point to the community its name gave.

    Latitude is rounded to 0.01 degrees, so the true point is up to about 550 m
    north or south. A distance below 600 m therefore counts as agreement.
    """
    named = placed[placed["good_point"] & ~placed["placed_by"].isin(["coordinates", "address line", UNPLACED])]
    points = gpd.GeoSeries(
        gpd.points_from_xy(named["longitude"], named["latitude"]), index=named.index, crs=4326
    ).to_crs(communities.crs)
    shapes = communities.set_index("area_id").geometry.loc[named["area_id"].astype(int)]
    shapes.index = named.index
    return points.distance(shapes)
