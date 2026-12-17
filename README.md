# tennis-tournament

Скаффолд web-приложения для организации теннисных турниров.

**Стек:** Django 5 + DRF · React 19 + Vite (TypeScript) · PostgreSQL 16 (Docker).

## Структура

```
tennis-tournament/
├── docker-compose.yml     # postgres 16
├── .env.example
├── backend/               # Django + DRF
└── frontend/              # Vite + React + TS
```

## Порты

| Сервис         | Порт |
|----------------|------|
| PostgreSQL     | 5432 |
| Django         | 8000 |
| Vite dev server| 5174 |

## Первый запуск

```bash
cp .env.example .env
docker compose up -d db

# backend
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000

# frontend (в другом терминале)
cd frontend
npm install
npm run dev
```

Открыть http://localhost:5174/ — на странице должен появиться ответ `/api/ping/` вида `{"status":"ok","db":1}`.

## Ежедневный запуск

```bash
docker compose up -d db
(cd backend && source .venv/bin/activate && python manage.py runserver 8000) &
(cd frontend && npm run dev)
```

## Остановка

```bash
# Ctrl+C в терминалах с runserver и vite
docker compose down       # данные БД сохраняются в volume postgres_data
docker compose down -v    # полный сброс БД
```

## Передача проекта и базы другому разработчику

В репозитории есть код, миграции и JSON с игроками (`backend/core/data/ntrp_players.json`),
поэтому игроков с очками/NTRP/городом можно восстановить командой:

```bash
cd backend
python manage.py migrate
python manage.py seed_players          # 203 игрока + аккаунты, пароль Tennis2026!
```

Если нужно отдать **текущее состояние базы** (турниры, заявки, матчи, сетки), передайте
файл `tennis_dump.sql` вне git (он в `.gitignore`, т.к. содержит персональные данные)
и восстановите так:

```powershell
docker compose up -d db
docker cp tennis_dump.sql tennis_db:/tmp/tennis_dump.sql
docker exec tennis_db psql -U tennis -d tennis -f /tmp/tennis_dump.sql
```

Дамп содержит схему и данные с `DROP ... IF EXISTS`, поэтому применять его нужно
на пустую или одноразовую базу. После восстановления `migrate` не обязателен, но
безопасен.

## Production в Amvera

Проект собирается одним Docker-образом: Vite формирует React-статику, а
Django обслуживает SPA и API через Gunicorn. PostgreSQL создается в Amvera
как отдельный управляемый сервис.

В настройках приложения задайте переменные:

```text
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<случайная строка длиной не менее 50 символов>
DJANGO_ALLOWED_HOSTS=<домен приложения без https://>
POSTGRES_DB=<имя базы>
POSTGRES_USER=<пользователь>
POSTGRES_PASSWORD=<пароль>
POSTGRES_HOST=<внутренний rw-домен PostgreSQL>
POSTGRES_PORT=5432
```

`DJANGO_SECRET_KEY` и `POSTGRES_PASSWORD` следует хранить в секретах Amvera.
Для принудительного HTTPS можно дополнительно задать:

```text
DJANGO_SECURE_SSL_REDIRECT=1
DJANGO_SECURE_HSTS_SECONDS=31536000
```

HSTS включайте только после проверки HTTPS и домена. При каждом старте
контейнер выполняет миграции, `fetch_media`, `collectstatic`, затем запускает
Gunicorn на порту 8000.

Фото турниров лежат в `backend/media`. В `amvera.yml` задано постоянное
хранилище:

```yaml
run:
  containerPort: 8000
  persistenceMount: /app/backend/media
```

Если хранилище пустое, `python manage.py fetch_media` скачивает 118 файлов
из Git LFS (`media_manifest.json`) с `media.githubusercontent.com`. На чистом
контейнере это занимает около двух минут — сайт в это время отдаёт `503`.
Файлы можно также загрузить вручную в Amvera → Data → `tournaments/photos`.
Проверка: `https://<домен>/media/tournaments/photos/kubok-8-marta-1.jpg`.

Полный SQL-дамп базы восстанавливается через временный внешний домен
PostgreSQL (Amvera → PostgreSQL → «Домены»). После восстановления внешний
домен нужно выключить: приложение ходит на внутренний `cnpg-tournamentdb-rw`.
Дамп снимайте только внутри контейнера (`pg_dump -f /tmp/...` + `docker cp`):
PowerShell `>` пишет UTF-16 и ломает кириллицу. Перед заливкой в psql 16
удалите строки `\restrict` / `\unrestrict`.

После первого деплоя создайте администратора через консоль:

```bash
python manage.py createsuperuser
```

## Следующие шаги

- Доменные модели: `Tournament`, `Player`, `Match`, `Bracket`, `Rating`.
- Авторизация (Django auth / JWT).
- UI-фреймворк на фронте (Tailwind / MUI).
