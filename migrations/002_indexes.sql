-- Індекси під реальні запити: меню, замовлення клієнта, аналітика, склад.

CREATE INDEX idx_addresses_customer_id ON addresses (customer_id);

CREATE UNIQUE INDEX idx_addresses_one_default
    ON addresses (customer_id)
    WHERE is_default;

CREATE INDEX idx_products_category_id ON products (category_id);

CREATE INDEX idx_orders_customer_status ON orders (customer_id, status);

CREATE INDEX idx_orders_status_created ON orders (status, created_at);

CREATE INDEX idx_order_items_product_id ON order_items (product_id);

CREATE INDEX idx_price_history_product_id ON product_price_history (product_id);

CREATE INDEX idx_customers_active ON customers (created_at)
    WHERE deleted_at IS NULL;
