# Схема бази «Смачно»

Сім таблиць предметної області і службова `schema_migrations`. Гроші скрізь у копійках (`INTEGER`), щоб суми в SQL лишались точними.

## Діаграма

```mermaid
erDiagram
    customers ||--o{ addresses : has
    customers ||--o{ orders : places
    addresses ||--o{ orders : delivers_to
    categories ||--o{ products : groups
    products ||--o{ order_items : sold_as
    products ||--o{ product_price_history : reprices
    orders ||--|{ order_items : contains

    customers {
        bigint id PK
        varchar email UK
        varchar full_name
        varchar phone
        timestamptz deleted_at
    }
    addresses {
        bigint id PK
        bigint customer_id FK
        boolean is_default
    }
    categories {
        bigint id PK
        varchar name UK
    }
    products {
        bigint id PK
        bigint category_id FK
        int price_cents
        int stock_quantity
        int version
    }
    product_price_history {
        bigint id PK
        bigint product_id FK
        int old_price_cents
        int new_price_cents
    }
    orders {
        bigint id PK
        bigint customer_id FK
        bigint address_id FK
        varchar status
        int version
    }
    order_items {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        int unit_price_cents
    }
```

## Таблиця `customers`

Призначення: облікові записи клієнтів. Рядок не стирається, бо старі замовлення мають на кого посилатися.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| email | VARCHAR(255) | UNIQUE, NOT NULL | Вхід і унікальність клієнта |
| full_name | VARCHAR(200) | NOT NULL | Ім'я для доставки і звітів |
| phone | VARCHAR(32) | NOT NULL | Телефон кур'єра |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час реєстрації |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час останньої зміни |
| deleted_at | TIMESTAMPTZ | NULL | Мітка м'якого видалення |

CHECK: email містить `@` не на першій позиції, телефон не коротший за 10 символів, ім'я не порожнє.

Зв'язки: один-до-багатьох з `addresses` і з `orders`. Видалення клієнта фізично заборонене (`ON DELETE RESTRICT`), якщо в нього є адреса або замовлення.

## Таблиця `addresses`

Призначення: куди везти замовлення. Адреса відділена від клієнта, бо адрес може бути кілька.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| customer_id | BIGINT | NOT NULL, FK → customers | Власник |
| city | VARCHAR(100) | NOT NULL | Місто |
| street | VARCHAR(200) | NOT NULL | Вулиця |
| building | VARCHAR(20) | NOT NULL | Будинок |
| apartment | VARCHAR(20) | NULL | Квартира |
| is_default | BOOLEAN | NOT NULL, DEFAULT FALSE | Адреса за замовчуванням |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час додавання |

CHECK: місто, вулиця і будинок не порожні після `btrim`.

## Таблиця `categories`

Призначення: розділи меню. Назва категорії не залежить від страви, тому це окрема таблиця, а не рядок у `products`.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| name | VARCHAR(100) | UNIQUE, NOT NULL | Назва розділу |
| description | TEXT | NULL | Короткий опис |

## Таблиця `products`

Призначення: страва, її поточна ціна і залишок на кухні. Одна кухня, тому залишок лежить на страві, а не в окремому складі.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| category_id | BIGINT | NOT NULL, FK → categories | Розділ меню |
| name | VARCHAR(200) | NOT NULL | Назва страви |
| name_key | VARCHAR(200) | NOT NULL | `name.casefold()` для пошуку. Окремо від локалі бази, щоб «кола» знаходила «Колу» |
| description | TEXT | NULL | Склад |
| price_cents | INTEGER | NOT NULL | Поточна ціна в копійках |
| stock_quantity | INTEGER | NOT NULL | Порції на кухні |
| is_available | BOOLEAN | NOT NULL, DEFAULT TRUE | Чи можна замовляти |
| version | INTEGER | NOT NULL, DEFAULT 1 | Версія для оптимістичного блокування |
| created_at | TIMESTAMPTZ | NOT NULL | Час створення |
| updated_at | TIMESTAMPTZ | NOT NULL | Час зміни ціни або залишку |

CHECK: ціна додатна, залишок не від'ємний, версія не менша за 1, назва не порожня.

`version` зростає і коли змінюється ціна, і коли замовлення списує залишок. Застарілий клієнт не перезапише чужу зміну.

## Таблиця `product_price_history`

Призначення: журнал зміни ціни. Поточна ціна лишається на `products`, бо оформлення замовлення читає її постійно. Журнал зберігає факт зміни, а не замінює поточну ціну.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| product_id | BIGINT | NOT NULL, FK → products, ON DELETE CASCADE | Страва |
| old_price_cents | INTEGER | NOT NULL | Ціна до зміни |
| new_price_cents | INTEGER | NOT NULL | Ціна після зміни |
| changed_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Коли змінили |

CHECK: обидві ціни додатні.

## Таблиця `orders`

Призначення: доставка. Сума замовлення в таблиці не зберігається: вона виводиться з `order_items`, інакше її довелось би підтримувати другим джерелом правди.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| customer_id | BIGINT | NOT NULL, FK → customers | Хто замовив |
| address_id | BIGINT | NOT NULL, FK → addresses | Куди везти |
| status | VARCHAR(20) | NOT NULL | draft, confirmed, preparing, delivering, completed, cancelled |
| version | INTEGER | NOT NULL, DEFAULT 1 | Версія рядка |
| created_at | TIMESTAMPTZ | NOT NULL | Час створення. Аналітика групує за ним |
| updated_at | TIMESTAMPTZ | NOT NULL | Час останньої зміни статусу |

CHECK: статус лише з цього списку, версія не менша за 1.

Чернетка (`draft`) не списує склад і її можна видалити фізично. `confirmed`, `preparing` і `delivering` тримають порції. `completed` уже відданий клієнту, скасувати його не можна.

## Таблиця `order_items`

Призначення: позиція замовлення. `unit_price_cents` — ціна в момент продажу, а не посилання на поточну ціну страви. Після зміни прайсу старі чеки не перераховуються.

| Стовпець | Тип | Обмеження | Опис |
| --- | --- | --- | --- |
| id | BIGINT | PRIMARY KEY, IDENTITY | Ідентифікатор |
| order_id | BIGINT | NOT NULL, FK → orders, ON DELETE CASCADE | Замовлення |
| product_id | BIGINT | NOT NULL, FK → products, ON DELETE RESTRICT | Страва |
| quantity | INTEGER | NOT NULL | Порції |
| unit_price_cents | INTEGER | NOT NULL | Ціна однієї порції на момент продажу |

CHECK: кількість і ціна додатні. UNIQUE (`order_id`, `product_id`): одна страва входить у замовлення одним рядком.

Страву, яка вже є в замовленні, видалити не можна. Разом із чернеткою позиції зникають каскадом.

## Індекси

| Індекс | Навіщо |
| --- | --- |
| UNIQUE на `customers.email` | Пошук під час реєстрації і заборона дублікатів |
| `idx_addresses_customer_id` | Адреси одного клієнта |
| `idx_addresses_one_default` | Не більше однієї адреси за замовчуванням на клієнта. Частковий UNIQUE, умова `WHERE is_default` |
| `idx_products_category_id` | Меню розділу |
| `idx_orders_customer_status` | Замовлення клієнта у певному статусі |
| `idx_orders_status_created` | Списки за статусом і місячна аналітика |
| `idx_order_items_product_id` | Продажі страви. Пара (`order_id`, `product_id`) уже індексує позиції одного замовлення |
| `idx_price_history_product_id` | Історія ціни страви |
| `idx_customers_active` | Активні клієнти за датою реєстрації. Частковий індекс `WHERE deleted_at IS NULL` |

## Нормалізація

Схема в третій нормальній формі.

- Поля клієнта залежать лише від клієнта. Адреси винесені, бо їх багато.
- Категорія не повторюється текстом у кожній страві.
- Позиція замовлення залежить від пари «замовлення + страва». Ціна на рядку залежить від цього продажу, а не від поточного прайсу, тому це не транзитивна залежність від `products.price_cents`.
- Сума замовлення не зберігається.

Компроміси два, обидва навмисні.

Поточна ціна лежить і на `products`, і як `new_price_cents` останнього рядка історії. Історія — журнал подій. Оформлення замовлення читає одну колонку, а не шукає останній запис журналу. Журнал пишеться в тій самій транзакції, що й зміна ціни.

`name_key` повторює назву після `casefold()`. Пошук порівнює вже нормалізований рядок і не залежить від локалі PostgreSQL. Поле пишеться разом із `name` і окремо не редагується.

М'яке видалення клієнта не ламає зовнішні ключі: рядок залишається, нові замовлення сервіс не приймає, бо читає клієнтів з `deleted_at IS NULL`.
