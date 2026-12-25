"""Read the two raw files. Nothing is guessed here: bad input stops with a clear message."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import make_valid
from shapely.geometry import MultiPolygon, Polygon

ACTIVE = "FAC_ACT"
ACTIVE_AEX = "FAC_ACT_AEX"  # probably licensed too, see docs/decisions.md

# Only these columns are read. Phone numbers, emails and the like are never loaded.
CLINIC_COLUMNS = {
    "id": "clinic_id",
    "status": "status",
    "areaenglish": "area_name",
    "addresslinetwoenglish": "address",
    "facilitysubcategorynameenglish": "clinic_type",
    "xcoordinate": "latitude",  # the source file has these two the wrong way round
    "ycoordinate": "longitude",
    "load_timestamp": "loaded_at",
}
PLACEHOLDER_LONGITUDE = 55.150404  # one point used for many clinics that are not there
DUBAI_BOX = (54.8, 24.6, 56.3, 25.5)  # west, south, east, north

KML = "{http://www.opengis.net/kml/2.2}"
LOCAL_METRES = 32640  # UTM zone 40N, so distances come out in metres


class DataError(ValueError):
    """The input file cannot be used as it is. The message says why."""


def only_file(folder: Path, pattern: str) -> Path:
    """Find the one raw file that matches, or explain what is missing."""
    found = sorted(folder.glob(pattern))
    if len(found) != 1:
        raise DataError(f"Expected one {pattern} file in {folder}, found {len(found)}.")
    return found[0]


def clean_name(name: str) -> str:
    """Upper case, with punctuation and extra spaces removed."""
    return re.sub(r"[^A-Z0-9]+", " ", str(name).upper()).strip()


def read_table(path: Path) -> pd.DataFrame:
    """A CSV as text, with a clear message if it is empty or not in UTF-8."""
    try:
        return pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except pd.errors.EmptyDataError as problem:
        raise DataError(f"{path.name} is empty.") from problem
    except UnicodeDecodeError as problem:
        raise DataError(f"{path.name} is not saved as UTF-8 text. Save it again as CSV UTF-8.") from problem
    except pd.errors.ParserError as problem:
        raise DataError(f"{path.name} is not a readable CSV file: {problem}") from problem


def read_clinics(path: Path, statuses: tuple[str, ...] = (ACTIVE,)) -> pd.DataFrame:
    """Licensed clinics, one row per ID, keeping the most recently loaded row."""
    raw = read_table(path)
    missing = sorted(set(CLINIC_COLUMNS) - set(raw.columns))
    if missing:
        raise DataError(f"{path.name} is missing these columns: {', '.join(missing)}.")

    clinics = raw[list(CLINIC_COLUMNS)].rename(columns=CLINIC_COLUMNS)
    for column in ("clinic_id", "status"):
        clinics[column] = clinics[column].str.strip()
    if (clinics.loc[clinics["status"].isin(statuses), "clinic_id"] == "").any():
        raise DataError(f"{path.name} has active clinics with no ID.")
    # Newest row first, then status, so a clinic that was later cancelled does not count.
    clinics = clinics.sort_values(["clinic_id", "loaded_at"], kind="stable")
    clinics = clinics.drop_duplicates("clinic_id", keep="last")
    clinics = clinics[clinics["status"].isin(statuses)].reset_index(drop=True)
    if clinics.empty:
        raise DataError(f"{path.name} has no clinics with status {', '.join(statuses)}.")

    for column in ("latitude", "longitude"):
        clinics[column] = pd.to_numeric(clinics[column], errors="coerce")
    west, south, east, north = DUBAI_BOX
    clinics["good_point"] = (
        clinics["longitude"].between(west, east)
        & clinics["latitude"].between(south, north)
        & ((clinics["longitude"] - PLACEHOLDER_LONGITUDE).abs() > 1e-6)
    )
    return clinics


def _ring(boundary: ET.Element) -> list[tuple[float, float]]:
    text = boundary.find(f".//{KML}coordinates").text
    return [tuple(float(part) for part in point.split(",")[:2]) for point in text.split()]


def read_communities(path: Path) -> gpd.GeoDataFrame:
    """Community codes, names and shapes. Shapes are in metres, repaired if needed."""
    try:
        document = ET.parse(path)
    except ET.ParseError as problem:
        raise DataError(f"{path.name} is not a readable KML file: {problem}") from problem

    rows = []
    for mark in document.iter(f"{KML}Placemark"):
        fields = {f.get("name"): (f.text or "").strip() for f in mark.iter(f"{KML}SimpleData")}
        pieces = [
            Polygon(
                _ring(shape.find(f"{KML}outerBoundaryIs")),
                [_ring(hole) for hole in shape.findall(f"{KML}innerBoundaryIs")],
            )
            for shape in mark.iter(f"{KML}Polygon")
        ]
        if not pieces or "COMM_NUM" not in fields or "CNAME_E" not in fields:
            raise DataError(f"{path.name} has a community without a code, a name or a shape.")
        if not fields["COMM_NUM"].isdigit():
            raise DataError(f"{path.name} has a community code that is not a number: {fields['COMM_NUM']!r}.")
        if not clean_name(fields["CNAME_E"]):
            raise DataError(f"{path.name} has no English name for community {fields['COMM_NUM']}.")
        rows.append(
            {
                "area_id": int(fields["COMM_NUM"]),
                "name": " ".join(fields["CNAME_E"].split()),
                "geometry": pieces[0] if len(pieces) == 1 else MultiPolygon(pieces),
            }
        )
    if not rows:
        raise DataError(f"{path.name} has no communities in it.")

    communities = gpd.GeoDataFrame(rows, crs=4326)
    if communities["area_id"].duplicated().any():
        raise DataError(f"{path.name} has the same community code twice.")
    same_name = communities.loc[communities["name"].map(clean_name).duplicated(keep=False), "name"]
    if len(same_name):
        raise DataError(f"{path.name} has two communities with the same name: {', '.join(sorted(set(same_name)))}.")
    communities["was_repaired"] = ~communities.is_valid
    communities["geometry"] = communities.geometry.apply(make_valid)
    return communities.sort_values("area_id", ignore_index=True).to_crs(LOCAL_METRES)
