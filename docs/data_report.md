# Data report

**Decision: go.** 97.5% of active health facilities are placed in a community and no major district is missing.
The pass mark was 90%, but it was not set blind (see `test_plan.md`).

Every number here is counted by `python -m territory.data_report` and saved in `results/data_report.json`.

## What we have

| | Health facilities | Communities |
|---|---|---|
| File | `sheryan_facility_detail_2026-02-01_07-00-00_0001.csv` | `community_2026-11-19_11-06-00.kml` |
| From | Dubai Health Authority, through Dubai's open data site | Dubai Municipality, through Dubai's open data site |
| Date | Newest row loaded 2 February 2026 | Drawn 15 November 2026 |
| Rows | 10,287 | 224 |
| Used | 4,632 active facilities after removing 155 repeats | 186 in the study |

The health professionals file would not download, so we have **no staff numbers**. Size comes from the type of facility, with weights that are our own assumptions.

"Health facilities" means everything with a licence: clinics, pharmacies, opticians, laboratories, hospitals, home care and more.

## Nine questions about the data

1. **How many facilities, and how recent?** 4,632 with status `FAC_ACT`. Most rows were loaded between June 2025 and February 2026; 167 are older than 2025.
2. **Usable coordinates?** 3,725 of 4,632 (80%). The file is in ordinary latitude and longitude, but the two columns are swapped: `xcoordinate` holds latitude. 873 facilities sit at 90, 90 and 34 at one placeholder point. Latitude is rounded to 0.01 degrees, about 1 km.
3. **Do coordinates agree with the area name?** 90% of the 3,557 facilities we could test are within 600 metres of the community their name gives, which is about the rounding error. 113 (3%) are more than 3 km away. We trust the name.
4. **Can staff be matched?** Unknown. No staff file.
5. **Does the communities file have shapes?** Yes, all 224. One (Umm Suqeim First) crossed itself and was repaired.
6. **Is Dubai Healthcare City included?** Yes, 161 clinics. We cannot confirm that is all of them.
7. **Is any district thin?** No district with at least 2% of facilities is missing. The unplaced ones have no usable location, so we cannot say which district lost them.
8. **Duplicates, closed clinics, tests, Arabic?** 155 repeated rows removed. Closed, cancelled and expired facilities are left out. No test rows found. All Arabic names load correctly.
9. **Terms of use?** Not confirmed. The official pages could not be opened from the build machine. A search found only a **draft** Dubai Pulse licence that allows reuse with attribution. **Check the live terms before publishing.** What git holds from the two files: the number of facilities per community by type and status, and the names, centre points and boundaries of the communities, simplified to about 60 metres. The published maps are drawn from those boundaries. The raw files and the rows for single facilities are not in git.

## The biggest doubt: which facilities are active

Another 1,133 facilities have status `FAC_ACT_AEX`. We found no definition of it.
Together the two groups make 5,765, close to the "approximately 5,800" licensed facilities the authority reported for 2025.
So our main list probably misses about one licensed facility in five. We ranked the plans with them added as a side check.

## How facilities were placed

| How | Facilities |
|---|---:|
| Area name is exactly a community name | 3,374 |
| Different spelling of the same name | 440 |
| Everyday name, such as Dubai Healthcare City | 422 |
| Coordinates, where the name covers several communities | 167 |
| Older name, such as Al Qusais Second | 83 |
| Address line is exactly a community name | 32 |
| **Not placed** | **114** |

An earlier look placed about 91%. The rest of the gain comes from the file's own area IDs, which show that names like "Jumeirah First" and "Jumeira First" are one place.

**Who is missing:** 85 of the 114 have no area name at all. By type: 32 polyclinics, 22 pharmacies, 15 opticians, 11 home care providers and 34 others, including one small hospital (Aster Cedars, Jebel Ali).

## The map

- 182 communities have facilities. Four empty ones are kept to join the map, and 38 are left out.
- World Islands and Jumeira Island 2 touch nothing and have none. Hatta is cut off but has 14 facilities, so it is joined by its road.
- Four creek crossings are added by hand.

## What the type of facility cannot tell us

Two polyclinics can be very different sizes. A small specialist clinic may buy more than a large general one.
Type gives a rough order of size, not sales.
