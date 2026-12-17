# Смачно

Сервіс доставки їжі: меню, склад, адреси, замовлення і аналітика продажів.

Курсова робота з баз даних. Автор: **Бенедюк Руслан**, група **ІМ-54**. Проєкт індивідуальний.

## Технології

- Python 3.12 (у Docker) / 3.11+
- PostgreSQL 16
- SQLAlchemy 2
- pytest 8
- Docker Compose

Пароль `smachno` у `docker-compose.yml` призначений лише для локального запуску.

## Запуск

```bash
docker compose up -d db
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m smachno migrate
python -m smachno seed
python -m smachno report all
```

Якщо `python3 -m venv` падає на `ensurepip`, залежності ставить `uv`:

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

Контейнер додатку застосовує міграції, заповнює демо-дані і друкує звіти:

```bash
docker compose up --build app
```

Повторний `seed` нічого не перезаписує. Щоб зібрати дані наново:

```bash
python -m smachno seed --reset
```

Повне скидання тому PostgreSQL:

```bash
docker compose down -v
```

## Тести

Тести ходять в окрему базу `smachno_test`. Її створює `docker/initdb` на першому старті тома, а якщо тому вже існує — саме підключення перед тестами.

```bash
pytest
pytest test/integration/test_place_order.py
pytest test/unit/test_domain.py
```

## Структура

```
src/smachno/models/          таблиці SQLAlchemy
src/smachno/repositories/    SELECT, блокування рядків, аналітичний SQL
src/smachno/services/        транзакції і правила
src/smachno/domain.py        розрахунки і переходи статусів без бази
src/smachno/queries.py       текст аналітичних запитів
migrations/                  схема і індекси
test/unit/                   модульні тести
test/integration/            тести проти PostgreSQL
docs/                        схема, запити, архітектура
```

Бізнес-правила не стоять у репозиторіях. Кожен публічний метод сервісу сам фіксує успішну транзакцію або відкочує її.

## Що покриває вимоги курсової

| Вимога | Де реалізовано |
| --- | --- |
| Створення кількох сутностей в одній транзакції | `register_customer` (клієнт + адреса), `place_order` (замовлення + позиції + склад) |
| Оновлення з оптимістичним блокуванням | `update_order_status`, `change_product_price` (колонка `version`) |
| Жорстке видалення | `delete_draft_order`, позиції зникають через `ON DELETE CASCADE` |
| М'яке видалення | `deactivate_customer` ставить `deleted_at` |
| Прості SELECT | меню з фільтром, сортуванням і пагінацією; пошук; замовлення з JOIN на клієнта; активні клієнти |
| Аналітика | виторг за місяць і категорією, топ страв, цінність клієнтів |
| Інтеграційні тести | створення, оновлення, видалення, відкат, гонка версій, аналітика |

## Приклад

```python
from smachno.db import session_scope
from smachno.services.customer_service import register_customer
from smachno.services.order_service import ItemRequest, place_order

with session_scope() as session:
    customer = register_customer(
        session,
        email="olena@example.com",
        full_name="Олена Коваленко",
        phone="+380501111111",
        city="Київ",
        street="Саксаганського",
        building="12",
        apartment="8",
    )
    order = place_order(
        session,
        customer.id,
        customer.addresses[0].id,
        [ItemRequest(product_id=1, quantity=2)],
    )
    print(order.id, order.status, order.total_cents)
```

`total_cents` не зберігається в таблиці `orders`. Сума рахується з позицій, бо інакше це похідне поле.

Статуси замовлення: `draft → confirmed → preparing → delivering → completed`. Скасувати можна все, крім `completed` і вже `cancelled`. Чернетка не тримає склад. Підтверджене, готується і в дорозі — тримають, і скасування повертає порції.

Деталі схеми: [docs/schema.md](docs/schema.md). Запити: [docs/queries.md](docs/queries.md). Транзакції і блокування: [docs/architecture.md](docs/architecture.md).
