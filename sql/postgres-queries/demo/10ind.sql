--  Д1
CREATE VIEW bookings.v_airplanes AS
SELECT
    airplane_code,
    RANGE,
    speed,
    round(RANGE::NUMERIC / speed, 1) AS flight_hours,
    CASE WHEN RANGE <= 3000 THEN
        'ближнемагистральный'
    WHEN RANGE <= 6000 THEN
        'среднемагистральный'
    ELSE
        'дальнемагистральный'
    END AS category
FROM
    bookings.airplanes_data;

SELECT
    *
FROM
    bookings.v_airplanes
WHERE
    category = 'дальнемагистральный'
ORDER BY
    flight_hours DESC;

CREATE OR REPLACE VIEW bookings.v_airplanes AS
SELECT
    airplane_code,
    RANGE,
    speed,
    round(RANGE::NUMERIC / speed, 1) AS flight_hours,
    CASE WHEN RANGE <= 3000 THEN
        'ближнемагистральный'
    WHEN RANGE <= 6000 THEN
        'среднемагистральный'
    ELSE
        'дальнемагистральный'
    END AS category,
    round(RANGE / 1.609) AS range_miles
FROM
    bookings.airplanes_data;

-- Ответ: category является колонкой представления v_airplanes.
-- При обращении к представлению её можно использовать в WHERE,
-- хотя в исходной таблице этой колонки нет.
--  Д2
CREATE VIEW bookings.v_airplane_seats AS
SELECT
    a.airplane_code,
    a.range,
    count(s.seat_no) AS seats_total,
    count(*) FILTER (WHERE s.fare_conditions = 'Business') AS business_cnt,
    count(*) FILTER (WHERE s.fare_conditions = 'Comfort') AS comfort_cnt,
    count(*) FILTER (WHERE s.fare_conditions = 'Economy') AS economy_cnt
FROM
    bookings.airplanes_data a
    LEFT JOIN bookings.seats s ON a.airplane_code = s.airplane_code
GROUP BY
    a.airplane_code,
    a.range;

-- а) Модели без мест класса Comfort.
SELECT
    *
FROM
    bookings.v_airplane_seats
WHERE
    comfort_cnt = 0
ORDER BY
    seats_total DESC;

-- б) Категория и число мест.
SELECT
    a.airplane_code,
    a.category,
    s.seats_total
FROM
    bookings.v_airplanes a
    JOIN bookings.v_airplane_seats s ON a.airplane_code = s.airplane_code;

-- Контроль: запрос должен вернуть 0 строк.
SELECT
    *
FROM
    bookings.v_airplane_seats
WHERE
    seats_total <> business_cnt + comfort_cnt + economy_cnt;

-- Ответ: да, потому что используется LEFT JOIN.
-- Если мест нет, все счётчики будут равны нулю.
-- При обычном INNER JOIN такая модель не попала бы в представление.
--  Д3
CREATE VIEW bookings.v_route_speed AS
SELECT
    r.route_no,
    lower(r.validity) AS valid_from,
    r.departure_airport,
    r.arrival_airport,
    r.airplane_code,
    a.speed,
    a.range,
    r.duration,
    extract(epoch FROM r.duration) / 60 AS duration_minutes,
    round(a.speed * extract(epoch FROM r.duration) / 3600) AS distance_km
FROM
    bookings.routes r
    JOIN bookings.airplanes_data a ON r.airplane_code = a.airplane_code;

-- а) Маршруты с расстоянием больше 80% дальности самолёта.
-- Если таких маршрутов нет, автоматически используем порог 60%.
WITH threshold AS (
    SELECT
        CASE WHEN EXISTS (
            SELECT
                1
            FROM
                bookings.v_route_speed
            WHERE
                distance_km > RANGE * 0.8) THEN
            0.8
        ELSE
            0.6
        END AS value
)
SELECT DISTINCT ON (route_no)
    route_no,
    departure_airport,
    arrival_airport,
    airplane_code,
    RANGE,
    distance_km,
    value AS used_threshold
FROM
    bookings.v_route_speed,
    threshold
WHERE
    distance_km > RANGE * value
ORDER BY
    route_no,
    distance_km / RANGE DESC,
    valid_from DESC;

-- used_threshold показывает выбранный порог. Если результат пуст,
-- даже при пороге 0.6 подходящих маршрутов нет.
-- б) Статистика по аэропортам вылета.
SELECT
    a.airport_code AS departure_airport,
    count(DISTINCT r.route_no) AS routes_cnt,
    max(r.distance_km) AS max_distance_km
FROM
    bookings.airports_data a
    LEFT JOIN bookings.v_route_speed r ON a.airport_code = r.departure_airport
WHERE
    a.airport_code IN ('SVO', 'DME', 'VKO', 'LED')
GROUP BY
    a.airport_code
ORDER BY
    a.airport_code;

-- Ответ: DISTINCT сравнивает всю строку. У одного маршрута в разных
-- периодах могут отличаться самолёт, длительность и другие значения.
-- DISTINCT ON (route_no) оставляет только одну строку на номер маршрута.
-- Здесь выбирается версия с наибольшей долей использованной дальности.
SELECT
    has_schema_privilege('public', 'bookings', 'USAGE') AS public_schema,
    has_table_privilege('public', 'bookings.flights', 'SELECT') AS public_flights;

REVOKE USAGE ON SCHEMA bookings FROM PUBLIC;

REVOKE SELECT ON ALL TABLES IN SCHEMA bookings FROM PUBLIC;

SELECT
    has_schema_privilege('public', 'bookings', 'USAGE') AS public_schema,
    has_table_privilege('public', 'bookings.flights', 'SELECT') AS public_flights;

--  Д4
-- а) Копия рейсов за 15 августа 2026 года.
CREATE TABLE bookings.my_flights AS
SELECT
    *
FROM
    bookings.flights
WHERE
    scheduled_departure >= '2026-08-15'
    AND scheduled_departure < '2026-08-16';

ALTER TABLE bookings.my_flights
    ADD PRIMARY KEY (flight_id);

-- Проверяем, есть ли рейсы в копии.
SELECT
    count(*)
FROM
    bookings.my_flights;

-- Если 0, в установленной версии демобазы нет рейсов за нужную дату.
-- Для проверки изменений нужна версия базы с рейсами за 15.08.2026.
-- Выбираем один случайный рейс и запоминаем его ID на время подключения,
-- чтобы все проверки выполнялись над одним и тем же рейсом.
-- 0 используется только как запасное значение для пустой копии.
SELECT
    set_config('lesson10.flight_id', coalesce((
            SELECT
                flight_id::TEXT
            FROM bookings.my_flights
            WHERE
                status <> 'Delayed' ORDER BY random()
        LIMIT 1), '0'), FALSE) AS selected_flight_id;

-- б) Группа и пользователь.
CREATE ROLE dispatchers NOLOGIN;

CREATE USER maria IN ROLE dispatchers;

-- в) Только право изменения трёх колонок.
GRANT USAGE ON SCHEMA bookings TO dispatchers;

GRANT UPDATE (status, actual_departure, actual_arrival) ON bookings.my_flights TO dispatchers;

SET ROLE maria;

SELECT
    CURRENT_USER;

-- Ожидается ошибка: нет SELECT на flight_id, который используется в WHERE.
UPDATE
    bookings.my_flights
SET
    status = 'Delayed'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

RESET ROLE;

SELECT
    CURRENT_USER;

-- г) Добавляем право чтения.
GRANT SELECT ON bookings.my_flights TO dispatchers;

SET ROLE maria;

SELECT
    CURRENT_USER;

-- Теперь изменение разрешено.
UPDATE
    bookings.my_flights
SET
    status = 'Delayed'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

SELECT
    *
FROM
    bookings.my_flights
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

-- д) Ожидаются ошибки: нельзя менять расписание и удалять рейсы.
UPDATE
    bookings.my_flights
SET
    scheduled_departure = scheduled_departure + interval '1 hour'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

DELETE FROM bookings.my_flights
WHERE flight_id = current_setting('lesson10.flight_id')::INTEGER;

RESET ROLE;

SELECT
    CURRENT_USER;

-- Сравнение статусов копии и исходной таблицы.
SELECT
    f.flight_id,
    f.status AS original_status,
    m.status AS copy_status
FROM
    bookings.flights f
    JOIN bookings.my_flights m ON f.flight_id = m.flight_id
WHERE
    f.flight_id = current_setting('lesson10.flight_id')::INTEGER;

-- Ожидаемые результаты (если копия содержит выбранный рейс):
-- в) UPDATE status с WHERE    - отказ в доступе.
-- г) UPDATE status с WHERE    - успешно, 1 строка.
-- г) SELECT рейса             - успешно.
-- д) UPDATE scheduled_departure - отказ в доступе.
-- д) DELETE                   - отказ в доступе.
--
-- Ответ 1: WHERE читает flight_id, а право SELECT на него не выдано.
-- Ответ 2: UPDATE без SELECT позволяет изменить все строки доступной
-- колонки без WHERE, не видя, какие данные будут затронуты.
-- Ответ 3: my_flights является самостоятельной копией таблицы,
-- изменение копии не изменяет исходные данные в bookings.flights.
--  Д5
-- а) Группа планировщиков и права чтения представлений.
CREATE ROLE planners NOLOGIN;

CREATE USER pavel IN ROLE planners;

GRANT USAGE ON SCHEMA bookings TO planners;

GRANT SELECT ON bookings.v_airplanes, bookings.v_airplane_seats, bookings.v_route_speed TO planners;

-- б) Павел состоит только в planners.
SET ROLE pavel;

SELECT
    CURRENT_USER;

SELECT
    *
FROM
    bookings.v_airplanes
LIMIT 5;

SELECT
    *
FROM
    bookings.v_airplane_seats
LIMIT 5;

-- В таблице отчёта PDF упомянуто mv_daily_flights, но его нет в задании
-- на создание и выдачу прав. Проверяем v_airplane_seats по основному условию.
-- Ожидаются ошибки: нет прав на seats и my_flights.
SELECT
    *
FROM
    bookings.seats
LIMIT 5;

UPDATE
    bookings.my_flights
SET
    status = 'On Time'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

RESET ROLE;

SELECT
    CURRENT_USER;

-- в) Добавляем Павла в диспетчеры.
GRANT dispatchers TO pavel;

SET ROLE pavel;

SELECT
    CURRENT_USER;

-- Теперь изменение разрешено.
UPDATE
    bookings.my_flights
SET
    status = 'On Time'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

SELECT
    *
FROM
    bookings.my_flights
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

RESET ROLE;

SELECT
    CURRENT_USER;

-- г) Исключаем Павла из диспетчеров.
REVOKE dispatchers FROM pavel;

SET ROLE pavel;

SELECT
    CURRENT_USER;

-- Ожидается ошибка: права диспетчера отозваны.
UPDATE
    bookings.my_flights
SET
    status = 'Delayed'
WHERE
    flight_id = current_setting('lesson10.flight_id')::INTEGER;

-- Права планировщика сохранились.
SELECT
    *
FROM
    bookings.v_route_speed
LIMIT 5;

RESET ROLE;

SELECT
    CURRENT_USER;

-- Ожидаемые результаты (если копия содержит выбранный рейс):
-- б) SELECT v_airplanes и v_airplane_seats - успешно.
-- б) SELECT seats                         - отказ в доступе.
-- б) UPDATE my_flights                    - отказ в доступе.
-- в) UPDATE my_flights                    - успешно, 1 строка.
-- г) UPDATE my_flights                    - отказ в доступе.
-- г) SELECT v_route_speed                 - успешно.
--
-- Ответ 1: Павел пользуется правами обеих групп: planners и dispatchers.
-- Ответ 2: права группы наследуются её участниками. При исключении
-- из dispatchers Павел теряет права этой группы, но сохраняет права planners.
