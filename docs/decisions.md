# Decisions

Each choice the plan left open, and why. Newest at the bottom.

| # | Decision | Reason |
|---|---|---|
| 1 | Python 3.12 or newer, with exact library versions pinned | The same install gives the same results |
| 2 | "Fairer" means strictly smaller gap. Ties are reported separately | Counting ties as fairer would overstate the result |
| 3 | A move is counted after matching each new territory to the old rep it overlaps most | Swapping two names is not a change |
| 4 | Separate checking code lives in `checks/` and imports nothing from the project | A shared mistake cannot hide |
| 5 | We read the KML with Python's own XML reader | The usual map library dropped the community names and codes |
| 6 | Only status `FAC_ACT` is in the main result, as planned | 4,632 clinics. Adding `FAC_ACT_AEX` gives 5,765, close to the roughly 5,800 facilities the authority reported for 2025, so those 1,133 are probably licensed too. We could not find a definition, so they are a side check |
| 7 | Clinic names are matched to communities with a written list, `data/reference/area_aliases.csv` | Every match can be read and challenged. Fuzzy matching would hide mistakes such as Al Qusais First becoming an industrial area |
| 8 | If a clinic's area name is missing or covers several communities, use its coordinates, then its address line if that is exactly a community name. Otherwise it is unplaced | Latitude is rounded to about 1 km, so a name is usually better than a point |
| 9 | Clinic-level rows are never saved in git. Only counts per community are | We could not open the terms of use from here |
