-- Схема сервісу доставки «Смачно».
-- Суми зберігаються в копійках, щоб уникнути похибок дробових грошей.

CREATE TABLE IF NOT EXISTS schema_migrations (
    filename VARCHAR(255) PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    phone VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ NULL,
    CONSTRAINT customers_email_nonempty CHECK (
        length(btrim(email)) >= 3 AND position('@' IN email) > 1
    ),
    CONSTRAINT customers_phone_nonempty CHECK (length(btrim(phone)) >= 10),
    CONSTRAINT customers_name_nonempty CHECK (length(btrim(full_name)) > 0)
);

CREATE TABLE addresses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    city VARCHAR(100) NOT NULL,
    street VARCHAR(200) NOT NULL,
    building VARCHAR(20) NOT NULL,
    apartment VARCHAR(20) NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT addresses_city_nonempty CHECK (length(btrim(city)) > 0),
    CONSTRAINT addresses_street_nonempty CHECK (length(btrim(street)) > 0),
    CONSTRAINT addresses_building_nonempty CHECK (length(btrim(building)) > 0)
);

CREATE TABLE categories (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NULL,
    CONSTRAINT categories_name_nonempty CHECK (length(btrim(name)) > 0)
);

CREATE TABLE products (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id BIGINT NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    name VARCHAR(200) NOT NULL,
    name_key VARCHAR(200) NOT NULL,
    description TEXT NULL,
    price_cents INTEGER NOT NULL,
    stock_quantity INTEGER NOT NULL,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT products_name_nonempty CHECK (length(btrim(name)) > 0),
    CONSTRAINT products_name_key_nonempty CHECK (length(name_key) > 0),
    CONSTRAINT products_price_positive CHECK (price_cents > 0),
    CONSTRAINT products_stock_nonnegative CHECK (stock_quantity >= 0),
    CONSTRAINT products_version_positive CHECK (version >= 1)
);

CREATE TABLE product_price_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products (id) ON DELETE CASCADE,
    old_price_cents INTEGER NOT NULL,
    new_price_cents INTEGER NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT price_history_old_positive CHECK (old_price_cents > 0),
    CONSTRAINT price_history_new_positive CHECK (new_price_cents > 0)
);

CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    address_id BIGINT NOT NULL REFERENCES addresses (id) ON DELETE RESTRICT,
    status VARCHAR(20) NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT orders_status_check CHECK (
        status IN (
            'draft',
            'confirmed',
            'preparing',
            'delivering',
            'completed',
            'cancelled'
        )
    ),
    CONSTRAINT orders_version_positive CHECK (version >= 1)
);

CREATE TABLE order_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    product_id BIGINT NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    CONSTRAINT order_items_quantity_positive CHECK (quantity > 0),
    CONSTRAINT order_items_price_positive CHECK (unit_price_cents > 0),
    CONSTRAINT order_items_unique_product UNIQUE (order_id, product_id)
);
