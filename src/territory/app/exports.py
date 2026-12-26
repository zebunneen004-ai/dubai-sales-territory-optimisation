"""Downloads: a one-page memo (PDF), the moves (Excel) and a list a CRM could load (CSV)."""

import io
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

import arabic_reshaper
import openpyxl
import pandas as pd
from bidi.algorithm import get_display
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from reportlab.graphics.shapes import Drawing, Path as Shape, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepInFrame, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from territory.app.case import Case, move_table
from territory.charts import (
    MAP_EAST, MAP_NORTH, MAP_SOUTH, MAP_WEST, MAP_WIDTH, label_spots, map_shapes, shade, short_names, short_number,
)
from territory.measures import gap, territory_totals
from territory.study import Study
from territory.upload import ReadList

FONT = Path(__file__).parents[1] / "fonts" / "DejaVuSans.ttf"
MOST_ROWS_IN_MEMO = 10
COLOURS = {"low2": "#dc5c5d", "low1": "#f4b3b3", "mid": "#dedede", "high1": "#9dc8f7", "high2": "#257de0"}
TABLE_LINES = [
    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d5d5d5")), ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("VALIGN", (0, 0), (-1, -1), "TOP"),
]
RISKY_STARTS = ("=", "+", "-", "@", "\t", "\r")


@cache
def _wide_font() -> TTFont:
    font = TTFont("Wide", str(FONT))
    pdfmetrics.registerFont(font)
    return font


def _shown(text: str, spare: str) -> tuple[str, str]:
    """The letters to draw and the font. Arabic is joined up and put in reading order."""
    try:
        text.encode("cp1252")
        return text, "Helvetica"
    except UnicodeEncodeError:
        shown = get_display(arabic_reshaper.reshape(text))
        known = _wide_font().face.charToGlyph
        if any(ord(letter) not in known for letter in shown):
            return spare, "Helvetica"
        return shown, "Wide"


def printable(text: str, spare: str) -> str:
    """A name for the PDF. If no font here can draw it, the spare name is used."""
    shown, font = _shown(text, spare)
    return escape(shown) if font == "Helvetica" else f'<font name="{font}">{escape(shown)}</font>'


def _map(study: Study, case: Case, plan: dict[int, int], totals: dict[int, float], moved: set[int], width: float) -> Drawing:
    """A small map, drawn straight into the PDF."""
    scale = width / (MAP_EAST - MAP_WEST)
    drawing = Drawing(width, (MAP_NORTH - MAP_SOUTH) * scale)
    average = sum(totals.values()) / len(totals)

    def draw(shape, fill, line, thickness: float) -> None:
        path = Shape(fillColor=fill, strokeColor=line, strokeWidth=thickness, fillMode=0)
        for part in getattr(shape, "geoms", [shape]):
            if part.geom_type != "Polygon":
                continue
            for ring in (part.exterior, *part.interiors):
                for number, (x, y, *_) in enumerate(ring.coords):
                    step = path.lineTo if number else path.moveTo
                    step((x - MAP_WEST) * scale, (y - MAP_SOUTH) * scale)
                path.closePath()
        drawing.add(path)

    shapes = map_shapes(study).assign(rep=lambda t: t["area_id"].map(plan))
    for row in shapes.itertuples():
        draw(row.geometry, colors.HexColor(COLOURS[shade(totals[row.rep], average)]), colors.white, 0.3)
    for _, group in shapes.groupby("rep"):
        draw(group.geometry.buffer(40).union_all().buffer(-40), None, colors.HexColor("#191919"), 0.8)
    for row in shapes[shapes["area_id"].isin(moved)].itertuples():
        draw(row.geometry, None, colors.HexColor("#191919"), 1.8)

    names = [_shown(name, str(number + 1)) for number, name in enumerate(short_names(case.reps))]
    texts = {rep: f"{names[rep][0]} {short_number(totals[rep])}" for rep in totals}
    small = width / MAP_WIDTH
    for rep, (x, y, half) in label_spots(shapes, case.clinics, texts).items():
        x, y = x * small, drawing.height - y * small
        half, tall = half * small * 1.15, 12.5 * small
        drawing.add(Rect(x - half, y - tall, 2 * half, 2 * tall, rx=tall, ry=tall, fillColor=colors.white,
                         strokeColor=colors.HexColor("#191919"), strokeWidth=0.6))
        drawing.add(String(x, y - 2.8, texts[rep], fontName=names[rep][1], fontSize=7.5, textAnchor="middle"))
    return drawing


def _rep_lines(case: Case, after: dict[int, int], names: list[str], small, right, width: float) -> Table:
    """What changes for each rep. Reps with no change are left out."""
    things, decimals = case.things.capitalize(), potential_decimals(case)
    heads = ["Rep", "Potential now", "Potential after", f"{things} now", f"{things} after"]
    rows = [[Paragraph(f"<b>{head}</b>", right if number else small) for number, head in enumerate(heads)]]
    for name, (_, *values) in zip(names, rep_table(case, after).itertuples(index=False)):
        shown = [f"{v:,.{decimals if number < 2 else 0}f}" for number, v in enumerate(values)]
        if shown[0] != shown[1] or shown[2] != shown[3]:  # as printed, so the last digit of a float is no change
            rows.append([Paragraph(name, small), *(Paragraph(v, right) for v in shown)])
    return Table(rows, colWidths=[width * s for s in (0.28, 0.18, 0.18, 0.18, 0.18)], style=TableStyle(TABLE_LINES))


def memo_pdf(study: Study, case: Case, after: dict[int, int], title: str, before_moves: Sequence[str],
             after_moves: Sequence[str], made_on: str) -> bytes:
    """One page: the headline, two maps, the moves, and what the reader should know."""
    ink, soft = colors.HexColor("#191919"), colors.HexColor("#5f5f5f")
    text = ParagraphStyle("text", fontName="Helvetica", fontSize=9.5, leading=13, textColor=ink, spaceAfter=3)
    small = ParagraphStyle("small", parent=text, fontSize=8.5, leading=11.5)
    note = ParagraphStyle("note", parent=small, textColor=soft)
    head = ParagraphStyle("head", parent=text, fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=5)
    right = ParagraphStyle("right", parent=small, alignment=2)
    width = A4[0] - 36 * mm - 12  # reportlab adds 6 points on each side itself
    names = [printable(name, spare=f"Rep {number + 1}") for number, name in enumerate(case.reps)]

    def with_names(line: str) -> str:
        """Lines are plain text with {0}, {1} and so on where a rep's name goes."""
        return escape(line).format(*names)

    moves = move_table(study, case, after)
    maps = [("<b>Now</b>", case.drawn_plan, case.totals, set())]
    if len(moves):
        moved = {area for area, *_ in case.changes(after)}
        maps.append(("<b>After</b> (thick outline: changes)", after, territory_totals(after, case.points), moved))
    story = [
        Paragraph(("Sales territories memo, " + made_on + ". ") + (
            "Real Dubai health facilities. Fictional company. Estimated potential, in points."
            if case.is_example else "Made from your own list."), note),
        Paragraph(with_names(title), head),
        *(Paragraph(with_names(line), text) for line in before_moves),
        Spacer(1, 3 * mm),
        Table(
            [[Paragraph(words, small) for words, *_ in maps],
             [_map(study, case, plan, totals, moved, width / 2 - 4 * mm) for _, plan, totals, moved in maps]],
            colWidths=[width / 2] * len(maps), hAlign="LEFT", style=TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0)]),
        ),
        Paragraph("Blue: more potential than average. Red: less. Grey: about average.", note),
        Spacer(1, 2 * mm),
    ]
    if len(moves):
        heads = {"Area": small, "From": small, "To": small, "Potential": right, case.things.capitalize(): right, "When": small}
        rows = [[Paragraph(f"<b>{h}</b>", style) for h, style in heads.items()]]
        decimals = potential_decimals(case)
        for area, giver, taker, potential, count, when, _ in moves.head(MOST_ROWS_IN_MEMO).itertuples(index=False):
            old, new = case.reps.index(giver), case.reps.index(taker)
            rows.append([
                Paragraph(escape(area), small), Paragraph(names[old], small), Paragraph(names[new], small),
                Paragraph(f"{potential:,.{decimals}f}", right), Paragraph(f"{count:,.0f}", right),
                Paragraph(escape(when), small),
            ])
        shares = (0.25, 0.14, 0.14, 0.12, 0.11, 0.24)
        story.append(Table(rows, colWidths=[width * s for s in shares],
                           style=TableStyle([*TABLE_LINES, ("LEFTPADDING", (5, 0), (5, -1), 10)])))
        if len(moves) > MOST_ROWS_IN_MEMO:
            story.append(Paragraph(f"And {len(moves) - MOST_ROWS_IN_MEMO} more, in the Excel file.", note))
        story.append(Spacer(1, 3 * mm))
        story.append(_rep_lines(case, after, names, small, right, width))
    story.append(Spacer(1, 3 * mm))
    story += [Paragraph(with_names(line), text) for line in after_moves]

    file = io.BytesIO()
    page = SimpleDocTemplate(file, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=13 * mm,
                             bottomMargin=13 * mm, title="Sales territories memo", author="")
    height = A4[1] - 26 * mm - 12  # 12 points of padding that reportlab adds itself
    page.build([KeepInFrame(width, height, story, mode="shrink")])
    return file.getvalue()


def _write_sheet(book: openpyxl.Workbook, name: str, table: pd.DataFrame, formats: dict[str, str]) -> None:
    sheet = book.create_sheet(name)
    sheet.append(list(table.columns))
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for values in table.itertuples(index=False):
        sheet.append([None if isinstance(v, float) and pd.isna(v) else v for v in values])
    for number, column in enumerate(table.columns, start=1):
        letter = get_column_letter(number)
        for cell in sheet[letter][1:]:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # text stays text, even if it starts with "="
            elif column in formats:
                cell.number_format = formats[column]
            cell.alignment = Alignment(vertical="top", wrap_text=column == "Notes")
        longest = max([len(str(column)), *(len(str(v)) for v in table[column])])
        sheet.column_dimensions[letter].width = min(max(longest + 2, 9), 60)
    sheet.freeze_panes = "A2"


def potential_decimals(case: Case) -> int:
    """Points need a decimal. Money in the thousands does not."""
    return 0 if max(case.points.values()) >= 1000 else 1


def rep_table(case: Case, after: dict[int, int]) -> pd.DataFrame:
    """Each rep now and after the moves."""
    before_points, after_points = case.totals, territory_totals(after, case.points)
    before_work, after_work = case.work, territory_totals(after, case.clinics)
    return pd.DataFrame(
        {
            "Rep": case.reps,
            "Potential now": [before_points[r] for r in range(len(case.reps))],
            "Potential after": [after_points.get(r, 0.0) for r in range(len(case.reps))],
            f"{case.things.capitalize()} now": [before_work[r] for r in range(len(case.reps))],
            f"{case.things.capitalize()} after": [after_work.get(r, 0.0) for r in range(len(case.reps))],
        }
    )


def moves_excel(study: Study, case: Case, after: dict[int, int], notes: Sequence[str],
                uploaded: tuple[pd.DataFrame, ReadList] | None = None) -> bytes:
    """The moves, each rep before and after, the gap, what the numbers mean, and each customer that changes rep."""
    book = openpyxl.Workbook()
    book.remove(book.active)
    _write_sheet(book, "Moves", move_table(study, case, after), {"Potential": "#,##0.0", case.things.capitalize(): "#,##0"})
    points = {f"{what} {when}": style for when in ("now", "after")
              for what, style in (("Potential", "#,##0.0"), (case.things.capitalize(), "#,##0"))}
    _write_sheet(book, "Reps", rep_table(case, after), points)
    gaps = [gap(case.totals.values()), gap(territory_totals(after, case.points).values())]
    _write_sheet(book, "Gap", pd.DataFrame({"": ["Now", "After"], "Gap": gaps}), {"Gap": "0.0%"})
    _write_sheet(book, "Read me", pd.DataFrame({"Notes": [n.format(*case.reps) for n in notes]}), {})
    if uploaded:
        table, found, new_rep = _new_reps(case, after, uploaded)
        changed = table[new_rep][found.area_of_row.notna() & (table[new_rep] != found.rep_of_row)]
        _write_sheet(book, case.things.capitalize(), table.loc[changed.index], {})
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def safe_text(value):
    """Stops Excel from running text such as =HYPERLINK(...) as a formula. Numbers are left alone."""
    if not isinstance(value, str) or not value.startswith(RISKY_STARTS):
        return value
    try:
        float(value.replace(",", ""))
        return value
    except ValueError:
        return f"'{value}"


def _new_reps(case: Case, after: dict[int, int], uploaded: tuple[pd.DataFrame, ReadList]) -> tuple[pd.DataFrame, ReadList, str]:
    """The manager's own rows with one more column: the new rep. Rows we could not use keep their rep."""
    table, found = uploaded[0].copy(), uploaded[1]
    heading = "New rep"
    while heading in table.columns:
        heading += " (2)"
    rep = found.area_of_row.map(lambda area: case.reps[after[int(area)]], na_action="ignore")
    table[heading] = rep.where(rep.notna(), found.rep_of_row)
    return table, found, heading


def crm_csv(study: Study, case: Case, after: dict[int, int], uploaded: tuple[pd.DataFrame, ReadList] | None) -> bytes:
    """For an uploaded list: the same rows with a "New rep" column. For the example: one row per area."""
    if uploaded is None:
        table = pd.DataFrame(
            {
                "Community": [study.graph.nodes[area]["name"] for area in sorted(after)],
                "Community code": sorted(after),
                "Previous rep": [case.reps[case.plan[area]] for area in sorted(after)],
                "New rep": [case.reps[after[area]] for area in sorted(after)],
                "Potential": [round(case.points[area], 6) for area in sorted(after)],
                "Health facilities": [case.clinics[area] for area in sorted(after)],
            }
        )
    else:
        table = _new_reps(case, after, uploaded)[0]
    table = table.map(safe_text).rename(columns=safe_text)
    return table.to_csv(index=False, lineterminator="\r\n").encode("utf-8-sig")
