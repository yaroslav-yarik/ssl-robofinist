# robocup SSL

Проект находится рядом с `/home/abudfv/Documents/MTS`.

- [PAcmaCS](https://github.com/SPbUnited/PAcmaCS) — студия, визуализация и симулятор.
- [StrategyTemplate](https://github.com/SPbUnited-Junior/StrategyTemplate) — код стратегии.

## Запуск

```bash
cd "/home/abudfv/Documents/robocup SSL"
make up
make strategy
```

Интерфейс: http://localhost:8000. `make strategy` занимает терминал; Ctrl+C останавливает стратегию. Docker-сервисы после `make up` работают в фоне.

```bash
make status
make logs
make down
```

Симулятор и стратегия настроены на дивизион C. Настройки стратегии находятся в `StrategyTemplate/.env`, исходный шаблон — `environment/default.env`. Для дивизиона B измените `DIVISION = B` в `.env` и запускайте `make up DIV=divB` после `make down`.

## Окружение

Ubuntu 24.04, существующий Docker/Compose, Python 3.12. Node.js 22 установлен локально в `.runtime/node`; SHA256 архива проверен по официальному SHASUMS256.txt. Python-окружения: `PAcmaCS/venv` и `StrategyTemplate/.venv`.

`make init` в корне обновляет зависимости обоих репозиториев, `make build` пересобирает образы. Системный `make install` PAcmaCS не выполнялся: Docker уже установлен, Python venv и jq доступны, Node.js установлен локально. Необходимости переустанавливать Docker нет.

Логи установки и проверки: `logs/`. Рабочее пространство редактора: `robocup SSL.code-workspace`.

## Две команды и совместная разработка

`make match` — adaptive против baseline; `make selfplay` — adaptive с обеих сторон; `make train` — парные эпизоды со сменой цветов. Остановка Ctrl+C. `make referee-up` / `make referee-match` — настоящий GameController на localhost:8081. Подробности и ограничения — docs/TRAINING.md, результаты — docs/IMPLEMENTATION_STATUS.md.

ZCode: открыть эту папку и выполнить промпт HANDOFF_ZCODE.md. Состояние — STATE.md, очередь — TASKS.md, журнал — WORKLOG.md.
