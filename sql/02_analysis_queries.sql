-- Execute against data/processed/ttc.db after building summaries.
-- Each named query is also exported by src/build_summary_tables.py.

-- name: kpis
-- Q0: How much delay was logged, and why do we report two averages?
SELECT COUNT(*) AS events, SUM(min_delay) AS delay_minutes,
       ROUND(AVG(min_delay), 2) AS avg_all,
       ROUND(AVG(CASE WHEN min_delay > 0 THEN min_delay END), 2) AS avg_positive,
       SUM(CASE WHEN min_delay = 0 THEN 1 ELSE 0 END) AS zero_events,
       ROUND(100.0 * SUM(CASE WHEN min_delay = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS zero_share
FROM ttc_delays;

-- name: by_line
-- Q1: Which lines account for the most total delay minutes?
WITH line_totals AS (
    SELECT line_code, COUNT(*) AS events, SUM(min_delay) AS delay_minutes,
           ROUND(AVG(min_delay), 2) AS avg_minutes_per_event
    FROM events_normalized
    GROUP BY line_code
)
SELECT line_code,
       CASE line_code WHEN 'YU' THEN 'Line 1 (YU)' WHEN 'BD' THEN 'Line 2 (BD)'
            WHEN 'SHP' THEN 'Line 4 (SHP)' ELSE 'Other / unclassified' END AS line,
       events, delay_minutes, avg_minutes_per_event,
       ROUND(100.0 * delay_minutes / SUM(delay_minutes) OVER (), 1) AS share_of_minutes_pct
FROM line_totals
ORDER BY delay_minutes DESC, line_code;

-- name: top10_stations
-- Q2: What are the highest-delay station/line combinations?
WITH stations AS (
    SELECT station, line_code, COUNT(*) AS events, SUM(min_delay) AS delay_minutes,
           ROUND(AVG(min_delay), 2) AS avg_minutes_per_event
    FROM events_normalized
    GROUP BY station, line_code
)
SELECT station, line_code,
       CASE line_code WHEN 'YU' THEN 'Line 1 (YU)' WHEN 'BD' THEN 'Line 2 (BD)'
            WHEN 'SHP' THEN 'Line 4 (SHP)' ELSE 'Other / unclassified' END AS line,
       events, delay_minutes, avg_minutes_per_event,
       RANK() OVER (ORDER BY delay_minutes DESC) AS delay_rank
FROM stations
ORDER BY delay_minutes DESC, station, line_code
LIMIT 10;

-- name: by_hour
-- Q3: At which hours do delays accumulate?
SELECT hour, COUNT(*) AS events, SUM(min_delay) AS delay_minutes,
       ROUND(AVG(min_delay), 2) AS avg_minutes_per_event
FROM ttc_delays
GROUP BY hour
ORDER BY hour;

-- name: by_day
-- Q4: Which weekdays account for most delay minutes?
SELECT day, COUNT(*) AS events, SUM(min_delay) AS delay_minutes,
       ROUND(AVG(min_delay), 2) AS avg_minutes_per_event
FROM ttc_delays
GROUP BY day
ORDER BY CASE day WHEN 'MONDAY' THEN 1 WHEN 'TUESDAY' THEN 2
                  WHEN 'WEDNESDAY' THEN 3 WHEN 'THURSDAY' THEN 4
                  WHEN 'FRIDAY' THEN 5 WHEN 'SATURDAY' THEN 6 ELSE 7 END;

-- name: all_causes
-- Q5: What is each cause's total impact versus average severity?
-- LEFT JOIN preserves events even if a lookup code has no description.
WITH cause_totals AS (
    SELECT e.code, COALESCE(c.description, e.code) AS cause,
           COUNT(*) AS events, SUM(e.min_delay) AS delay_minutes,
           AVG(e.min_delay) AS exact_avg
    FROM ttc_delays AS e
    LEFT JOIN delay_codes AS c ON e.code = c.code
    GROUP BY e.code, c.description
)
SELECT code, cause, events, delay_minutes,
       ROUND(100.0 * delay_minutes / SUM(delay_minutes) OVER (), 1) AS share_of_minutes_pct,
       ROUND(exact_avg, 2) AS avg_minutes_per_event,
       RANK() OVER (ORDER BY delay_minutes DESC) AS total_rank,
       RANK() OVER (ORDER BY exact_avg DESC) AS severity_rank
FROM cause_totals
ORDER BY delay_minutes DESC, code;

-- name: by_month
-- Q6: How does total impact change month by month?
SELECT strftime('%Y-%m', date) AS month, COUNT(*) AS events,
       SUM(min_delay) AS delay_minutes,
       ROUND(AVG(min_delay), 2) AS avg_minutes_per_event
FROM ttc_delays
GROUP BY month
ORDER BY month;
