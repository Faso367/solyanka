# RUNBOOK

**Актуальный план работ и runbook'и на троих — в [`docs/PLAN.md`](docs/PLAN.md).**
Этот файл оставлен как краткая шпаргалка по командам и фактам о стенде.

Состояние на 2026-08-12.

---

## Кто чем владеет

| | Зона | Ключевые файлы |
|---|---|---|
| **A** | сайт, движок улучшателя, общая зона, документы | `site/`, `harness/`, `Makefile`, `docs/` |
| **B** | промпты, прогоны, тексты карточек | `prompts/`, `data/products.json`, `data/categories.json`, `scripts/build_queryset.py` |
| **C** | деплой, замеры доступности, дека | `deploy/`, `harness/availability.py` |

Правила, чтобы не драться в git:
- `data/products.json` правит **только B**;
- `Makefile` правит **только A**;
- `data/fixtures/observed.json` — только дописывать в конец, никогда не менять записанное;
- `make queryset` меняет `frozen_hash` и осиротит каталог `runs/<hash>/` — запускать осознанно и сообщать команде.

## Локальный прогон

```bash
make check      # компиляция + 45 юнит-тестов
make site       # статика в site/dist
make audit      # site + замер 21 страницы -> runs/site_audit.json
make catalog    # docs/CATALOG-v0.md — рабочий лист автора карточек
make improve    # демо улучшателя: было/стало
make all        # check + probe + site + audit + improve + catalog
```

`weights` и `queryset` **намеренно вне `make all`**: первый требует `../sources.xlsx`
(его нет на свежем клоне, а производный `data/weights.json` закоммичен), второй меняет
замороженный хеш набора запросов.

## Замер видимости

```bash
# API-эшелон, даёт доверительные интервалы (нужен .env с ключами Yandex Cloud)
PYTHONPATH=. /usr/bin/python3 -m harness.runner --source gensearch --visible-only
/usr/bin/python3 -m harness.report --source gensearch

# Браузерный эшелон — иллюстрация, статистику по нему НЕ считаем
# процедура: skills/geo-probe/SKILL.md, результаты дописывать в data/fixtures/observed.json
```

Лимиты GenSearch: 1 запрос/с, 1000/час. 37 запросов × 10 прогонов ≈ 6 минут.

## Стенд

- Домен: **stroyzavod.com**, IP **111.88.146.39**, логин SSH **`greaful`** (не `root` —
  дефолт в `deploy/deploy.sh:8` неверный), ключ `~/.ssh/stroevik_vps`.
- Angie 1.12.1, systemd-юнит `angie`, docroot `/var/www/stroevik`, certbot установлен.
- TLS: Let's Encrypt, действует до 10 ноября 2026.

```bash
SSH_USER=greaful SSH_HOST=111.88.146.39 DOMAIN=stroyzavod.com ECHELON=default ./deploy/deploy.sh
INDEXNOW_KEY=$(cat deploy/indexnow.key) DOMAIN=stroyzavod.com ./deploy/indexnow.sh
```

Известные грабли деплоя:
- `stroevik.conf` зашит на `stroyzavod.com` и **не шаблонизируется** — деплой с другим
  `DOMAIN` зальёт конфиг для чужого хоста;
- `sed` в `deploy.sh` переписывает **обе** строки `include ... waf-*.conf`, включая
  закомментированную, поэтому комментарий про «эшелон A» может врать — смотреть на
  раскомментированную строку в `/etc/angie/stroevik/stroevik.conf`;
- `rsync --delete` стирает с сервера всё, чего нет в `site/dist` — файл верификации
  IndexNow должен собираться из `deploy/indexnow.key`, иначе push-индексация молча ломается.

## Эшелоны доступности — контрольный эксперимент

- `ECHELON=default` — фильтра нет, сайт открыт всем.
- `ECHELON=allowlist` — `waf-maps.conf` даёт 403 связке «UA заявляет бота, но IP не из
  подтверждённого диапазона». Список диапазонов **набран руками и неполон** — перед
  включением прогнать `deploy/fetch-crawler-ips.sh`, иначе получат 403 настоящие краулеры.

## Политика краулеров

Поисковые открыты, обучающие закрыты. Разделение — в `site/build.py`,
списки `AI_SEARCH_CRAWLERS` и `AI_TRAINING_CRAWLERS`.

Ловушка в именах: **`ClaudeBot` — обучающий**, поисковый называется `Claude-SearchBot`.
То же с парами `GPTBot` / `OAI-SearchBot` и `Applebot-Extended` / `Applebot`.
Блокировка одного не влияет на другого.

## Числа, которые нельзя перепутать

Базовая линия готовности страниц — **88,9** (`docs/baseline_v1.json`, 21 страница).

Прежнее число **90,8 недействительно**: в оценщике нашлись две ошибки, завышавшие балл,
и обе исправлены — точка в десятичной дроби считалась концом предложения (завышала B9),
а `ГОСТ IEC` / `ГОСТ ISO` / `ГОСТ EN` не распознавались как нормативы (занижала B7,
но в сумме давала завышение). Сравнивать «до/после» можно только внутри новой версии прибора.

## Что не сделано и почему

Перечень отложенного с обоснованием — в `docs/PLAN.md`, раздел «После хакатона».
Коротко: замкнутая петля самоулучшения, страницы категорий, группа C оценщика
(покрытие вопросов), расширение за пределы пяти категорий.
