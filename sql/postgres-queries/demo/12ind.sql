-- Сессия 1
CREATE TABLE IF NOT EXISTS bookings.bonus_accounts (
    account_id VARCHAR(10) PRIMARY KEY,
    amount NUMERIC(10, 2) NOT NULL CHECK (amount >= 0.0)
);

SELECT
    pg_backend_pid();

--  1
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

-- Сессия 2
SHOW transaction_isolation;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1
START TRANSACTION;

SHOW transaction_isolation;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 1000
WHERE
    account_id = 'Alice';

-- в обеих сессиях
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1: Alice = 9000, Bob = 2000
-- Сессия 2: Alice = 10000, Bob = 2000
-- Сессия 1
UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 1000
WHERE
    account_id = 'Bob';

-- Выполнить SELECT в обеих сессиях
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1: Alice = 9000, Bob = 3000
-- Сессия 2: Alice = 10000, Bob = 2000
-- Сессия 1: отменяем перевод
ROLLBACK;

-- Обе сессии
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10000, Bob = 2000
-- 1. START TRANSACTION начала транзакцию, ROLLBACK завершила её
-- 2. READ COMMITTED при стандартных настройках
-- 3. Ни после какой команды: изменения отменены. При COMMIT вместо
--    ROLLBACK другая сессия с READ COMMITTED увидела бы их новым запросом
-- 4. READ COMMITTED при стандартных настройках. Каждый запрос видит
--    данные, зафиксированные к началу запроса, но не чужие незавершённые
--    изменения. Поэтому вторая сессия не увидела перевод
-- 5. По стандарту SQL READ UNCOMMITTED допускает грязное чтение
--    В PostgreSQL этот уровень работает как READ COMMITTED. Поэтому ни один
--    уровень изоляции postgres не позволяет увидеть чужие незавершённые
--    изменения
--  2
-- 2.1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 100
WHERE
    account_id = 'Alice';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9900, Bob: 2000
SAVEPOINT sp1;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 200
WHERE
    account_id = 'Alice';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9700, Bob: 2000
-- Вторая точка с тем же именем
SAVEPOINT sp1;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 300
WHERE
    account_id = 'Alice';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9400, Bob: 2000
ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9700, Bob: 2000
ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9700, Bob: 2000.
RELEASE SAVEPOINT sp1;

ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice: 9900, Bob: 2000
COMMIT;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Итоговый баланс: Alice: 9900, Bob: 2000
-- 2.2
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 100
WHERE
    account_id = 'Alice';

SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9900, Bob = 2000
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 200
WHERE
    account_id = 'Alice';

SAVEPOINT sp2;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9700, Bob = 2000
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 300
WHERE
    account_id = 'Alice';

SAVEPOINT sp3;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9400, Bob = 2000
ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9900, Bob = 2000
ROLLBACK TO SAVEPOINT sp2;

ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9900, Bob = 2000
ROLLBACK TO SAVEPOINT sp3;

ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9900, Bob = 2000
COMMIT;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Итог: Alice = 9900, Bob = 2000.
-- Вывод: ROLLBACK TO сохраняет указанную точку, но уничтожает более
-- поздние точки, к оставшейся точке можно откатываться повторно
--  3
-- 3.1
DROP TRIGGER IF EXISTS bonus_accounts_journal ON bookings.bonus_accounts;

TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

CREATE TABLE IF NOT EXISTS bookings.bonus_accounts_jn (
    event_time TIMESTAMPTZ NOT NULL,
    account_id VARCHAR(10) NOT NULL,
    old_amount NUMERIC(10, 2),
    new_amount NUMERIC(10, 2) NOT NULL
);

TRUNCATE TABLE bookings.bonus_accounts_jn;

CREATE OR REPLACE FUNCTION bookings.bonus_accounts_journal_func ()
    RETURNS TRIGGER
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO bookings.bonus_accounts_jn (event_time, account_id, old_amount, new_amount)
            VALUES (clock_timestamp(), NEW.account_id, NULL, NEW.amount);
    ELSIF OLD.amount IS DISTINCT FROM NEW.amount THEN
        INSERT INTO bookings.bonus_accounts_jn (event_time, account_id, old_amount, new_amount)
            VALUES (clock_timestamp(), NEW.account_id, OLD.amount, NEW.amount);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER bonus_accounts_journal
    AFTER INSERT OR UPDATE ON bookings.bonus_accounts
    FOR EACH ROW
    EXECUTE FUNCTION bookings.bonus_accounts_journal_func ();

-- 3.2
INSERT INTO bookings.bonus_accounts (account_id, amount)
    VALUES ('Charlie', 1000);

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 500
WHERE
    account_id = 'Alice';

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 200
WHERE
    account_id = 'Charlie';

SELECT
    *
FROM
    bookings.bonus_accounts
ORDER BY
    account_id;

-- Alice = 10500, Bob = 2000, Charlie = 800
SELECT
    *
FROM
    bookings.bonus_accounts_jn
ORDER BY
    event_time;

-- Charlie: NULL -> 1000
-- Alice: 10000 -> 10500
-- Charlie: 1000 -> 800
UPDATE
    bookings.bonus_accounts
SET
    amount = amount
WHERE
    account_id = 'Bob';

SELECT
    *
FROM
    bookings.bonus_accounts_jn
ORDER BY
    event_time;

