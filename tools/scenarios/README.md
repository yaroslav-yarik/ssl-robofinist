# tools/scenarios — сценарный стенд BENCH-02 (ZCode)

Независимые инструменты поверх протокола grSim из `tools/train.py`. Стратегию
не дублируют и не заменяют: runner запускается штатный
(`StrategyTemplate/main.py`), сценарии задают только начальную расстановку,
длительность и (для `pass_moving_defender`) скриптованную команду-соперника
без стратегии.

Всё это — DEBUG/RUN drill с эвристическими метриками vision, а не
сертифицированный divC-матч: счёт геометрический, касания определяются по
дистанции, скорость мяча — 2D-оценка.

## Проверка стенда перед прогоном

```sh
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario free_play --probe --dir-unit radians
```

`--probe` ставит одного робота с dir=90, читает ориентацию из vision и делает
короткий рывок — выводит, какие единицы угла ждёт grSim replacement
(`--dir-unit` для основного прогона) и куда едет робот от `veltangent`.

## Сценарии

| Сценарий | Пара (2 эпизода) | Что измеряется |
|---|---|---|
| `free_play` | adaptive/baseline с обменом цветов | нейтральный дуэльный фон: голы, ауты, первое касание, владение |
| `closed_shot` | обмен цветов | удар при перекрытом коридоре: голы, перехваты, направление мяча |
| `penalty_clear` | обмен цветов | вынос из своей штрафной: успех выноса, голы в свои ворота |
| `pass_moving_defender` | тестируемый профиль на одном цвете, скриптованный цвет **без стратегии** (`--yellow none`); зеркальная пара меняет сторону | пас через движущегося защитника: попытки, завершения, перехваты |
| `restart_return` | обмен цветов | возврат мяча после рестарта: латентность первого касания, двойные касания |
| `selfplay` | adaptive/adaptive | дополнительная проверка симметрии, не для сравнения профилей |

Расстановки проверяются до запуска: в поле, полевые вне штрафных, без наложения
на мяч. Координаты в мм, углы в градусах (конвертация один раз за прогон).

## Прогон

```sh
# перед матчем: make status, отсутствие активного runner (train.assert_idle + .training.lock)
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario free_play --pairs 20 --seconds 15 --dir-unit <из probe>
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario closed_shot --pairs 4 ...
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario penalty_clear --pairs 3 ...
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario pass_moving_defender --pairs 2 ...
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario restart_return --pairs 3 ...
PAcmaCS/venv/bin/python tools/scenarios/scenario_runner.py --scenario selfplay --pairs 1 ...
```

Результаты: `runs/<время>-zbench/results.json` + `*-vision.jsonl` (10 Гц) + логи
эпизодов. Сводка:

```sh
PAcmaCS/venv/bin/python tools/scenarios/summarize.py runs/<время>-zbench
```

Данные локальные, в git не попадают (runs/ вне репозиториев).
