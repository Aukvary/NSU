-- Практическое занятие №12. Домашнее задание.
-- PostgreSQL, демобаза bookings.
-- DBeaver: auto-commit, Open separate connection -> Always.
-- Откройте два редактора с отдельными соединениями.
-- Выполняйте команды по одной (Ctrl+Enter), по номерам и указанным сессиям.
-- НЕ запускайте весь файл сразу: есть намеренные ошибки и блокировки.
-- Перед новым заданием завершите транзакции в обеих сессиях.
-- Балансы в комментариях — ожидаемые результаты.

-- ==================== Подготовка ====================
-- Сессия 1: если таблица уже создана на практическом занятии,
-- CREATE TABLE IF NOT EXISTS не изменит её.
CREATE TABLE IF NOT EXISTS bookings.bonus_accounts (
    account_id varchar(10) PRIMARY KEY,
    amount numeric(10,2) NOT NULL CHECK (amount >= 0.0)
);
-- В обеих сессиях: PID должны отличаться.
SELECT pg_backend_pid();

-- ==================== 1 ====================
-- START TRANSACTION и ROLLBACK.
-- Сессия 1: восстановить исходное состояние.
TRUNCATE TABLE bookings.bonus_accounts;
INSERT INTO bookings.bonus_accounts (account_id, amount) VALUES
    ('Alice', 10000.00), ('Bob', 2000.00);
-- Сессия 2: проверить изоляцию и баланс.
SHOW transaction_isolation;
SELECT * FROM bookings.bonus_accounts;
-- READ COMMITTED (по умолчанию), Alice = 10000, Bob = 2000.
-- Сессия 1.
START TRANSACTION;
SHOW transaction_isolation;
UPDATE bookings.bonus_accounts SET amount = amount - 1000
WHERE account_id = 'Alice';
-- Выполнить SELECT в обеих сессиях.
SELECT * FROM bookings.bonus_accounts;
-- Сессия 1: Alice = 9000, Bob = 2000.
-- Сессия 2: Alice = 10000, Bob = 2000.
-- Сессия 1.
UPDATE bookings.bonus_accounts SET amount = amount + 1000
WHERE account_id = 'Bob';
-- Выполнить SELECT в обеих сессиях.
SELECT * FROM bookings.bonus_accounts;
-- Сессия 1: Alice = 9000, Bob = 3000.
-- Сессия 2: Alice = 10000, Bob = 2000.
-- Сессия 1: отменяем перевод.
ROLLBACK;
-- Обе сессии.
SELECT * FROM bookings.bonus_accounts;
-- Alice = 10000, Bob = 2000.
-- Ответы:
-- 1. START TRANSACTION начала транзакцию, ROLLBACK завершила её.
-- 2. READ COMMITTED при стандартных настройках (проверить SHOW).
-- 3. Ни после какой команды: изменения отменены. При COMMIT вместо
--    ROLLBACK другая сессия с READ COMMITTED увидела бы их новым запросом.
-- 4. READ COMMITTED при стандартных настройках. Каждый запрос видит
--    данные, зафиксированные к началу запроса, но не чужие незавершённые
--    изменения. Поэтому вторая сессия не увидела перевод.
-- 5. По стандарту SQL READ UNCOMMITTED допускает грязное чтение (dirty read).
--    В PostgreSQL этот уровень работает как READ COMMITTED. Поэтому ни один
--    уровень изоляции PostgreSQL не позволяет увидеть чужие незавершённые
--    изменения.

-- ==================== 2 ====================
-- SAVEPOINT с одинаковыми именами. Все команды — в сессии 1.

-- 2.1. Несколько точек с одним именем.
TRUNCATE TABLE bookings.bonus_accounts;
INSERT INTO bookings.bonus_accounts (account_id, amount) VALUES
    ('Alice', 10000.00), ('Bob', 2000.00);
START TRANSACTION;
-- Списываем 100 миль.
UPDATE bookings.bonus_accounts SET amount = amount - 100
WHERE account_id = 'Alice';
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9900, Bob: 2000.
-- Первая точка sp1.
SAVEPOINT sp1;
-- Списываем ещё 200 миль.
UPDATE bookings.bonus_accounts SET amount = amount - 200
WHERE account_id = 'Alice';
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9700, Bob: 2000.
-- Вторая точка с тем же именем.
SAVEPOINT sp1;
-- Списываем ещё 300 миль.
UPDATE bookings.bonus_accounts SET amount = amount - 300
WHERE account_id = 'Alice';
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9400, Bob: 2000.
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9700, Bob: 2000.
-- Откат выполнен к последней точке sp1. Списание 300 миль отменено.
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9700, Bob: 2000.
-- ROLLBACK TO не удаляет саму точку. Повторный откат к той же точке
-- не изменил баланс.
RELEASE SAVEPOINT sp1;
-- Последняя точка удалена, первая снова доступна.
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice: 9900, Bob: 2000.
-- Откат к первой точке sp1 отменил списание 200 миль.
COMMIT;
SELECT * FROM bookings.bonus_accounts;
-- Итоговый баланс: Alice: 9900, Bob: 2000.

-- 2.2. Удаление более поздних точек при откате.
TRUNCATE TABLE bookings.bonus_accounts;
INSERT INTO bookings.bonus_accounts (account_id, amount) VALUES
    ('Alice', 10000.00), ('Bob', 2000.00);
START TRANSACTION;
-- Списываем 100 миль и создаём первую точку.
UPDATE bookings.bonus_accounts SET amount = amount - 100
WHERE account_id = 'Alice';
SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9900, Bob = 2000.
-- Списываем ещё 200 миль и создаём вторую точку.
UPDATE bookings.bonus_accounts SET amount = amount - 200
WHERE account_id = 'Alice';
SAVEPOINT sp2;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9700, Bob = 2000.
-- Списываем ещё 300 миль и создаём третью точку.
UPDATE bookings.bonus_accounts SET amount = amount - 300
WHERE account_id = 'Alice';
SAVEPOINT sp3;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9400, Bob = 2000.
-- Откат к первой точке удаляет sp2 и sp3.
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9900, Bob = 2000.
-- Намеренная ошибка 3B001: sp2 больше не существует.
ROLLBACK TO SAVEPOINT sp2;
-- Восстанавливаем прерванную транзакцию через оставшуюся точку.
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9900, Bob = 2000.
-- Намеренная ошибка 3B001: sp3 тоже не существует.
ROLLBACK TO SAVEPOINT sp3;
ROLLBACK TO SAVEPOINT sp1;
SELECT * FROM bookings.bonus_accounts;
-- Alice = 9900, Bob = 2000.
COMMIT;
SELECT * FROM bookings.bonus_accounts;
-- Итог: Alice = 9900, Bob = 2000.
-- Вывод: ROLLBACK TO сохраняет указанную точку, но уничтожает более
-- поздние точки. К оставшейся точке можно откатываться повторно.

-- ==================== 3 ====================
-- Триггер для журналирования изменений. Сессия 1.

-- 3.1. Создание объектов.
-- Удаляем наш триггер только для повторного выполнения задания.
DROP TRIGGER IF EXISTS bonus_accounts_journal ON bookings.bonus_accounts;
TRUNCATE TABLE bookings.bonus_accounts;
INSERT INTO bookings.bonus_accounts (account_id, amount) VALUES
    ('Alice', 10000.00), ('Bob', 2000.00);

CREATE TABLE IF NOT EXISTS bookings.bonus_accounts_jn (
    event_time timestamptz NOT NULL,
    account_id varchar(10) NOT NULL,
    old_amount numeric(10,2),
    new_amount numeric(10,2) NOT NULL
);
-- Очищаем учебный журнал для повторяемости демонстрации.
TRUNCATE TABLE bookings.bonus_accounts_jn;

CREATE OR REPLACE FUNCTION bookings.bonus_accounts_journal_func()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO bookings.bonus_accounts_jn
            (event_time, account_id, old_amount, new_amount)
        VALUES (clock_timestamp(), NEW.account_id, NULL, NEW.amount);
    ELSIF OLD.amount IS DISTINCT FROM NEW.amount THEN
        INSERT INTO bookings.bonus_accounts_jn
            (event_time, account_id, old_amount, new_amount)
        VALUES (clock_timestamp(), NEW.account_id, OLD.amount, NEW.amount);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER bonus_accounts_journal
AFTER INSERT OR UPDATE ON bookings.bonus_accounts
FOR EACH ROW
EXECUTE FUNCTION bookings.bonus_accounts_journal_func();

-- 3.2. Демонстрация.
-- Новый счёт.
INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES ('Charlie', 1000);
-- Изменение существующего счёта.
UPDATE bookings.bonus_accounts SET amount = amount + 500
WHERE account_id = 'Alice';
-- Изменение нового счёта.
UPDATE bookings.bonus_accounts SET amount = amount - 200
WHERE account_id = 'Charlie';

SELECT * FROM bookings.bonus_accounts ORDER BY account_id;
-- Alice = 10500, Bob = 2000, Charlie = 800.
SELECT * FROM bookings.bonus_accounts_jn ORDER BY event_time;
-- Ожидаемые записи (время зависит от запуска):
-- Charlie: NULL -> 1000
-- Alice: 10000 -> 10500
-- Charlie: 1000 -> 800

-- Проверяем UPDATE без изменения баланса.
UPDATE bookings.bonus_accounts SET amount = amount WHERE account_id = 'Bob';
SELECT * FROM bookings.bonus_accounts_jn ORDER BY event_time;
-- По-прежнему три записи.
-- Вывод: для INSERT старый баланс отсутствует (NULL), для UPDATE
-- записываются старое и новое значения, только если баланс изменился.
-- clock_timestamp() возвращает фактическое время события.
-- Журнал изменяется в той же транзакции, что и счёт, поэтому ROLLBACK
-- отменяет и изменение баланса, и соответствующую запись в журнале.
