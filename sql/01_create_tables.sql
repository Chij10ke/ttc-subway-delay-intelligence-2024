-- Rebuild the 2024 analytical database. Raw labels remain intact.
DROP VIEW IF EXISTS events_normalized;
DROP TABLE IF EXISTS delay_codes;
DROP TABLE IF EXISTS ttc_delays;

CREATE TABLE ttc_delays (
    date TEXT NOT NULL CHECK (date >= '2024-01-01' AND date <= '2024-12-31'),
    time TEXT NOT NULL,
    hour INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    day TEXT NOT NULL,
    station TEXT NOT NULL,
    code TEXT NOT NULL,
    min_delay INTEGER NOT NULL CHECK (min_delay >= 0),
    min_gap INTEGER NOT NULL CHECK (min_gap >= 0),
    bound TEXT,
    line TEXT,
    vehicle TEXT
);
CREATE TABLE delay_codes (
    code TEXT PRIMARY KEY,
    description TEXT NOT NULL
);
CREATE INDEX idx_line ON ttc_delays(line);
CREATE INDEX idx_station ON ttc_delays(station);
CREATE INDEX idx_date ON ttc_delays(date);
CREATE INDEX idx_code ON ttc_delays(code);

-- Keep ambiguous and missing line labels, but group them consistently.
CREATE VIEW events_normalized AS
SELECT *,
    CASE WHEN line IN ('YU', 'BD', 'SHP') THEN line ELSE 'OTHER' END AS line_code
FROM ttc_delays;
