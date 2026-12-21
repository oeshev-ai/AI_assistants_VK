# AI Assistants VK — ассистент для сообщества ВКонтакте

> Бот сообщества VK на прямых вызовах API через httpx — без vkbottle. Long Poll для разработки, Callback API для прода. Продуктовое ядро общее с Telegram- и MAX-версиями.

[![CI](https://github.com/oeshev-ai/AI_assistants_VK/actions/workflows/ci.yml/badge.svg)](https://github.com/oeshev-ai/AI_assistants_VK/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![VK API](https://img.shields.io/badge/VK%20API-5.199-0077FF)
![License](https://img.shields.io/badge/license-MIT-green)

**Демо:** ⟨ссылка на сообщество⟩ · **Другие площадки:** [Telegram](https://github.com/oeshev-ai/AI_assistants) · [MAX](https://github.com/oeshev-ai/AI_assistants_MAX)

![демо](docs/screenshots/demo.gif)  ![память](docs/screenshots/memory.gif)

## Задача

Бот должен жить в сообщениях сообщества, а типовые библиотеки прячут детали API и ломаются на нестандартных сценариях: альбомы, голосовые, видео, редактирование длинных ответов, ограничения кнопок.

## Решение

- **Транспорт VK на httpx**: Bots Long Poll и Callback API, загрузки фото/документов/голосовых, отправка медиа байтами.
- **Продуктовая часть общая**: персоны и темы, стриминг, function calling, погода/курсы/веб-поиск, картинки и видео, распознавание и озвучка, память на pgvector.
- **Учёт правил площадки**: разметка ответа уходит в `format_data`, стрим правкой сообщения не чаще раза в 2 секунды, слишком старое сообщение заменяется новым, видео после обработки уходит документом, если VK его не принял.
- **Кнопка «Начать»** с payload `{"command":"start"}` открывает тот же сценарий, что `/start`.

## Результат

- Один продукт на трёх площадках: логика пишется один раз, различия изолированы в транспорте.
- Сообщество получает ассистента, который отвечает в личке круглосуточно и не тащит в чат ссылки провайдера — только файлы.
- Беседы бот игнорирует, доступ — по allowlist: сообщения сообщества не превращаются в открытый чат для всех.

## Чем отличается инженерно

- **Безопасный Callback API.** Секрет и `group_id` сверяются в constant-time, чужой секрет или чужое сообщество → `404`; на `confirmation` уходит строка подтверждения. Ответ `ok` — сразу, обработка в фоне.
- **Лимиты на двух уровнях.** Тело 2 МиБ и на nginx, и в приложении; `limit_req` 50 r/s с burst 100, отказы логируются отдельно от метрик бота.
- **Общая инфраструктура.** Резервирование стоимости в Redis, circuit breaker и один fallback на запасного провайдера, arq-воркер для медиа, Prometheus и Sentry.
- **Fail-fast в production.** Пустой allowlist, нулевые бюджеты, недоступный Redis, включённая память без пароля Postgres — процесс не стартует.
- **Миграция профилей.** Снятые id моделей переписываются на актуальные при чтении из Redis и сразу сохраняются обратно.

## Быстрый старт

```bash
cp .env.example .env      # VK_GROUP_TOKEN, VK_GROUP_ID, POLZA_API_KEY, PROXYAPI_API_KEY
docker compose up -d --build
```

Для Compose: `VK_ALLOWED_USER_IDS`, `LLM_USER_DAILY_BUDGET_USD`.
В сообществе: включить сообщения и кнопку «Начать», выдать ключ с правами `messages`, `photos`, `docs`, `video`.

Прод-режим:

```
VK_UPDATE_MODE=webhook
VK_CALLBACK_SECRET=<5–256 символов A-Za-z0-9_->
VK_CALLBACK_CONFIRMATION=<строка из настроек Callback API>
```

## Как устроен

```
app/vk/       клиент API, Long Poll, Callback API, загрузки
app/bot/      handlers по доменам, screens — клавиатуры и тексты
app/llm/      провайдеры, модели, медиа, tools
app/infra/    бюджет, лимиты, breaker, метрики, health, очередь
```

## Документация

| Файл | Содержание |
| --- | --- |
| [docs/TRANSPORT.md](docs/TRANSPORT.md) | Настройка сообщества, Long Poll и Callback API, секрет, nginx |
| [docs/PROVIDERS.md](docs/PROVIDERS.md) | Провайдеры, fallback, каталог моделей, нюансы медиа |
| [docs/LIMITS.md](docs/LIMITS.md) | Бюджеты и лимиты |
| [docs/MEMORY.md](docs/MEMORY.md) | Факты и файлы, cron очистки |
| [docs/DEPLOY.md](docs/DEPLOY.md) | CI, образ по SHA, деплой, откат, бэкапы |
| [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) | Метрики и алерты |

## Тесты и CI

```bash
ruff check . && ruff format --check .
mypy app bot.py worker.py --ignore-missing-imports
pytest tests/ -v
```

## Ограничения

- Только личные сообщения сообщества; беседы не обрабатываются.
- Часть возможностей VK (типы редактируемых сообщений) ограничивает стриминг.
- Транспорт поддерживается вручную при изменениях API площадки.

## Контакт

Telegram: [@OEShevchenko](https://t.me/OEShevchenko) · Email: oeshevip@yandex.ru