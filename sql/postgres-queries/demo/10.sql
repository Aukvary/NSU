-- 1.1
DROP VIEW IF EXISTS v_airports;

CREATE VIEW v_airports AS
SELECT
    airport_code,
    timezone,
    coordinates[0] AS latitude,
    coordinates[1] AS longitude
FROM
    airports_data;

SELECT
    airport_code,
    timezone,
    latitude,
    longitude
FROM
    v_airports
WHERE
    timezone LIKE 'Asia/%'
ORDER BY
    latitude DESC
LIMIT 5;

SELECT
    pg_get_viewdef('bookings.v_airports', TRUE);

CREATE OR REPLACE VIEW v_airports AS
SELECT
    airport_code,
    timezone,
    coordinates[0] AS latitude,
    coordinates[1] AS longitude,
    split_part(timezone, '/', 1) AS tz_region
FROM
    airports_data;

SELECT
    airport_code,
    timezone,
    latitude,
    longitude,
    tz_region
FROM
    v_airports
WHERE
    timezone LIKE 'Asia/%'
ORDER BY
    latitude DESC
LIMIT 5;

-- 1.2
CREATE OR REPLACE VIEW v_routes_info AS
SELECT
    r.route_no,
    lower(r.validity) AS valid_from,
    upper(r.validity) AS valid_to,
    r.departure_airport,
    dep_a.timezone AS departure_timezone,
    r.arrival_airport,
    arr_a.timezone AS arrival_timezone,
    r.airplane_code,
    ap.range AS airplane_range,
    r.scheduled_time AS departure_time,
    r.duration,
    (EXTRACT(EPOCH FROM r.duration) / 60)::INTEGER AS duration_minutes,
    cardinality(r.days_of_week) AS flights_per_week,
    CASE WHEN dep_a.timezone IS DISTINCT FROM arr_a.timezone THEN
        'да'
    ELSE
        'нет'
    END AS timezone_changed
FROM
    routes r
    JOIN airports_data dep_a ON dep_a.airport_code = r.departure_airport
    JOIN airports_data arr_a ON arr_a.airport_code = r.arrival_airport
    JOIN airplanes_data ap ON ap.airplane_code = r.airplane_code;

SELECT
    *
FROM
    v_routes_info
WHERE
    departure_airport = 'LED'
    AND timezone_changed = 'да';

-- 2.1
CREATE OR REPLACE VIEW v_route_stats_aug AS
WITH bounds AS (
    SELECT
        min(scheduled_departure) AS min_dt,
        max(scheduled_departure) AS max_dt
    FROM
        flights
)
SELECT
    f.route_no,
    r.departure_airport,
    r.arrival_airport,
    count(*) AS flights_cnt,
    count(*) FILTER (WHERE f.status = 'Cancelled') AS cancelled_cnt,
    round(avg(EXTRACT(EPOCH FROM (f.actual_departure - f.scheduled_departure)) / 60.0)::NUMERIC, 2) AS avg_departure_delay_min
FROM
    flights AS f
    CROSS JOIN bounds AS b
    JOIN routes AS r ON r.route_no = f.route_no
        AND f.scheduled_departure <@ r.validity
WHERE
    f.scheduled_departure >= b.min_dt
    AND f.scheduled_departure <= b.max_dt
GROUP BY
    f.route_no,
    r.departure_airport,
    r.arrival_airport;

DROP MATERIALIZED VIEW IF EXISTS mv_route_stats_aug;

CREATE MATERIALIZED VIEW mv_route_stats_aug AS
SELECT
    *
FROM
    v_route_stats_aug;

SELECT
    *
FROM
    v_route_stats_aug
WHERE
    departure_airport = 'SVO'
ORDER BY
    flights_cnt DESC;

SELECT
    *
FROM
    mv_route_stats_aug
WHERE
    departure_airport = 'SVO'
ORDER BY
    flights_cnt DESC;

SELECT
    relname,
    relkind,
    pg_size_pretty(pg_relation_size(oid)) AS size
FROM
    pg_class
WHERE
    relname IN ('v_route_stats_aug', 'mv_route_stats_aug');

-- 2.2
-- 2.2
DROP VIEW IF EXISTS v_seats_by_class;

DROP MATERIALIZED VIEW IF EXISTS mv_seats_by_class;

DROP TABLE IF EXISTS seats_copy;

CREATE TABLE seats_copy AS
SELECT
    *
FROM
    seats;

CREATE OR REPLACE VIEW v_seats_by_class AS
SELECT
    airplane_code,
    fare_conditions,
    count(*) AS seats_cnt
FROM
    seats_copy
GROUP BY
    airplane_code,
    fare_conditions;

CREATE MATERIALIZED VIEW mv_seats_by_class AS
SELECT
    airplane_code,
    fare_conditions,
    count(*) AS seats_cnt
FROM
    seats_copy
GROUP BY
    airplane_code,
    fare_conditions;

DELETE FROM seats_copy
WHERE airplane_code = '32N'
    AND fare_conditions = 'Business';

SELECT
    *
FROM
    v_seats_by_class
WHERE
    airplane_code = '32N'
ORDER BY
    fare_conditions;

SELECT
    *
FROM
    mv_seats_by_class
WHERE
    airplane_code = '32N'
ORDER BY
    fare_conditions;

REFRESH MATERIALIZED VIEW mv_seats_by_class;

SELECT
    *
FROM
    mv_seats_by_class
WHERE
    airplane_code = '32N'
ORDER BY
    fare_conditions;

-- 3.1.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT
            1
        FROM
            pg_roles
        WHERE
            rolname = 'analysts') THEN
    CREATE ROLE analysts NOLOGIN;
END IF;
    IF NOT EXISTS (
        SELECT
            1
        FROM
            pg_roles
        WHERE
            rolname = 'ops') THEN
    CREATE ROLE ops NOLOGIN;
END IF;
    IF NOT EXISTS (
        SELECT
            1
        FROM
            pg_roles
        WHERE
            rolname = 'anna') THEN
    CREATE ROLE anna LOGIN PASSWORD 'anna123';
END IF;
    IF NOT EXISTS (
        SELECT
            1
        FROM
            pg_roles
        WHERE
            rolname = 'oleg') THEN
    CREATE ROLE oleg LOGIN PASSWORD 'oleg123';
END IF;
END
$$;

GRANT analysts TO anna;

GRANT ops TO oleg;

SELECT
    r.rolname AS member,
    g.rolname AS group_role
FROM
    pg_auth_members m
    JOIN pg_roles r ON r.oid = m.member
    JOIN pg_roles g ON g.oid = m.roleid
WHERE
    g.rolname IN ('analysts', 'ops')
ORDER BY
    group_role,
    member;

-- 3.2
GRANT USAGE ON SCHEMA bookings TO analysts;

GRANT SELECT ON bookings.v_routes_info TO analysts;

SET ROLE anna;

SELECT
    CURRENT_USER,
    SESSION_USER;

SELECT
    *
FROM
    bookings.v_routes_info;

SELECT
    *
FROM
    bookings.routes;

SELECT
    *
FROM
    bookings.airports_data;

RESET ROLE;

REVOKE SELECT ON bookings.v_routes_info FROM analysts;

REVOKE USAGE ON SCHEMA bookings FROM analysts;

-- 3.3
CREATE OR REPLACE VIEW bookings.v_tickets_masked AS
SELECT
    t.ticket_no,
    t.book_ref,
    LEFT (BTRIM(t.passenger_name),
        1) || '. ' || UPPER(REGEXP_REPLACE(BTRIM(t.passenger_name), '^.*[[:space:]]+', '')) AS passenger_name,
    REPEAT('*', GREATEST (LENGTH(t.passenger_id) - 4, 0)) ||
    RIGHT (t.passenger_id,
        4) AS document_masked,
    CASE WHEN t.outbound THEN
        'Туда'
    ELSE
        'Обратно'
    END AS direction
FROM
    bookings.tickets t;

GRANT USAGE ON SCHEMA bookings TO ops;

GRANT SELECT ON bookings.v_tickets_masked TO ops;

-- 3.3
SET ROLE oleg;

SELECT
    CURRENT_USER,
    SESSION_USER;

SELECT
    *
FROM
    bookings.v_tickets_masked;

RESET ROLE;
