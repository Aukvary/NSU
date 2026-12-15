-- Сессия 1
CREATE TABLE IF NOT EXISTS bookings.bonus_accounts (
    account_id VARCHAR(10) PRIMARY KEY,
    amount NUMERIC(10, 2) NOT NULL CHECK (amount >= 0.0)
);

TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

SELECT
    pg_backend_pid() AS backend_pid,
    current_database() AS database_name,
    CURRENT_USER AS username,
    inet_client_addr() AS client_addr,
    inet_client_port() AS client_port,
    inet_server_addr() AS server_addr,
    inet_server_port() AS server_port;

-- Сессия 2: Alice = 10000, Bob = 2000
SELECT
    *
FROM
    bookings.bonus_accounts;

--  1
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

SHOW transaction_isolation;

-- Обе сессии: начальный баланс
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1: списание
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 1000
WHERE
    account_id = 'Alice';

-- Обе сессии
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1: Alice = 9000, Bob = 2000
-- Сессия 2: Alice = 10000, Bob = 2000
-- Сессия 1: зачисление
UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 1000
WHERE
    account_id = 'Bob';

-- Обе сессии
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 1: Alice = 9000, Bob = 3000
-- Сессия 2: Alice = 10000, Bob = 2000
-- Сессия 1
COMMIT;

-- Обе сессии
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9000, Bob = 3000 в обеих сессиях
-- При READ COMMITTED изменения видны другой сессии после COMMIT
--  2
-- SAVEPOINT и ROLLBACK TO. Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 1000
WHERE
    account_id = 'Alice';

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 1000
WHERE
    account_id = 'Bob';

SAVEPOINT sp_after_first_transfer;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9000, Bob = 3000
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 500
WHERE
    account_id = 'Alice';

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 500
WHERE
    account_id = 'Bob';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 8500, Bob = 3500
ROLLBACK TO SAVEPOINT sp_after_first_transfer;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 9000, Bob = 3000
COMMIT;

-- Проверить в обеих сессиях
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Ответы:
-- 1. Одна основная транзакция. SAVEPOINT не начинает независимую транзакцию.
-- 2. После COMMIT при следующем запросе другой сессии с READ COMMITTED.
-- 3. После COMMIT. ROLLBACK TO SAVEPOINT транзакцию не завершает.
--  3
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 1000
WHERE
    account_id = 'Alice';

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 1000
WHERE
    account_id = 'Bob';

SAVEPOINT sp_after_first_transfer;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 500
WHERE
    account_id = 'Alice';

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 500
WHERE
    account_id = 'Bob';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 8500, Bob = 3500
RELEASE SAVEPOINT sp_after_first_transfer;

-- Намеренная ошибка 3B001: точка удалена
ROLLBACK TO SAVEPOINT sp_after_first_transfer;

-- транзакция прервана
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Сессия 2: проверяем состояние первой сессии
SELECT
    pid,
    state,
    xact_start,
    state_change,
    wait_event_type,
    wait_event,
    query
FROM
    pg_stat_activity
WHERE
    usename = CURRENT_USER
ORDER BY
    pid;

-- Сессия 1
-- Сессия 1
COMMIT;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10000, Bob = 2000
-- RELEASE удаляет точку, но не фиксирует изменения
--  4
-- Восстановление прерванной транзакции. Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

BEGIN;
SAVEPOINT sp1;
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 100
WHERE
    account_id = 'Alice';
-- деление на ноль
SELECT
    1 / 0;
SELECT
    *
FROM
    bookings.bonus_accounts;
ROLLBACK TO SAVEPOINT sp1;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Запрос снова работает: Alice = 10000, Bob = 2000
ROLLBACK;

--  5
-- REPEATABLE READ
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SHOW transaction_isolation;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10000, Bob = 2000
-- Сессия 2
START TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE
    bookings.bonus_accounts
SET
    amount = amount + 500
WHERE
    account_id = 'Alice';

COMMIT;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10500, Bob = 2000.
-- Сессия 3
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10500, Bob = 2000.
-- Сессия 1
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10000, Bob = 2000
-- строка уже изменена другой транзакцией
UPDATE
    bookings.bonus_accounts
SET
    amount = amount - 1000
WHERE
    account_id = 'Alice';

ROLLBACK;

SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 10500, Bob = 2000
-- Ответ: можно было создать SAVEPOINT перед UPDATE, затем выполнить
-- ROLLBACK TO SAVEPOINT и продолжить транзакцию. Однако старый снимок
-- останется, и повторный UPDATE конфликтующей строки снова даст ошибку.
-- Для успешного повтора операции нужно начать всю транзакцию заново.
--  6
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = 15000
WHERE
    account_id = 'Alice';

-- Сессия 2
START TRANSACTION;

UPDATE
    bookings.bonus_accounts
SET
    amount = 15000
WHERE
    account_id = 'Bob';

-- Сессия 1
UPDATE
    bookings.bonus_accounts
SET
    amount = 15000
WHERE
    account_id = 'Bob';

-- Сессия 2
UPDATE
    bookings.bonus_accounts
SET
    amount = 15000
WHERE
    account_id = 'Alice';

-- PostgreSQL прервёт одну из транзакций (40P01)
ROLLBACK;

COMMIT;

-- Любая сессия
SELECT
    *
FROM
    bookings.bonus_accounts;

-- Alice = 15000, Bob = 15000
-- Ответ: блокировать строки в одинаковом порядке во всех транзакциях
-- (сначала Alice, затем Bob). При deadlock повторить всю транзакцию
--  7
-- Сессия 1
TRUNCATE TABLE bookings.bonus_accounts;

INSERT INTO bookings.bonus_accounts (account_id, amount)
VALUES
    ('Alice', 10000.00),
    ('Bob', 2000.00);

ALTER TABLE bookings.bonus_accounts
    ADD COLUMN IF NOT EXISTS last_modified_time TIMESTAMP DEFAULT now();

CREATE OR REPLACE FUNCTION bookings.last_modified_time_func ()
    RETURNS TRIGGER
    LANGUAGE plpgsql
    AS $$
BEGIN
    NEW.last_modified_time := now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS bonus_accounts_mod_time ON bookings.bonus_accounts;

CREATE TRIGGER bonus_accounts_mod_time
    BEFORE INSERT OR UPDATE ON bookings.bonus_accounts
    FOR EACH ROW
    EXECUTE FUNCTION bookings.last_modified_time_func ();

SELECT
    *
FROM
    bookings.bonus_accounts;

UPDATE
    bookings.bonus_accounts
SET
    amount = 15000
WHERE
    account_id = 'Alice';

SELECT
    *
FROM
    bookings.bonus_accounts;

-- У Alice изменился баланс и время последнего изменения
INSERT INTO bookings.bonus_accounts (account_id, amount)
    VALUES ('Charlie', 500);

SELECT
    *
FROM
    bookings.bonus_accounts;

-- У Charlie автоматически заполнено время создания
-- now() возвращает время начала транзакции, как в методичке
-- Для фактического времени каждого события внутри транзакции
-- можно использовать clock_timestamp()
