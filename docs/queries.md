# Аналітичні запити

Текст запитів лежить у `src/smachno/queries.py`. У код він потрапляє через `sqlalchemy.text` зі зв'язаними параметрами. Нижче той самий SQL.

Усі три запити дивляться лише на `status = 'completed'`. Чернетки і скасовані замовлення у виторг не входять. Деактивований клієнт у третьому запиті лишається: його гроші кухня вже отримала.

Приклад нижче знятий з демо-даних (`python -m smachno seed`, потім `python -m smachno report all`).

## Запит 1. Виторг за категорією і місяцем

Бізнес-питання: скільки завершених замовлень і який виторг дав кожен розділ меню в кожному місяці, якщо відкинути місяці слабші за 100 грн?

```sql
SELECT
    c.name AS category,
    DATE_TRUNC('month', o.created_at) AS month,
    COUNT(DISTINCT o.id) AS order_count,
    SUM(oi.quantity * oi.unit_price_cents) AS total_revenue_cents
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
JOIN categories c ON c.id = p.category_id
WHERE o.status = 'completed'
GROUP BY c.name, DATE_TRUNC('month', o.created_at)
HAVING SUM(oi.quantity * oi.unit_price_cents) > :min_revenue_cents
ORDER BY month DESC, total_revenue_cents DESC
```

Що відбувається:

- чотири таблиці: замовлення, позиції, страви, категорії;
- `COUNT(DISTINCT o.id)` рахує замовлення, у якому була страва цієї категорії, один раз, навіть якщо в ньому дві піци;
- сума бере `unit_price_cents` з позиції, а не поточний прайс;
- `HAVING` відсікає групи після агрегації. Поріг за замовчуванням — 100 грн (`10000` копійок);
- сортування від свіжого місяця до старішого, а всередині місяця від більшого виторгу.

`order_count` може повторити одне замовлення у двох категоріях, якщо в ньому були і піца, і напій. Для питання «скільки замовлень торкнулись категорії» це правильна відповідь. Складати ці лічильники в загальну кількість замовлень не можна.

### Приклад виводу

SQL повертає копійки. У таблиці нижче ті самі суми в гривнях, як їх друкує `python -m smachno report revenue`.

| Категорія | Місяць | Замовлення | Виторг, грн |
| --- | --- | --- | --- |
| Піца | 2026-12 | 4 | 1642.00 |
| Суші | 2026-12 | 3 | 1446.00 |
| Напої | 2026-12 | 4 | 736.00 |
| Бургери | 2026-12 | 1 | 398.00 |
| Піца | 2026-11 | 2 | 965.00 |
| Бургери | 2026-11 | 3 | 935.00 |
| Суші | 2026-11 | 1 | 688.00 |
| Напої | 2026-11 | 2 | 135.00 |
| Суші | 2026-10 | 2 | 1276.00 |
| Піца | 2026-10 | 3 | 1025.00 |
| Бургери | 2026-10 | 1 | 557.00 |
| Напої | 2026-10 | 4 | 184.00 |

## Запит 2. Топ-3 страви в категорії

Бізнес-питання: які страви тримають кожен розділ меню, якщо ранжувати їх за виручкою?

```sql
WITH product_sales AS (
    SELECT
        p.id AS product_id,
        p.name AS product_name,
        c.name AS category,
        SUM(oi.quantity) AS units_sold,
        SUM(oi.quantity * oi.unit_price_cents) AS total_sales_cents,
        ROW_NUMBER() OVER (
            PARTITION BY p.category_id
            ORDER BY SUM(oi.quantity * oi.unit_price_cents) DESC, p.id
        ) AS rank_in_category
    FROM products p
    JOIN categories c ON c.id = p.category_id
    JOIN order_items oi ON oi.product_id = p.id
    JOIN orders o ON o.id = oi.order_id
    WHERE o.status = 'completed'
    GROUP BY p.id, p.name, c.name, p.category_id
)
SELECT
    product_id,
    product_name,
    category,
    units_sold,
    total_sales_cents,
    rank_in_category
FROM product_sales
WHERE rank_in_category <= :top_n
ORDER BY category, rank_in_category
```

Що відбувається:

- CTE спочатку рахує продажі кожної страви;
- віконна `ROW_NUMBER` нумерує страви всередині категорії. Другий ключ сортування — `p.id`, тож нічия не стрибає між запусками;
- зовнішній запит залишає місця `1..3`. Якщо в категорії лише дві страви, обидві потрапляють у відповідь.

Кола в цьому звіті дає 810 грн за 18 порцій, тобто 45 грн за порцію. Після завантаження демо-даних ціну Коли піднято до 49 грн, але старі позиції лишились по 45. Звіт читає ціну продажу, не поточний прайс.

### Приклад виводу

| Категорія | Місце | Страва | Порції | Виторг, грн |
| --- | --- | --- | --- | --- |
| Бургери | 1 | Чізбургер | 5 | 995.00 |
| Бургери | 2 | Класичний | 5 | 895.00 |
| Напої | 1 | Кола | 18 | 810.00 |
| Напої | 2 | Лимонад | 5 | 245.00 |
| Піца | 1 | Маргарита | 9 | 1701.00 |
| Піца | 2 | Пепероні | 5 | 1095.00 |
| Піца | 3 | Гавайська | 4 | 836.00 |
| Суші | 1 | Філадельфія | 5 | 1745.00 |
| Суші | 2 | Каліфорнія | 3 | 867.00 |
| Суші | 3 | Дракон | 2 | 798.00 |

## Запит 3. Цінність клієнта

Бізнес-питання: хто з клієнтів уже приніс більше ніж 100 грн, як довго він з нами і до якого сегмента належить?

```sql
WITH customer_stats AS (
    SELECT
        cu.id AS customer_id,
        cu.full_name,
        COUNT(DISTINCT o.id) AS order_count,
        SUM(oi.quantity * oi.unit_price_cents) AS total_spent_cents,
        MIN(o.created_at) AS first_order,
        MAX(o.created_at) AS last_order
    FROM customers cu
    JOIN orders o ON o.customer_id = cu.id
    JOIN order_items oi ON oi.order_id = o.id
    WHERE o.status = 'completed'
    GROUP BY cu.id, cu.full_name
)
SELECT
    customer_id,
    full_name,
    order_count,
    total_spent_cents,
    first_order,
    last_order,
    ((last_order AT TIME ZONE 'UTC')::date - (first_order AT TIME ZONE 'UTC')::date)
        AS customer_lifetime_days,
    CASE
        WHEN order_count >= 10 THEN 'VIP'
        WHEN order_count >= 5 THEN 'Regular'
        ELSE 'Occasional'
    END AS customer_tier
FROM customer_stats
WHERE total_spent_cents > :min_spent_cents
ORDER BY total_spent_cents DESC, customer_id
```

Що відбувається:

- CTE збирає частоту, суму і межі історії. Клієнт без завершених замовлень у JOIN не потрапляє;
- різниця дат у UTC дає повну кількість днів. `EXTRACT(DAY FROM interval)` для цього не годиться: з інтервалу «2 місяці 10 днів» він повернув би лише 10;
- сегмент: 10 і більше замовлень — VIP, 5–9 — Regular, решта — Occasional;
- поріг суми відсікає дрібні чеки вже після агрегації.

Андрій Бондар у демо-даних деактивований, але в цьому звіті він є. М'яке видалення ховає людину зі списку активних клієнтів і не дає їй створити нове замовлення. Минулі оплати звіт не забуває.

### Приклад виводу

| Клієнт | Замовлення | Витрачено, грн | Днів з першого замовлення | Сегмент |
| --- | --- | --- | --- | --- |
| Олена Коваленко | 10 | 6468.00 | 70 | VIP |
| Ігор Мельник | 5 | 2509.00 | 66 | Regular |
| Андрій Бондар | 2 | 612.00 | 45 | Occasional |
| Марія Шевченко | 1 | 398.00 | 0 | Occasional |
