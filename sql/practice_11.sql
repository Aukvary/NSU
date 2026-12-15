-- Практическое занятие №11. Задания в классе.
-- PostgreSQL, демобаза bookings.
-- Выполняйте задания по порядку, сохраняя вывод EXPLAIN ANALYZE.
-- Числа в планах зависят от размера базы, статистики и состояния кэша.
-- shared hit — обращения к страницам в кэше PostgreSQL;
-- shared read — страницы, загруженные в кэш (возможно, из кэша ОС).

-- ==================== 1 ====================

-- 1.1
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.flights
WHERE flight_id = 12345;

-- Ответы:
-- 1. Ожидается Index Scan по первичному ключу flight_id.
-- 2. Одна строка, если рейс существует; иначе 0. Проверить actual rows.
-- 3. Из кэша — shared hit, прочитано в кэш — shared read.
--    Точные значения взять из строки Buffers верхнего узла плана.

-- 1.2
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.flights
WHERE status = 'Arrived'
LIMIT 10;

-- Ответы:
-- 1. Обычно Seq Scan, если индекса по status ещё нет.
-- 2. Статус Arrived встречается часто, а LIMIT требует всего 10 строк.
--    Последовательное чтение может оказаться дешевле обращения к индексу.
-- 3. Количество отброшенных строк указано в Rows Removed by Filter
--    (если строки не отбрасывались, показатель может отсутствовать).
-- 4. LIMIT завершает чтение после получения 10 подходящих строк.

-- ==================== 2 ====================

-- 2.1
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.seats
WHERE fare_conditions = 'Economy';

-- Ответы:
-- 1. Обычно Seq Scan: таблица небольшая, мест Economy много.
-- 2. Число обращений к страницам: shared hit + shared read в Buffers.
-- 3. Время выполнения указано в Execution Time (мс).

-- 2.2
CREATE INDEX IF NOT EXISTS seats_fc_idx
ON bookings.seats (fare_conditions);

ANALYZE bookings.seats;

-- 2.3
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.seats
WHERE fare_conditions = 'Economy';

-- Ответы:
-- 1. Обычно остаётся Seq Scan, так как Economy составляет большую
--    долю таблицы, а чтение таблицы целиком дешевле чтения через индекс.
-- 2. Если индекс не нужен ни одному запросу, создавать его нет смысла.
--    Он занимает место и замедляет INSERT, UPDATE и DELETE.
-- 3. Индекс может использоваться для достаточно редкого значения,
--    особенно при большой таблице, когда чтение через индекс дешевле.

-- 2.4
DROP INDEX IF EXISTS bookings.seats_fc_idx;

-- ==================== 3 ====================

-- 3.1
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.tickets
WHERE passenger_name = 'Vivien Bennett';

-- 3.2
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'tickets'
  AND schemaname = 'bookings';

-- 3.3
CREATE INDEX IF NOT EXISTS idx_tickets_pass_name_idx
ON bookings.tickets (passenger_name);

ANALYZE bookings.tickets;

-- 3.4 (повторяем 3.1; ссылка на 4.1 в методичке — опечатка)
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.tickets
WHERE passenger_name = 'Vivien Bennett';

-- Ответы:
-- До создания индекса ожидается Seq Scan или Parallel Seq Scan.
-- После — Index Scan или Bitmap Heap Scan с Bitmap Index Scan,
-- если имя встречается редко. Индекс позволяет не читать всю таблицу.
-- Ускорение = Execution Time до / Execution Time после.
-- Числа необходимо взять из фактических планов на своей базе.

-- ==================== 4 ====================

-- 4.1
EXPLAIN (ANALYZE, BUFFERS)
SELECT flight_id, scheduled_departure
FROM bookings.flights
WHERE status = 'Arrived';

-- Ответы:
-- 1. Обычно Seq Scan или Parallel Seq Scan.
-- 2. Число возвращённых строк — actual rows верхнего узла (loops = 1).
-- 3. Rows Removed by Filter показывает число отброшенных строк
--    в среднем за один проход узла. При loops > 1 это среднее за проход.

-- 4.2
CREATE INDEX IF NOT EXISTS idx_flights_status
ON bookings.flights (status);

ANALYZE bookings.flights;

-- 4.3 (повторяем 4.1; ссылка на 3.1 в методичке — опечатка)
EXPLAIN (ANALYZE, BUFFERS)
SELECT flight_id, scheduled_departure
FROM bookings.flights
WHERE status = 'Arrived';

-- Ответ:
-- Возможен Bitmap Heap Scan: Bitmap Index Scan находит подходящие
-- записи, затем Bitmap Heap Scan читает соответствующие страницы таблицы.
-- Если Arrived встречается слишком часто, может остаться Seq Scan.
-- Фактический тип сканирования определяется по плану.

-- ==================== 5 ====================

-- 5.1
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.airports_data
WHERE country ->> 'ru' = 'Russia';

-- Ответы:
-- 1. Обычно Seq Scan, так как вычисляется выражение country ->> 'ru'.
-- 2. Число обращений к страницам — shared hit + shared read в Buffers.
-- 3. Время выполнения — Execution Time в миллисекундах.
-- Значение 'Russia' оставлено как в задании, даже если локализация
-- базы использует 'Россия' и запрос возвращает 0 строк.

-- 5.2
CREATE INDEX IF NOT EXISTS idx_airports_country
ON bookings.airports_data (country);

ANALYZE bookings.airports_data;

-- 5.3 (повторяем 5.1; ссылка на 2.1 в методичке — опечатка)
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.airports_data
WHERE country ->> 'ru' = 'Russia';

-- Ответ:
-- Обычно план не меняется: индекс построен по всему JSON-значению,
-- а условие сравнивает текст, извлечённый из ключа ru.

-- 5.4
DROP INDEX IF EXISTS bookings.idx_airports_country;

CREATE INDEX idx_airports_country
ON bookings.airports_data ((country ->> 'ru'));

ANALYZE bookings.airports_data;

-- 5.5
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM bookings.airports_data
WHERE country ->> 'ru' = 'Russia';

-- Ответ:
-- Функциональный индекс построен по тому же выражению, что и WHERE.
-- Теперь оптимизатор может выбрать Index Scan или Bitmap Heap Scan.
-- На небольшой таблице Seq Scan может всё равно быть выгоднее.

-- Для повторного чистого эксперимента можно удалить учебные индексы:
-- DROP INDEX IF EXISTS bookings.idx_tickets_pass_name_idx;
-- DROP INDEX IF EXISTS bookings.idx_flights_status;
-- DROP INDEX IF EXISTS bookings.idx_airports_country;
