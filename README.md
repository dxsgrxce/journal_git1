# Электронный журнал (PostgreSQL)

Приложение на Flask, работающее с PostgreSQL через `psycopg2`.

## Параметры подключения

По умолчанию:

- `PGHOST=localhost`
- `PGPORT=5432`
- `PGDATABASE=journal`
- `PGUSER=postgres`
- `PGPASSWORD=admin`

Любой параметр можно переопределить переменной окружения.

## Запуск

```powershell
# из папки проекта
.\venv\Scripts\python.exe init_db.py   # создаст БД journal, таблицы и начальные данные
.\venv\Scripts\python.exe add.py       # запустит приложение на http://127.0.0.1:5000
```

`init_db_pg.py` оставлен как совместимая обёртка над `init_db.py`.

## Тестовые пользователи

| Логин     | Пароль      | Роль                 |
|-----------|-------------|----------------------|
| `teacher` | `teacher123`| учитель              |
| `ivanov`  | `student123`| ученик               |
| `klassruk`| `homeroom123`| классный руководитель |
