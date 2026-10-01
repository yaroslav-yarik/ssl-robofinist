# Командный GitHub

Командный репозиторий: https://github.com/yaroslav-yarik/ssl-robofinist, приватный.

Один репозиторий включает StrategyTemplate/, PAcmaCS/, инструменты, конфигурацию и документы. Лицензии организаторов сохранены, версии указаны EXPORT_MANIFEST.json / UPSTREAM.md. Рабочие исходные checkout с историей организаторов сохранены; их origin не меняем.

Для команды: clone командного репозитория, ветка `codex/<задача>` / `zcode/<задача>` / `feature/<задача>`, небольшие коммиты, Pull Request в main. Не force-push main. GitHub-доступ участникам выдаётся по их логинам; логины пока не заданы, приглашений нет. Workflow Strategy checks запускает unittest и компиляцию tools на push/PR (Python3.12). Защита main отдельно по возможностям тарифного плана. Прохождение удалённого CI проверять в Actions; локальные проверки не выдавать за удалённые.

В этой рабочей папке source-only экспорт находится .team/ssl-robofinist. Обновление: PAcmaCS/venv/bin/python tools/team_export.py. Экспорт исключает окружения, .env, runtime, логи, runs и сторонние архивы исследований; не содержит ключей доступа. Перед экспортом/коммитом завершить согласованную задачу в исходном checkout. Экспорт не выполняет автоматического pull и не перезаписывает рабочие исходники изменениям из GitHub.

После первого clone требуется установка окружения по SETUP/README. Пример: создать StrategyTemplate/.venv, установить requirements.txt, make -C PAcmaCS init/build, make up. Бесконечная игра — docs/LIVE_MATCH.md. Не запускать команды для реальных роботов.

Протокол Codex/ZCode: AGENTS.md, STATE.md, TASKS.md, WORKLOG.md, ZCODE_INBOX.md / ZCODE_OUTBOX.md. Изменение задания пользователем фиксируется в этих файлах. Файл не запускает агента автоматически: ZCode читает его при активной сессии.
