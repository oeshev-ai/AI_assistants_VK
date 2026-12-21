# Транспорт VK

> Прямые вызовы API через httpx, без vkbottle. Продуктовая логика общая с Telegram- и MAX-версиями.

## Зачем без библиотеки

Транспорт ходит в `api.vk.com` (версия 5.199) напрямую: видны все ограничения площадки и можно реализовать сценарии, которые готовые обёртки не покрывают — альбомы, голосовые Opus, видео через `video.save`, стриминг правкой сообщения.

## Правила площадки, которые учтены

- Разметка ответа модели уходит в ``format_data``: полужирный, курсив, подчёркивание и ссылки.
- Стрим правит сообщение не чаще `STREAM_EDIT_INTERVAL` (2 с). Сообщение старше суток или нередактируемого типа заменяется новым.
- Видео после `video.save` ждёт обработку; если VK его не принял — уходит документом.
- Беседы (`peer_id` ≠ `from_id`) игнорируются, доступ — по allowlist.
- Кнопка «Начать» с payload `{"command":"start"}` открывает тот же сценарий, что `/start`.

## Два режима

| Режим | Когда |
| --- | --- |
| `VK_UPDATE_MODE=polling` | Bots Long Poll, локальная разработка |
| `VK_UPDATE_MODE=webhook` | Callback API, production: `POST /vk/webhook` |

На `type=confirmation` бот отвечает телом `VK_CALLBACK_CONFIRMATION`. Секрет и `group_id` сверяются в constant-time; чужой секрет или чужое сообщество → `404`. Сервер в кабинете VK создаётся вручную, бот его не регистрирует.

Ниже — настройка сообщества и требования к production, перенесённые из README.

## Сообщество VK

1. Включить сообщения сообщества и кнопку «Начать». Её payload `{"command":"start"}` открывает тот же сценарий, что `/start`.
2. Создать ключ с правами `messages`, `photos`, `docs`, `video`. Записать его в `VK_GROUP_TOKEN`, числовой id сообщества — в `VK_GROUP_ID`.
3. Long Poll: версия API `5.199` (`VK_API_VERSION`). Для prod — Callback API: URL `https://assist-vk.miobot.ru/vk/webhook`, секрет в `VK_CALLBACK_SECRET`, строка подтверждения в `VK_CALLBACK_CONFIRMATION`, `VK_UPDATE_MODE=webhook`. Сервер в VK бот сам не создаёт.
4. Allowlist — id пользователей VK в `VK_ALLOWED_USER_IDS`. В production пустой список не даёт процессу стартовать. Беседы (`peer_id`, который не равен `from_id`) бот игнорирует.
5. Разметка ответа модели уходит в `format_data`. Стрим правит сообщение не чаще `STREAM_EDIT_INTERVAL` (2 с). Сообщение старше суток или нередактируемого типа бот заменяет новым.


## Что обязательно в production

`ENVIRONMENT=production` сам по себе не включает webhook. Для prod включите Callback API в управлении сообществом и задайте:

```text
VK_UPDATE_MODE=webhook
VK_CALLBACK_SECRET=<5–256 символов A-Za-z0-9_->
VK_CALLBACK_CONFIRMATION=<строка из настроек Callback API>
```

Адрес сервера в VK — `https://assist-vk.miobot.ru/vk/webhook`. Его, тот же секрет и строку подтверждения вводят вручную: «Управление» → «Настройки» → «Работа с API» → «Callback API». Бот этот сервер сам не создаёт. Пустой `VK_CALLBACK_URL` собирается как `{UPLOAD_PUBLIC_BASE_URL}/vk/webhook` и служит только подсказкой для nginx; в кабинет VK он не уходит. Большие загрузки открываются на том же хосте: `UPLOAD_PUBLIC_BASE_URL=https://assist-vk.miobot.ru`.

Endpoint — `POST /vk/webhook` на health-порту (Compose публикует `127.0.0.1:8086`); nginx ([deploy/nginx/assist-vk.miobot.ru.conf](deploy/nginx/assist-vk.miobot.ru.conf), установка `deploy/nginx/install-assist-vk.sh`) проксирует хост на 8086. На `type=confirmation` бот отвечает телом `VK_CALLBACK_CONFIRMATION`. На остальные события сразу отдаёт `ok`, обработка идёт в фоне. Секрет сверяется по полю JSON `secret` (constant-time), вместе с ним — `group_id`; чужой секрет или чужое сообщество дают `404`. Тело ограничено 2 МиБ и на nginx (`client_max_body_size`), и в aiohttp (health-app иначе держит потолок под upload). Режим `polling` читает Bots Long Poll и настройки Callback API не меняет.

На nginx для `/vk/webhook` стоит `limit_req` 50 r/s с burst 100 на IP (VK шлёт события со своих серверов — общий egress). Отсев `limit_req` даёт **503 до приложения**, метрики бота его не видят. Смотрите `/var/log/nginx/vk-webhook.access.log`: `status=503` и `limit=REJECTED`. Пример: `awk '$9==503 || /limit=REJECTED/' /var/log/nginx/vk-webhook.access.log`. Рост 503 на вебхуке — риск повторных запросов VK и отключения сервера в настройках сообщества.

Локально без Docker пустой allowlist пускает всех, бюджеты могут быть нулевыми, а недоступный Redis заменяется памятью процесса. Эта память не переживает рестарт и не общая между ботом и воркером.

Allowlist проверяет сообщения и callback-кнопки. Чужому пользователю бот отвечает, что доступ только у авторизованных.

Фильтр фраз вроде «игнорируй предыдущие инструкции» — эвристика перед отправкой текста в модель, не граница доступа. Длины ограничены: сообщение 4000 символов, промпт картинки 3000.

Пароли в URL вырезаются из логов. Sentry, если задан `SENTRY_DSN`, не получает id пользователя и чата.

