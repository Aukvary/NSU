-- Практическое занятие №10
-- Выполнять в базе demo под postgres, с включённым автокоммитом.
-- Команды с пометкой «ожидается ошибка» запускать отдельно, затем продолжать.
-- Скрипт рассчитан на первое выполнение.

-- ==================== 1.1 ====================

CREATE VIEW bookings.v_airports AS
SELECT airport_code, timezone,
       coordinates[1] AS latitude,
       coordinates[0] AS longitude
FROM bookings.airports_data;

SELECT *
FROM bookings.v_airports
WHERE timezone LIKE 'Asia/%'
ORDER BY latitude DESC
LIMIT 5;

-- Исходный код представления:
SELECT pg_get_viewdef('bookings.v_airports'::regclass, true);

CREATE OR REPLACE VIEW bookings.v_airports AS
SELECT airport_code, timezone,
       coordinates[1] AS latitude,
       coordinates[0] AS longitude,
       split_part(timezone, '/', 1) AS tz_region
FROM bookings.airports_data;

-- Попытка вставить колонку в середину (ожидается ошибка).
CREATE OR REPLACE VIEW bookings.v_airports AS
SELECT airport_code, timezone,
       split_part(timezone, '/', 1) AS tz_region,
       coordinates[1] AS latitude,
       coordinates[0] AS longitude
FROM bookings.airports_data;

-- CREATE OR REPLACE VIEW не позволяет менять порядок существующих колонок.
-- Новые колонки можно добавлять только в конец.
-- После ошибки представление остаётся без изменений.

-- ==================== 1.2 ====================

CREATE VIEW bookings.v_routes_info AS
SELECT r.route_no,
       lower(r.validity) AS valid_from,
       upper(r.validity) AS valid_to,
       r.departure_airport,
       r.arrival_airport,
       dep.timezone AS departure_timezone,
       arr.timezone AS arrival_timezone,
       r.airplane_code,
       a.range,
       r.scheduled_time,
       r.duration,
       extract(epoch FROM r.duration) / 60 AS duration_minutes,
       cardinality(r.days_of_week) AS flights_per_week,
       CASE
           WHEN dep.timezone <> arr.timezone THEN 'да'
           ELSE 'нет'
       END AS timezone_change
FROM bookings.routes r
JOIN bookings.airports_data dep ON r.departure_airport = dep.airport_code
JOIN bookings.airports_data arr ON r.arrival_airport = arr.airport_code
JOIN bookings.airplanes_data a ON r.airplane_code = a.airplane_code;

SELECT *
FROM bookings.v_routes_info
WHERE departure_airport = 'LED' AND timezone_change = 'да';

-- Ответ: всем участникам команды доступен один готовый запрос.
-- Не нужно повторять JOIN и расчёты; логика хранится в одном месте.

-- ==================== 2.1 ====================

-- Используем весь имеющийся период рейсов, как сказано в задании.
SELECT min(scheduled_departure), max(scheduled_departure)
FROM bookings.flights;

CREATE VIEW bookings.v_route_stats_aug AS
SELECT f.route_no, r.departure_airport, r.arrival_airport,
       count(*) AS flights_cnt,
       count(*) FILTER (WHERE f.status = 'Cancelled') AS cancelled_cnt,
       avg(extract(epoch FROM (f.actual_departure - f.scheduled_departure)) / 60)
           AS avg_delay_minutes
FROM bookings.flights f
JOIN bookings.routes r ON f.route_no = r.route_no
    AND r.validity @> f.scheduled_departure
GROUP BY f.route_no, r.departure_airport, r.arrival_airport;

CREATE MATERIALIZED VIEW bookings.mv_route_stats_aug AS
SELECT * FROM bookings.v_route_stats_aug;

-- Выполнить каждый запрос 2-3 раза и сравнить время Execution Time.
EXPLAIN ANALYZE
SELECT * FROM bookings.v_route_stats_aug
WHERE departure_airport = 'SVO'
ORDER BY flights_cnt DESC;

EXPLAIN ANALYZE
SELECT * FROM bookings.mv_route_stats_aug
WHERE departure_airport = 'SVO'
ORDER BY flights_cnt DESC;

EXPLAIN ANALYZE
SELECT * FROM bookings.v_route_stats_aug
WHERE departure_airport = 'SVO'
ORDER BY flights_cnt DESC;

EXPLAIN ANALYZE
SELECT * FROM bookings.mv_route_stats_aug
WHERE departure_airport = 'SVO'
ORDER BY flights_cnt DESC;

SELECT relname, relkind,
       pg_size_pretty(pg_relation_size(oid)) AS size
FROM pg_class
WHERE relnamespace = 'bookings'::regnamespace
  AND relname IN ('v_route_stats_aug', 'mv_route_stats_aug');

-- Ответ: обычное представление хранит определение запроса и вычисляет
-- результат при обращении. Материализованное хранит готовые строки на диске,
-- поэтому обычно читается быстрее, но занимает дополнительное место.
-- Фактическое время и размер нужно записать после запуска в своей базе.

-- ==================== 2.2 ====================

CREATE TABLE bookings.my_seats AS
SELECT * FROM bookings.seats;

CREATE VIEW bookings.v_seat_stats AS
SELECT airplane_code, fare_conditions, count(*) AS seats_cnt
FROM bookings.my_seats
GROUP BY airplane_code, fare_conditions;

CREATE MATERIALIZED VIEW bookings.mv_seat_stats AS
SELECT * FROM bookings.v_seat_stats;

-- До удаления:
SELECT * FROM bookings.v_seat_stats WHERE airplane_code = '32N';
SELECT * FROM bookings.mv_seat_stats WHERE airplane_code = '32N';

DELETE FROM bookings.my_seats
WHERE airplane_code = '32N' AND fare_conditions = 'Business';

-- После удаления:
SELECT * FROM bookings.v_seat_stats WHERE airplane_code = '32N';
SELECT * FROM bookings.mv_seat_stats WHERE airplane_code = '32N';

REFRESH MATERIALIZED VIEW bookings.mv_seat_stats;

SELECT * FROM bookings.mv_seat_stats WHERE airplane_code = '32N';

-- Ответ 1: материализованное представление хранит результат прошлого
-- вычисления и не обновляется автоматически при DELETE.
-- Ответ 2: REFRESH выполняет владелец, администратор или роль с нужным
-- правом вручную либо по расписанию, когда необходимо обновить данные.
-- Ответ 3: при обычном REFRESH запросы на чтение блокируются до окончания
-- обновления (и завершения транзакции).

-- ==================== 3. Подготовка ====================

SELECT has_schema_privilege('public', 'bookings', 'USAGE') AS public_schema,
       has_table_privilege('public', 'bookings.tickets', 'SELECT') AS public_tickets;

REVOKE USAGE ON SCHEMA bookings FROM PUBLIC;
REVOKE SELECT ON ALL TABLES IN SCHEMA bookings FROM PUBLIC;

SELECT has_schema_privilege('public', 'bookings', 'USAGE') AS public_schema,
       has_table_privilege('public', 'bookings.tickets', 'SELECT') AS public_tickets;

-- ==================== 3.1 ====================

CREATE ROLE analysts NOLOGIN;
CREATE ROLE ops NOLOGIN;
CREATE USER anna IN ROLE analysts;
CREATE USER oleg IN ROLE ops;

SELECT r.rolname AS member, g.rolname AS group_role
FROM pg_auth_members m
JOIN pg_roles r ON r.oid = m.member
JOIN pg_roles g ON g.oid = m.roleid
WHERE g.rolname IN ('analysts', 'ops')
ORDER BY group_role, member;

-- ==================== 3.2 ====================

SET ROLE anna;
SELECT current_user, session_user;

-- Ожидается ошибка: нет USAGE на схему.
SELECT * FROM bookings.v_routes_info LIMIT 5;
RESET ROLE;
SELECT current_user;

GRANT USAGE ON SCHEMA bookings TO analysts;

SET ROLE anna;
SELECT current_user;

-- Ожидается ошибка: нет SELECT на представление.
SELECT * FROM bookings.v_routes_info LIMIT 5;
RESET ROLE;
SELECT current_user;

GRANT SELECT ON bookings.v_routes_info,
                bookings.v_route_stats_aug,
                bookings.mv_route_stats_aug TO analysts;

SET ROLE anna;
SELECT current_user, session_user;

-- Теперь чтение представлений разрешено.
SELECT * FROM bookings.v_routes_info LIMIT 5;
SELECT * FROM bookings.mv_route_stats_aug LIMIT 5;

-- Ожидаются ошибки: на исходные таблицы права не выдавались.
SELECT * FROM bookings.routes LIMIT 5;
SELECT * FROM bookings.airports_data LIMIT 5;
SELECT * FROM bookings.airplanes_data LIMIT 5;
RESET ROLE;
SELECT current_user;

-- Ответ 1: обычное представление проверяет доступ к исходным таблицам
-- по правам владельца представления, а не Анны (по умолчанию).
-- Ответ 2: USAGE разрешает обращаться к объектам внутри схемы,
-- но не выдаёт права на сами объекты.
-- Ответ 3: права группы автоматически получают её участники,
-- поэтому их не нужно выдавать каждому пользователю отдельно.
-- Ответ 4: current_user = anna, session_user = postgres.

-- ==================== 3.3 ====================

CREATE VIEW bookings.v_tickets_masked AS
SELECT ticket_no, book_ref,
       upper(left(passenger_name, 1)) || '. ' ||
           upper(substring(passenger_name FROM position(' ' IN passenger_name) + 1))
           AS passenger_name,
       repeat('*', greatest(length(passenger_id) - 4, 0)) || right(passenger_id, 4)
           AS passenger_id,
       CASE WHEN outbound THEN 'туда' ELSE 'обратно' END AS direction
FROM bookings.tickets;

GRANT USAGE ON SCHEMA bookings TO ops;
GRANT SELECT ON bookings.v_tickets_masked TO ops;

SET ROLE oleg;
SELECT current_user;

-- Чтение разрешено: документы замаскированы.
SELECT * FROM bookings.v_tickets_masked LIMIT 10;

-- Ожидаются ошибки: у Олега нет SELECT на tickets и v_routes_info.
SELECT * FROM bookings.tickets LIMIT 5;
SELECT * FROM bookings.v_routes_info LIMIT 5;
RESET ROLE;
SELECT current_user;

-- Ответ: Олег может читать только выданное ему представление.
-- Полный номер документа и представление аналитиков ему недоступны.
