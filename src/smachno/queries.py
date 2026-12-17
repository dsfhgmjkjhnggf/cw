"""Аналітичний SQL. Параметри зв'язуються через SQLAlchemy, без конкатенації."""

MONTHLY_REVENUE_SQL = """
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
"""

TOP_PRODUCTS_SQL = """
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
"""

CUSTOMER_VALUE_SQL = """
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
"""

DEFAULT_MIN_REVENUE_CENTS = 10_000
DEFAULT_MIN_SPENT_CENTS = 10_000
DEFAULT_TOP_N = 3
