# Структура проекта Osmon · ob-havo

| Папка | Что там | Кто использует |
|---|---|---|
| `telegram/` | Бот `@ObHavo_ECMWF_bot` (`worker.js`), конфиг Cloudflare (`wrangler.toml`), PDF-инструкции (`guide/`) | деплой: `bot.yml` при каждом изменении `worker.js` |
| `prob/` | Расчёт вероятностей и картинок: загрузка моделей, карты, звук, границы (`geo_admin.json`, `geo_world.json`) | `update.yml`, `tools/*` |
| `tools/` | Скрипты видео и картинок, один скрипт на один workflow | `.github/workflows/*.yml` (имена файлов не менять: на них ссылаются workflows) |
| `tools/once/` | Разовые сборщики данных (границы областей, мир): нужны, только чтобы пересобрать `geo_*.json` | вручную |
| `pipeline/` | Сборка данных и сводки для сайта | `update.yml` |
| `streams/` | Потоки точек (ветер, осадки, облака, температура) → ветка `points` | `pt-*.yml` |
| `site/` | Сайт (GitHub Pages) | `update.yml` |
| `pages/`, `placeholder/` | Прокси для `pages.dev` и страница-заглушка | `pages-cf.yml`, `placeholder.yml` |
| `.github/workflows/` | 70 workflows: расписание, сборка, публикация | GitHub Actions |
| `docs/` | Документация, `HANDOFF.md` | люди |

## Как устроено обновление
1. Код попадает в `main`. Изменился `telegram/worker.js` — `bot.yml` проверяет `node --check` и заливает Worker (секреты сохраняются: `keep_bindings`).
2. Схема базы D1 создаётся и дополняется самим ботом (`db()`): только `CREATE TABLE IF NOT EXISTS` и `ALTER TABLE ADD COLUMN`; пользователи и настройки не трогаются.
3. Видео и картинки собирают workflows и кладут в ветки (`git init` + `push -f`): повторный запуск просто заменяет файлы.
4. Откат: откатить коммит в `main` — `bot.yml` вернёт прежний Worker; база совместима в обе стороны (колонки только добавляются).

Резервные точки: ветка `backup-before-restructure-20261206`.

## Что нельзя переименовывать без правки ссылок
Имена веток с медиа (`ev`, `p15`, `mgram`, …) читает бот (`telegram/worker.js`, адреса `raw.githubusercontent.com`), файлы в `prob/hr/` — бот и сайт, файлы в `tools/*.py` — workflows.
