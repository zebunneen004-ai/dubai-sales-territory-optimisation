"""Small made-up input files, in the same layout as the real ones."""

from pathlib import Path

import pandas as pd
import pytest

HEADER = [
    "id",
    "status",
    "areaenglish",
    "addresslinetwoenglish",
    "facilitysubcategorynameenglish",
    "facilitynamearabic",
    "xcoordinate",
    "ycoordinate",
    "load_timestamp",
]


def clinic(number: int, area: str, **changes) -> dict:
    """One clinic row. Coordinates default to the source's 'unknown' marker."""
    row = {
        "id": f"{number:04}",
        "status": "FAC_ACT",
        "areaenglish": area,
        "addresslinetwoenglish": "",
        "facilitysubcategorynameenglish": "General Clinic",
        "facilitynamearabic": "عيادة",
        "xcoordinate": "90.00",
        "ycoordinate": "90.000000000000",
        "load_timestamp": "2026-01-01T00:00:00.000Z",
    }
    return {**row, **changes}


def write_clinics(path: Path, rows: list[dict]) -> Path:
    pd.DataFrame(rows, columns=HEADER).to_csv(path, index=False, encoding="utf-8-sig")
    return path


def write_communities(
    path: Path, squares: list[tuple[int, str, float, float]], width: float = 0.01
) -> Path:
    """Each community is a square given by its lower left corner. Width is in degrees."""
    marks = ""
    for code, name, west, south in squares:
        east, north = west + width, south + width
        ring = " ".join(
            f"{x},{y},0.0"
            for x, y in [(west, south), (east, south), (east, north), (west, north), (west, south)]
        )
        marks += (
            f'<Placemark><ExtendedData><SchemaData><SimpleData name="CNAME_E">{name}</SimpleData>'
            f'<SimpleData name="CNAME_A">منطقة</SimpleData>'
            f'<SimpleData name="COMM_NUM">{code}</SimpleData></SchemaData></ExtendedData><Polygon>'
            f"<outerBoundaryIs><LinearRing><coordinates>{ring}</coordinates></LinearRing>"
            "</outerBoundaryIs></Polygon></Placemark>"
        )
    path.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2">'
        f"<Document>{marks}</Document></kml>",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def squares() -> list[tuple[int, str, float, float]]:
    """Three squares in a row, one that touches only at a corner, and one far away."""
    return [
        (311, "WEST  END", 55.20, 25.20),
        (312, "MIDDLE", 55.21, 25.20),
        (313, "EAST END", 55.22, 25.20),
        (314, "CORNER", 55.23, 25.21),
        (891, "FAR AWAY", 55.90, 24.80),
    ]
