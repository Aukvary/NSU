-- Практическое занятие №11. Индивидуальное задание.
-- Цель: Execution Time менее 1000 мс для каждого запроса.
-- Запускайте планы до и после оптимизации отдельно, лучше 2–3 раза.
-- Сделайте скриншоты фактических планов в своём SQL-клиенте.
-- Исходные условия, соединения, сортировка и LIMIT сохранены.
-- Время зависит от объёма данных, оборудования и состояния кэша.

SET search_path TO bookings, public;

-- ==================== 1 ====================

-- 1.1 Исходный план (скриншот до оптимизации).
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    s.price,
    s.fare_conditions,
    t.passenger_name,
    t.passenger_id,
    t.ticket_no,
    b.book_ref,
    b.book_date,
    f.flight_id,
    f.scheduled_departure,
    r.departure_airport,
    r.arrival_airport
FROM segments s
JOIN tickets t ON t.ticket_no = s.ticket_no
JOIN bookings b ON b.book_ref = t.book_ref
JOIN flights f ON f.flight_id = s.flight_id
JOIN routes r ON r.route_no = f.route_no
WHERE s.price BETWEEN 10000 AND 11000;

-- 1.2 Оптимизация.
CREATE INDEX IF NOT EXISTS hw11_segments_price_idx
ON segments (price);

ANALYZE segments;

-- 1.3 План после оптимизации (скриншот).
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    s.price,
    s.fare_conditions,
    t.passenger_name,
    t.passenger_id,
    t.ticket_no,
    b.book_ref,
    b.book_date,
    f.flight_id,
    f.scheduled_departure,
    r.departure_airport,
    r.arrival_airport
FROM segments s
JOIN tickets t ON t.ticket_no = s.ticket_no
JOIN bookings b ON b.book_ref = t.book_ref
JOIN flights f ON f.flight_id = s.flight_id
JOIN routes r ON r.route_no = f.route_no
WHERE s.price BETWEEN 10000 AND 11000;

-- Обоснование:
-- До оптимизации возможен Seq Scan / Parallel Seq Scan таблицы segments
-- с отбрасыванием строк по цене. B-tree индекс позволяет найти строки
-- непосредственно по диапазону price BETWEEN 10000 AND 11000.
-- Для соединений по ключам могут использоваться существующие индексы.
-- Если подходящих строк много, оптимизатор может предпочесть полное
-- чтение, а основное время могут занимать Hash Join и чтение других таблиц.
-- Выделить на скриншотах сканирование segments, Rows Removed by Filter,
-- Buffers, наиболее затратные Join и Execution Time до и после.
-- Проверить, что Execution Time после меньше 1000 мс.
-- Если нет, необходимо исследовать фактический план; одной индексации
-- может быть недостаточно. Не ограничиваем число строк ради ускорения.

-- ==================== 2 ====================

-- 2.1 Исходный план (скриншот до оптимизации).
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    bp.*,
    t.passenger_id,
    t.passenger_name,
    f.status,
    f.scheduled_departure,
    f.scheduled_arrival,
    r.departure_airport,
    r.arrival_airport,
    a.airport_name,
    a.city,
    s.fare_conditions,
    seg.price
FROM boarding_passes AS bp
JOIN tickets AS t ON bp.ticket_no = t.ticket_no
JOIN flights AS f ON bp.flight_id = f.flight_id
JOIN routes AS r ON f.route_no = r.route_no
JOIN airports AS a ON r.departure_airport = a.airport_code
JOIN seats AS s ON r.airplane_code = s.airplane_code
    AND bp.seat_no = s.seat_no
JOIN segments AS seg ON bp.ticket_no = seg.ticket_no
    AND bp.flight_id = seg.flight_id
WHERE bp.boarding_time BETWEEN
    TIMESTAMPTZ '2025-06-12 01:19:15.130 +0700'
    AND TIMESTAMPTZ '2026-01-13 01:19:15.130 +0700'
    AND f.status IN ('Arrived', 'Departed')
    AND seg.price > 0
    AND bp.boarding_no > 0
ORDER BY bp.boarding_time DESC, seg.price ASC, t.passenger_name ASC
LIMIT 100 OFFSET 10;

-- 2.2 Оптимизация.
CREATE INDEX IF NOT EXISTS hw11_boarding_time_idx
ON boarding_passes (boarding_time DESC)
WHERE boarding_no > 0;

ANALYZE boarding_passes;

-- 2.3 План после оптимизации (скриншот).
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    bp.*,
    t.passenger_id,
    t.passenger_name,
    f.status,
    f.scheduled_departure,
    f.scheduled_arrival,
    r.departure_airport,
    r.arrival_airport,
    a.airport_name,
    a.city,
    s.fare_conditions,
    seg.price
FROM boarding_passes AS bp
JOIN tickets AS t ON bp.ticket_no = t.ticket_no
JOIN flights AS f ON bp.flight_id = f.flight_id
JOIN routes AS r ON f.route_no = r.route_no
JOIN airports AS a ON r.departure_airport = a.airport_code
JOIN seats AS s ON r.airplane_code = s.airplane_code
    AND bp.seat_no = s.seat_no
JOIN segments AS seg ON bp.ticket_no = seg.ticket_no
    AND bp.flight_id = seg.flight_id
WHERE bp.boarding_time BETWEEN
    TIMESTAMPTZ '2025-06-12 01:19:15.130 +0700'
    AND TIMESTAMPTZ '2026-01-13 01:19:15.130 +0700'
    AND f.status IN ('Arrived', 'Departed')
    AND seg.price > 0
    AND bp.boarding_no > 0
ORDER BY bp.boarding_time DESC, seg.price ASC, t.passenger_name ASC
LIMIT 100 OFFSET 10;

-- Обоснование:
-- До оптимизации возможны полное сканирование boarding_passes,
-- соединение большого числа строк и сортировка перед LIMIT.
-- Индекс по boarding_time DESC позволяет читать подходящие записи
-- по временному диапазону сразу в порядке первого ключа сортировки.
-- Частичный индекс содержит только записи с boarding_no > 0,
-- что соответствует условию запроса.
-- Остальные ключи ORDER BY могут быть обработаны Incremental Sort
-- (если планировщик сохраняет порядок); это может позволить завершить
-- обработку раньше после получения 110 строк (LIMIT + OFFSET).
-- Соединение segments по (ticket_no, flight_id) использует имеющийся
-- первичный ключ, если оптимизатор выбирает соответствующий план.
-- Выделить на скриншотах сканирование boarding_passes, Sort / Incremental
-- Sort, наиболее затратные Join, Limit, Buffers и Execution Time.
-- Проверить, что Execution Time после меньше 1000 мс.
-- Нельзя переносить LIMIT 100 OFFSET 10 до соединений: фильтры и
-- несколько версий одного маршрута могут изменить состав результата.

-- Примечание к обоим запросам: соединение routes только по route_no
-- оставлено как в задании. Уточнение периода действия маршрута изменило
-- бы результат, поэтому такая замена здесь не используется.
-- Фактические планы и время не измерены без вашей демобазы.

RESET search_path;

-- Для повторного чистого эксперимента можно удалить созданные индексы:
-- DROP INDEX IF EXISTS bookings.hw11_segments_price_idx;
-- DROP INDEX IF EXISTS bookings.hw11_boarding_time_idx;
