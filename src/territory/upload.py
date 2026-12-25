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
    "visits": ("visits", "accounts", "clinics", "customers", "workload"),
}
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
    left_out: pd.DataFrame  # rows we could not use, with the reason
    shared: pd.DataFrame  # areas that had more than one rep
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


def read_file(name: str, content: bytes) -> pd.DataFrame:
    """A CSV or Excel file as text."""
    if not content.strip():
        raise UploadError("The file is empty.")
    try:
        if name.lower().endswith((".xlsx", ".xlsm")):
            table = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
        elif name.lower().endswith((".csv", ".txt")):
            table = pd.read_csv(
                io.BytesIO(content), dtype=str, keep_default_na=False, encoding="utf-8-sig", sep=None, engine="python"
            )
        else:
            raise UploadError("Please use a CSV or an Excel (.xlsx) file.")
    except UnicodeDecodeError as problem:
        raise UploadError("The text could not be read. In Excel, save it as 'CSV UTF-8' and try again.") from problem
    except UploadError:
        raise
    except Exception as problem:  # the readers raise many kinds of error for a broken file
        raise UploadError("This does not look like a CSV or Excel file. Open it, save it again and retry.") from problem
    table.columns = [str(column).strip() for column in table.columns]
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
    return {name: area for name, area in names.items() if name and area in study.graph}


def names_to_check(study: Study, names: pd.Series) -> pd.DataFrame:
    """Area names we don't recognise, how many rows have each, and our best suggestion if there is one."""
    known = known_names(study)
    ask = {clean_name(row.name): row for row in _everyday_names("ask").itertuples(index=False)}
    ask |= {name[3:]: row for name, row in list(ask.items()) if name.startswith("AL ")}
    rows = []
    for name, count in names[names != ""].value_counts().items():
        key = area_key(name)
        if key in known:
            continue
        close = get_close_matches(key, [*known, *ask], n=1, cutoff=0.8)
        found = ask.get(key) or (ask.get(close[0]) if close else None)
        if found:
            area, reason = int(found.area_id), found.reason
        elif close:
            area, reason = known[close[0]], "The spelling is close"
        else:
            area, reason = None, "We found nothing like it"
        rows.append({"name": name, "rows": int(count), "area": area, "reason": reason})
    return pd.DataFrame(rows, columns=["name", "rows", "area", "reason"])


def similar_reps(names: list[str]) -> list[tuple[str, str]]:
    """Pairs of rep names that may be one person spelled two ways."""
    pairs = [(a, b) for number, a in enumerate(names) for b in names[number + 1 :]]
    return [
        (a, b) for a, b in pairs
        if min(len(a), len(b)) >= 6 and SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.9
        and not any(letter.isdigit() for letter in a + b)
    ]


def _numbers(table: pd.DataFrame, column: str | None) -> pd.Series:
    if column is None:
        return pd.Series(1.0, table.index)
    text = table[column].str.replace(",", "", regex=False).str.strip()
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
    used = [column for column in columns.values() if column]
    if len(set(used)) != len(used):
        raise UploadError("The same column is chosen twice.")

    rows = pd.DataFrame(
        {
            "row": range(2, len(table) + 2),  # the row number seen in Excel
            "area": table[columns["area"]].str.strip(),
            # Our own CSV puts a ' in front of names like "=Sara" so that Excel does not run them.
            "rep": table[columns["rep"]].str.strip().str.replace(r"\s+", " ", regex=True)
            .str.replace(r"^'(?=[=+\-@])", "", regex=True),
            "value": _numbers(table, columns.get("value")),
            "visits": _numbers(table, columns.get("visits")),
        }
    )
    known = known_names(study) | {area_key(name): area for name, area in (answers or {}).items()}
    rows["area_id"] = rows["area"].map(area_key).map(known)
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
    left_out = rows[problem != ""].assign(reason=problem)[["row", "area", "rep", "reason"]]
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
    rows["value"] = rows["value"].where(rows["value"].between(0, 1e300), 0.0)
    whole = rows["value"].sum()
    if not totals["value"].sum() > 0 or not totals["visits"].sum() > 0:
        raise UploadError("Every value or every visit count is zero, so there is nothing to compare.")
    return ReadList(
        plan=plan,
        points={area: float(totals["value"].get(area, 0.0)) for area in study.graph},
        visits={area: float(totals["visits"].get(area, 0.0)) for area in study.graph},
        reps=names,
        rows=len(table),
        rows_used=len(good),
        left_out=left_out.reset_index(drop=True),
        shared=shared,
        filled=sorted(set(study.graph) - set(owners)),
        value_left_out=float(1 - good["value"].sum() / whole) if whole > 0 else 0.0,
        rep_values=rows[rows["rep"] != ""].groupby("rep")["value"].sum().to_dict(),
        area_of_row=good["area_id"].reindex(table.index),
        rep_of_row=rows["rep"],
    )
