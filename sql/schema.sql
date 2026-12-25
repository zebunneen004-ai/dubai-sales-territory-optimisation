-- One row per community.
CREATE TABLE areas (
    area_id   INTEGER PRIMARY KEY,
    name      VARCHAR NOT NULL,
    sector    INTEGER NOT NULL,   -- first digit of the community code
    district  INTEGER NOT NULL,   -- first two digits
    x         DOUBLE NOT NULL,    -- a point inside the community, in metres
    y         DOUBLE NOT NULL,
    in_study  BOOLEAN NOT NULL,
    note      VARCHAR             -- why an empty community was kept or left out
);

-- One row per pair of neighbouring communities.
CREATE TABLE area_links (
    area_a  INTEGER NOT NULL REFERENCES areas (area_id),
    area_b  INTEGER NOT NULL REFERENCES areas (area_id),
    km      DOUBLE NOT NULL,
    reason  VARCHAR NOT NULL,
    PRIMARY KEY (area_a, area_b),
    CHECK (area_a < area_b)
);

-- One row per licensed clinic. area_id is empty if we could not place it.
-- The main result uses status FAC_ACT only. FAC_ACT_AEX is a side check.
CREATE TABLE clinics (
    clinic_id    VARCHAR PRIMARY KEY,
    status       VARCHAR NOT NULL,
    area_id      INTEGER REFERENCES areas (area_id),
    category     VARCHAR NOT NULL,
    size_group   VARCHAR NOT NULL,
    size_weight  DOUBLE NOT NULL,  -- an assumption, see data/reference/weights.csv
    x            DOUBLE,           -- metres, empty if the source has no usable point
    y            DOUBLE,
    staff_count  INTEGER,          -- empty: the staff file would not download
    placed_by    VARCHAR NOT NULL
);

-- One row per fictional rep, for each team size.
CREATE TABLE reps (
    rep_id        VARCHAR PRIMARY KEY,  -- for example 6-A
    label         VARCHAR NOT NULL,
    team_size     INTEGER NOT NULL,
    home_area_id  INTEGER NOT NULL REFERENCES areas (area_id)
);

-- One row per area in a plan. This is what lets one map hold many plans.
CREATE TABLE assignments (
    plan_id  VARCHAR NOT NULL,
    area_id  INTEGER NOT NULL REFERENCES areas (area_id),
    rep_id   VARCHAR NOT NULL REFERENCES reps (rep_id)
);

-- What almost every query needs: active clinics only.
CREATE VIEW active_clinics AS
SELECT * FROM clinics WHERE status = 'FAC_ACT';
