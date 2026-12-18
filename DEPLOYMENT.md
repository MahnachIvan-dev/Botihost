# BotHost v9.9 Resource Guard — Railway (один сервис)

## Архитектура

В этом варианте **BotHost и кассир работают в одном Railway-сервисе**. Railway собирает `Dockerfile`, запускает `python -u bot.py`, а `bot.py` запускает `cashier.py` внутри того же процесса, если `CASHIER_TOKEN` задан и `INTERNAL_CASHIER=on` (или `auto`). Не создавайте второй сервис кассира и не запускайте тот же токен в другом месте. Установите `Replicas = 1`.

## Railway → Variables

Добавьте значения в панели Railway, не создавая и не загружая `.env`:

**Обязательные для BotHost и встроенного кассира:**

- `BOT_TOKEN` — токен главного BotHost от @BotFather.
- `CASHIER_TOKEN` — токен отдельного бота-кассира от @BotFather.
- `OWNER_ID` — числовой Telegram ID владельца.
- `OWNER_USERNAME` — username владельца без `@` (необязательно).
- `SYNC_CHANNEL_ID` — ID приватного канала синхронизации, например `-100...`; это не канал хранения архивов.
- `SYNC_SECRET` — длинный случайный секрет; держите его в секрете.
- `GROQ_API_KEY` — ключ Groq, нужен кассиру для проверки изображений.
- `VERIFIER_BOT` — username кассира без `@`, по умолчанию `BotHostoplatiBot`.
- `INTERNAL_CASHIER=on` — включить кассира внутри сервиса.

**Рекомендуемые ограничения ресурсов:**

- `DATA_DIR=/app/data`
- `MAX_UPLOAD_MB=20`
- `MAX_PROJECT_MB=100`
- `MAX_ZIP_UNCOMPRESSED_MB=100`
- `MAX_ZIP_FILES=500`
- `MAX_ZIP_RATIO=200`
- `MAX_ZIP_DEPTH=12`
- `MAX_TOTAL_BOTS_MB=2048`
- `MIN_FREE_DISK_MB=256`
- `MAX_BOT_LOG_MB=8`
- `BOT_MONITOR_INTERVAL=5`
- `ARCHIVE_COOLDOWN_SECONDS=2`
- `MAX_PARALLEL_STARTS=1`
- `RATE_LIMIT_EVENTS=25`
- `RATE_LIMIT_WINDOW=10`
- `CASHIER_MAX_CONCURRENT_CHECKS=1`
- `CASHIER_IMAGE_SIDE=1600`
- `CASHIER_IMAGE_MAX_BYTES=3500000`
- `CASHIER_RAW_IMAGE_MAX_BYTES=10000000`
- `CASHIER_RATE_EVENTS=20`
- `CASHIER_RATE_WINDOW=10`
- `CASHIER_COOLDOWN_MIN=5`
- `CASHIER_SERVICES=0`
- `GROQ_VISION_MODEL=qwen/qwen3.8-27b` (проверьте доступность модели для вашего ключа)

Не нужно вручную задавать остальные настройки, если не хотите переопределить значения по умолчанию. `BOTHOST_USER_ENV` оставьте `{}`. `BOTHOST_BOT_TOKEN` оставьте пустой, если вам не нужен специальный сценарий передачи токена пользовательским ботам.

## Хранилище

Подключите Railway Volume к пути `/app/data`. В нём находятся SQLite-база, файлы пользовательских проектов и состояние кассира. Без постоянного Volume данные могут потеряться при пересоздании контейнера. Размер Volume должен учитывать лимиты `MAX_TOTAL_BOTS_MB` и запас свободного места.

## Каналы Telegram

Добавьте оба бота в приватный канал синхронизации и выдайте необходимые права. `SYNC_CHANNEL_ID` и `SYNC_SECRET` используются обоими компонентами. `BOT_FILES_STORAGE_CHANNEL_ID` — другой, необязательный канал для хранения файлов; если его не используете, оставьте `0` или не задавайте. `STORAGE_CHANNEL_ID` — альтернативное имя этой же переменной хранения, а не синхронизации.

## Сборка и запуск

- Railway использует `railway.json` и корневой `Dockerfile`.
- Dockerfile устанавливает зависимости из `requirements.txt`, копирует BotHost, кассира и вспомогательные модули, затем выполняет `py_compile` во время сборки, чтобы отсутствующие/сломанные файлы обнаруживались до запуска.
- Установите в Railway одну реплику. Не запускайте `cashier.py` отдельно при `INTERNAL_CASHIER=on`.
- Если сборка всё ещё падает, откройте полный Build Logs: сводка `Deployment failed during the build process` не содержит самой ошибки.

## Изоляция пользовательских ботов через Docker

Пользовательские боты по умолчанию запускаются в отдельных Docker-контейнерах (BOT_RUNTIME=docker), а не как процессы рядом с BotHost. Для каждого бота используется отдельный контейнер с именем bothost-userbot-ID.

Контейнер получает только bind-mount каталога своего проекта в /workspace; каталог базы BotHost, соседние проекты, домашняя папка компьютера и Docker socket внутрь контейнера не передаются. Корневая файловая система контейнера read-only, /tmp — отдельный ограниченный tmpfs. Снимаются Linux capabilities, включается no-new-privileges, задаются лимиты памяти, CPU и числа процессов. Токены и переменные BotHost не передаются; в контейнер попадают только переменные конкретного пользовательского бота.

**Обязательное требование:** Docker Engine должен быть установлен и запущен на той машине, где работает BotHost, а команда docker должна быть доступна в PATH. BotHost автоматически соберёт образ из Dockerfile.bot-runtime при первом запуске пользовательского бота. Если Docker недоступен, запуск завершится ошибкой — небезопасного автоматического запуска на хосте нет.

### Локальный Windows

1. Для запуска только своих доверенных проектов Docker Desktop не требуется: BotHost автоматически выбирает BOT_RUNTIME=process на Windows, если переменная не задана.
2. В .env укажи DATA_DIR=./data. Если там уже есть BOT_RUNTIME=docker, замени его на BOT_RUNTIME=process.
3. При первом запуске каждого проекта BotHost создаёт отдельное .venv и устанавливает зависимости из requirements*.txt.
4. Если нужно запускать чужие/недоверенные проекты, используй Docker Desktop с WSL 2: включи виртуализацию и установи Docker Engine, затем укажи BOT_RUNTIME=docker и проверь docker version и docker info.
5. Важно: process не изолирует код ботов от файлов Windows и подходит только для собственных/доверенных проектов. Для публичного хостинга чужих ботов используй Docker.

### Linux VPS

Установи и запусти Docker Engine на VPS. Пользователь, от имени которого работает BotHost, должен иметь право обращаться к Docker daemon. Учти: доступ к Docker daemon практически равен root-доступу к VPS, поэтому BotHost и его административный аккаунт должны быть защищены. Не монтируй /var/run/docker.sock внутрь пользовательских контейнеров.

### Docker-параметры

- BOT_DOCKER_IMAGE=bothost-userbot:py312 — имя runtime-образа.
- BOT_DOCKER_NETWORK=bridge — сеть контейнера. Telegram-ботам нужен исходящий доступ в интернет. Стандартная bridge-сеть не является фильтром исходящего трафика.
- BOT_CONTAINER_MEMORY=256m — лимит RAM одного бота.
- BOT_CONTAINER_CPUS=0.5 — лимит CPU одного бота.
- BOT_CONTAINER_PIDS=128 — максимум процессов/потоков.
- BOT_DATA_HOST_PATH — только если BotHost работает внутри контейнера, а Docker daemon находится на хосте. Это абсолютный путь к тому же каталогу данных, видимый Docker daemon; его нужно правильно смонтировать. Для обычного запуска BotHost непосредственно на Windows/Linux оставь пустым.

Docker isolation reduces access to host files, but it is not a perfect security boundary against kernel/Docker vulnerabilities or unsafe daemon configuration. Do not mount the host filesystem, secrets, Docker socket, or other users' data into user containers. For a public multi-tenant service, consider dedicated VMs or stronger sandboxing (for example gVisor/Firecracker), egress filtering, image scanning, and security monitoring.

Лимиты снижают риск перегрузки, но не гарантируют отсутствие OOM: учитывай суммарные лимиты всех одновременно работающих контейнеров. Не используй BOT_RUNTIME=process для недоверенных проектов: этот режим запускает код напрямую на хосте и оставлен только для отладки старых установок.
## Интеграция с ботом заказов (скриншоты через кассира)

Для заявок формата `/payment_request UID PLAN ORDER_NUMBER` с дополнительной строкой
`ORDER_ID=...` кассир теперь показывает пользователю кнопку оплаты и запускает
обычный сценарий проверки двух скриншотов. Идентификатор `PLAN` должен быть описан
в переменной Railway `CASHIER_ORDER_PLANS_JSON`. Пример (замени `PLAN1` на точный
код тарифа, который администратор вводит в боте заказов):

```json
{"PLAN1":{"name":"Оплата заказа","stars":15,"days":1,"kind":"bot","emoji":"💳"}}
```

`stars` — стоимость, которую кассир использует при проверке скриншота. Установи
одинаковый `SYNC_CHANNEL_ID` и `SYNC_SECRET` у кассира и бота заказов. В боте
заказов оставь `VERIFY_PAYMENT_SIGNATURE=1`. Для этой интеграции кассир отправляет
результат с HMAC в формате, который проверяет существующий бот заказов; его код
менять не требуется. Не добавляй `ORDER_ID`-заявки в публичный канал: используй
только закрытый канал синхронизации, куда писать могут только доверенные боты/
администраторы.

## Диагностика падений хоста

При старте `sitecustomize.py` автоматически включает вывод в Railway Logs и ротационный файл `bothost-runtime.log` в `DATA_DIR` (по умолчанию `/app/data`). Хранятся текущий файл и до 3 архивов; по умолчанию каждый ограничен 10 MiB. Для изменения добавьте `MAX_HOST_LOG_MB=10` (число MiB) и при необходимости `LOG_LEVEL=INFO` в Railway Variables. Если `/app/data` недоступен, лог переключается на `/tmp/bothost-runtime.log` — он временный и пропадёт при пересоздании контейнера. Для сохранения лог-файла подключите Railway Volume к `/app/data`.

Файл помогает диагностировать Python-исключения и запуск потоков, но не может сохранить traceback при принудительном завершении контейнера из-за OOM/SIGKILL: в таком случае сопоставляйте последние строки Railway Logs с метриками памяти CPU/RAM.
