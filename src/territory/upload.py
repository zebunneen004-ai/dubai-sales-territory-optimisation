"""Read a manager's own list, say exactly what was read, and never guess in silence."""

import io
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher, get_close_matches

import networkx as nx
import pandas as pd

from territory.load import clean_name
from territory.paths import REFERENCE
from territory.study import Study

# Words we look for in a heading, best match first.
HINTS = {
    "area": ("community", "area", "district", "location", "neighbourhood", "zone"),
    "rep": ("new rep", "rep", "sales rep", "representative", "owner", "salesperson", "salesman", "account manager",
            "manager", "executive", "agent", "seller", "assigned"),
    "value": ("potential", "value", "revenue", "sales", "turnover", "points", "amount", "spend"),
    "visits": ("visits", "accounts", "clinics", "facilities", "customers", "workload"),
}
NUMBERS = dict(zip("12345678", "FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH".split()))
SAME_WORDS = {"INDUSTRIAL": "IND", "QUOZ": "QOUZ", "NAD": "NADD", "UM": "UMM", "SHEBA": "SHIBA", "MUHAISANAH": "MUHAISNAH", "JUMEIRAH": "JUMEIRA", "AREA": "", "AL": ""}
THOUSANDS = r"^-?(\d{1,3}(,\d{2,3})*,\d{3}|\d+)?(\.\d+)?$"  # 1,200 and 12,34,500 are fine. 1,5 is not
BAD_LETTERS = r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]"  # Excel and PDF files cannot hold these
MONEY = r"^\s*(?:[A-Za-z]{2,3}\.?|[$€£]|د\.إ\.?)?\s*(-?[\d,.]*\d)\s*(?:[A-Za-z]{3}|د\.إ\.?)?\s*$"
MOST_REPS = 20
MOST_ROWS = 200_000


class UploadError(ValueError):
    """The file cannot be used as it is. The message says what to change."""


@dataclass
class ReadList:
    """A list we could use, and everything we noticed on the way."""

    plan: dict[int, int]
    points: dict[int, float]
    visits: dict[int, float]
    reps: list[str]
    rows: int
    rows_used: int
    held: dict[tuple[int, str], tuple[float, float]]  # value and visits of each rep in each area, as in the file
    left_out: pd.DataFrame  # rows we could not use, with the reason
    shared: pd.DataFrame  # areas that had more than one rep
    amounts_unread: int = 0  # rows left out because their value could not be read
    value_left_out: float = 0.0  # share of the file's value that sits in rows we could not use
    rep_values: dict[str, float] = field(default_factory=dict)  # each rep's value in the file, before any change
    filled: list[int] = field(default_factory=list)  # areas with no rows, given to a neighbour
    area_of_row: pd.Series | None = None  # the area of each row in the file, empty if left out
    rep_of_row: pd.Series | None = None  # the rep written in each row


def area_key(name: str) -> str:
    """The same key for every way of typing a name, in English or Arabic."""
    english = clean_name(name)
    if english:
        return english
    plain = re.sub("[\u064b-\u0652\u0640]", "", " ".join(name.split()))  # vowel marks and stretched letters
    return plain.translate(str.maketrans("أإآةى", "اااهي"))


def loose_key(name: str) -> str:
    """"Al Quoz Industrial Area 3" and "Al Qouz Ind. Third" get the same key."""
    words = [SAME_WORDS.get(word, NUMBERS.get(word, word)) for word in area_key(name).split()]
    return " ".join(word for word in words if word)


def read_file(name: str, content: bytes) -> pd.DataFrame:
    """A CSV or Excel file as text."""
    if not content.strip():
        raise UploadError("The file is empty.")
    try:
        if name.lower().endswith((".xlsx", ".xlsm")):
            sheets = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False, header=None, sheet_name=None)
            table = next((sheet for sheet in sheets.values() if not sheet.empty), pd.DataFrame())
        elif name.lower().endswith((".csv", ".txt")):
            table = pd.read_csv(
                io.BytesIO(content), dtype=str, keep_default_na=False, encoding="utf-8-sig", sep=None, engine="python",
                header=None, skip_blank_lines=False,
            )
            sheets = {"": table}
        else:
            raise UploadError("Please use a CSV or an Excel (.xlsx) file.")
    except UnicodeDecodeError as problem:
        raise UploadError("The text could not be read. In Excel, save it as 'CSV UTF-8' and try again.") from problem
    except UploadError:
        raise
    except Exception as problem:  # the readers raise many kinds of error for a broken file
        raise UploadError("This does not look like a CSV or Excel file. Open it, save it again and retry.") from problem
    # Rows keep their place in the file, so the row numbers we quote are the ones seen in Excel.
    table = table.fillna("").replace(BAD_LETTERS, "", regex=True)
    table = table[(table != "").any(axis=1)]
    if len(table):
        table = table.iloc[1:].set_axis([str(heading).strip() for heading in table.iloc[0]], axis=1)
    table.attrs["sheets"] = len(sheets)
    if table.empty:
        raise UploadError("The file has headings but no rows.")
    if len(table) > MOST_ROWS:
        raise UploadError(f"The file has {len(table):,} rows. The most this can read is {MOST_ROWS:,}.")
    if len(set(table.columns)) != len(table.columns):
        raise UploadError("Two columns have the same heading. Rename one of them.")
    return table


def guess_columns(table: pd.DataFrame) -> dict[str, str | None]:
    """Our best guess at which column is which. The manager can change it."""
    guesses: dict[str, str | None] = {}
    for meaning, words in HINTS.items():
        free = [column for column in table.columns if column not in guesses.values()]
        exact = [c for word in words for c in free if clean_name(c) == clean_name(word)]
        if meaning in ("value", "visits"):  # a column of names is never an amount
            free = [column for column in free if _numbers(table, column).notna().mean() >= 0.5]
        else:  # and an amount is never a name
            free = [column for column in free if _numbers(table, column).notna().mean() < 0.5]
        partial = [c for word in words for c in free if f" {clean_name(word)} " in f" {clean_name(c)} "]
        guesses[meaning] = next(iter(exact + partial), None)
    return guesses


def _everyday_names(kind: str) -> pd.DataFrame:
    table = pd.read_csv(REFERENCE / "upload_names.csv")
    return table[table["kind"] == kind]


def shown_names(study: Study) -> dict[int, str]:
    """Names for the screen. Where people use another name, it follows the official one."""
    known_as = _everyday_names("sure").query("shown == 'yes'").groupby("area_id")["name"].agg(" and ".join)
    return {area: f"{name} ({known_as[area]})" if area in known_as else name for area, name in study.names.items()}


def known_names(study: Study) -> dict[str, int]:
    """Every spelling of an area we accept without asking, including its code."""
    aliases = pd.read_csv(REFERENCE / "area_aliases.csv")
    names = {clean_name(name): int(area) for name, area in zip(aliases["name_in_clinic_file"], aliases["area_id"])}
    short = _everyday_names("sure")
    names |= {clean_name(name): int(area) for name, area in zip(short["name"], short["area_id"])}
    names |= {clean_name(name): area for area, name in study.graph.nodes(data="name")}
    arabic = pd.read_csv(REFERENCE / "arabic_names.csv")
    names |= {area_key(name): int(area) for area, name in zip(arabic["area_id"], arabic["name"])}
    names |= {str(area): area for area in study.graph}
    must_ask = {clean_name(name) for name in _everyday_names("ask")["name"]}
    for name, area in list(names.items()):  # "Karama" is Al Karama
        if name.startswith("AL ") and name[3:] not in names and name[3:] not in must_ask:
            names[name[3:]] = area
    loose: dict[str, set[int]] = {}
    for name, area in names.items():
        if not name.isdigit():
            loose.setdefault(loose_key(name), set()).add(area)
    names |= {f"~{key}": areas.pop() for key, areas in loose.items() if key and len(areas) == 1}
    return {name: area for name, area in names.items() if name and area in study.graph}


def find_area(name: str, known: dict[str, int], asked: set[str]) -> int | None:
    """The area for a name, if there is no doubt about it."""
    key = area_key(name)
    if key in known:
        return known[key]
    return None if key in asked or key.isdigit() else known.get(f"~{loose_key(name)}")


def _names_to_ask() -> dict[str, tuple[int, str]]:
    """Everyday names we recognise but never use without asking: our suggestion and why we ask."""
    ask = {clean_name(row.name): (int(row.area_id), row.reason) for row in _everyday_names("ask").itertuples(index=False)}
    return ask | {name[3:]: found for name, found in ask.items() if name.startswith("AL ")}


def names_to_check(study: Study, names: pd.Series) -> pd.DataFrame:
    """Area names we don't recognise, how many rows have each, and our best suggestion if there is one."""
    known = known_names(study)
    ask = _names_to_ask()
    spelled = {loose_key(key.lstrip("~")): area for key, area in known.items() if not key.isdigit()}
    loose_ask = {loose_key(name): found for name, found in ask.items()}
    rows = []
    for name, count in names[names != ""].value_counts().items():
        if find_area(name, known, set(ask)) is not None:
            continue
        key = area_key(name)
        parts = [a for a in study.graph if f"{loose_key(study.graph.nodes[a]['name'])} ".startswith(f"{loose_key(name)} ")]
        close = get_close_matches(loose_key(name), [*spelled, *loose_ask], n=1, cutoff=0.8)
        found = ask.get(key) or (loose_ask.get(close[0]) if close else None)
        if key not in ask and loose_key(name) and parts:
            area, reason = max(parts, key=study.clinics.get), (
                f"There are {len(parts)} areas with this name. This one has the most health facilities" if len(parts) > 1
                else "The only area whose name starts like this")
        elif found:
            area, reason = found
        elif close:
            area, reason = spelled[close[0]], "The spelling is close"
        else:
            area, reason = None, "We found nothing like it"
        rows.append({"name": name, "rows": int(count), "area": area, "reason": reason})
    return pd.DataFrame(rows, columns=["name", "rows", "area", "reason"])


def similar_reps(names: list[str]) -> list[tuple[str, str]]:
    """Pairs of rep names that may be one person spelled two ways."""
    pairs = [(a, b) for number, a in enumerate(names) for b in names[number + 1 :]]
    return [
        (a, b) for a, b in pairs
        if a.lower() == b.lower() or min(len(a), len(b)) >= 6 and SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.9
        and not any(letter.isdigit() for letter in a + b)
    ]


def check_commas(table: pd.DataFrame, column: str | None) -> None:
    """1,5 could be 1.5 or 15. We stop instead of choosing."""
    if column is None:
        return
    amounts = table[column].str.extract(MONEY)[0].dropna()
    odd = amounts[amounts.str.contains(",") & ~amounts.str.match(THOUSANDS)]
    if len(odd):
        raise UploadError(f"“{column}” has numbers such as {odd.iloc[0]}, and we can't tell if the comma is a decimal. "
                          "Write 1.5 with a point and 1,500 with or without a comma, then try again.")


def _numbers(table: pd.DataFrame, column: str | None) -> pd.Series:
    if column is None:
        return pd.Series(1.0, table.index)
    text = table[column].str.extract(MONEY)[0]  # "AED 1,200" is 1200
    text = text.where(text.str.match(THOUSANDS, na=False)).str.replace(",", "", regex=False)
    return pd.to_numeric(text, errors="coerce")


def _empty(table: pd.DataFrame, column: str | None) -> pd.Series:
    return pd.Series(False, table.index) if column is None else table[column].str.strip() == ""


def read_list(
    study: Study, table: pd.DataFrame, columns: dict[str, str | None], answers: dict[str, int] | None = None
) -> ReadList:
    """Turn the table into a plan. Without a value or visits column, each row counts as one.

    answers are areas the manager chose for names we did not recognise.
    """
    for meaning in ("area", "rep"):
        if columns.get(meaning) not in table.columns:
            raise UploadError(f"Choose the column that holds the {meaning}.")
    check_commas(table, columns.get("value"))
    check_commas(table, columns.get("visits"))
    used = [column for column in columns.values() if column]
    if len(set(used)) != len(used):
        raise UploadError("The same column is chosen twice.")

    rows = pd.DataFrame(
        {
            "row": table.index + 1,  # the row number seen in Excel
            "area": table[columns["area"]].str.strip(),
            # Our own CSV puts a ' in front of names like "=Sara" so that Excel does not run them.
            "rep": table[columns["rep"]].str.strip().str.replace(r"\s+", " ", regex=True)
            .str.replace(r"^'(?=[=+\-@])", "", regex=True),
            "value": _numbers(table, columns.get("value")),
            "visits": _numbers(table, columns.get("visits")),
        }
    )
    known = known_names(study) | {area_key(name): area for name, area in (answers or {}).items()}
    asked = set(_names_to_ask())
    found = {name: find_area(name, known, asked) for name in rows["area"].unique()}
    rows["area_id"] = rows["area"].map(found).astype(float)
    problem = pd.Series("", rows.index)
    for wrong, reason in (
        (~(rows["visits"] >= 0) | (rows["visits"] == float("inf")), "visits is not a number of zero or more"),
        (~(rows["value"] >= 0) | (rows["value"] == float("inf")), "value is not a number of zero or more"),
        (_empty(table, columns.get("visits")), "visits is empty"),
        (_empty(table, columns.get("value")), "value is empty"),
        (rows["area_id"].isna(), "area not recognised"),
        (rows["rep"] == "", "no rep"),
        (rows["area"] == "", "no area"),
    ):
        problem[wrong] = reason
    good = rows[problem == ""].astype({"area_id": int})
    left_out = rows.assign(reason=problem)[problem != ""][["row", "area", "rep", "reason"]]
    if good.empty:
        raise UploadError("No row could be used. Check that the right columns are chosen and the areas are in Dubai.")

    # One rep per area: the one with the most value there, then the most visits, then by name.
    split = good.groupby(["area_id", "rep"], as_index=False)[["value", "visits"]].sum()
    split = split.sort_values(["area_id", "value", "visits", "rep"], ascending=[True, False, False, True])
    owner = split.drop_duplicates("area_id").set_index("area_id")["rep"]
    several = split[split["area_id"].duplicated(keep=False)]
    shared = pd.DataFrame(
        [
            {"area": study.names[area], "given to": group["rep"].iloc[0], "also had": ", ".join(group["rep"].iloc[1:])}
            for area, group in several.groupby("area_id")
        ],
        columns=["area", "given to", "also had"],
    )
    names = sorted(owner.unique())
    if len(names) < 2:
        raise UploadError("Only one rep has an area. There must be at least two to compare.")
    if len(names) > MOST_REPS:
        raise UploadError(f"There are {len(names)} reps. The most this can handle is {MOST_REPS}. Is the right column chosen?")

    number = {name: position for position, name in enumerate(names)}
    owners = {int(area): number[name] for area, name in owner.items()}
    _, paths = nx.multi_source_dijkstra(study.graph, set(owners), weight="km")
    plan = {area: owners[paths[area][0]] for area in study.graph}
    totals = good.groupby("area_id")[["value", "visits"]].sum()
    unread = int((rows["value"].isna() & (problem != "") & (rows["area"] != "")).sum())
    rows["value"] = rows["value"].where(rows["value"].between(0, 1e300), 0.0)
    whole = rows["value"].sum()
    if not totals["value"].sum() > 0 or not totals["visits"].sum() > 0:
        raise UploadError("Every value or every visit count is zero, so there is nothing to compare.")
    return ReadList(
        plan=plan,
        points={area: float(totals["value"].get(area, 0.0)) for area in study.graph},
        visits={area: float(totals["visits"].get(area, 0.0)) for area in study.graph},
        reps=names,
        held={(int(r.area_id), r.rep): (float(r.value), float(r.visits)) for r in split.itertuples()},
        rows=len(table),
        rows_used=len(good),
        left_out=left_out.reset_index(drop=True),
        shared=shared,
        filled=sorted(set(study.graph) - set(owners)),
        amounts_unread=unread,
        value_left_out=float(1 - good["value"].sum() / whole) if whole > 0 else 0.0,
        rep_values=rows[rows["rep"] != ""].groupby("rep")["value"].sum().to_dict(),
        area_of_row=good["area_id"].reindex(table.index),
        rep_of_row=rows["rep"],
    )
