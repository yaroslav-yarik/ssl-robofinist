.DEFAULT_GOAL := help
DIV ?= divC
export PATH := $(CURDIR)/.runtime/node/bin:$(PATH)
.PHONY: help init build up down status logs strategy
help:
	@echo 'make up       — запустить PAcmaCS, grSim и autoreferee'
	@echo 'make strategy — запустить стратегию (Ctrl+C для остановки)'
	@echo 'make match    — attack-map против baseline (DEBUG/RUN)'
	@echo 'make demo     — бесконечная фоновая игра с новым мячом'
	@echo 'make demo-stop / demo-status — остановка / состояние игры'
	@echo 'make selfplay — текущая стратегия против себя'
	@echo 'make train    — парные эпизоды, смена цветов, метрики в runs/'
	@echo 'make referee-match — обе команды под GameController'
	@echo 'make test     — локальные проверки'
	@echo 'make status   — состояние контейнеров'
	@echo 'make logs     — последние сообщения сервисов'
	@echo 'make down     — остановить сервисы'
	@echo 'make init     — обновить зависимости обоих репозиториев'
	@echo 'make build    — пересобрать Docker-образы'
init:
	$(MAKE) -C PAcmaCS init
	python3 -m venv StrategyTemplate/.venv
	cd StrategyTemplate && . .venv/bin/activate && $(MAKE) init
build:
	$(MAKE) -C PAcmaCS build
up:
	cd PAcmaCS && SSL_VISION_SOURCE_IP="$$(ip -4 route get 224.5.23.2 | awk '{for(i=1;i<=NF;i++) if($$i=="src") print $$(i+1)}')" VERSION="$$(jq -r '.version' package.json)" DIV=$(DIV) CTRL=SIM UID="$$(id -u)" GID="$$(id -g)" PWD="$$(pwd)" docker compose up -d pacmacs serviz_frontend grsim autoreferee
down:
	$(MAKE) -C PAcmaCS down DIV=$(DIV)
status:
	cd PAcmaCS && VERSION="$$(jq -r '.version' package.json)" CTRL=SIM DIV=$(DIV) UID="$$(id -u)" GID="$$(id -g)" PWD="$$(pwd)" docker compose ps
logs:
	cd PAcmaCS && VERSION="$$(jq -r '.version' package.json)" CTRL=SIM DIV=$(DIV) UID="$$(id -u)" GID="$$(id -g)" PWD="$$(pwd)" docker compose logs --tail=50
strategy:
	cd StrategyTemplate && . .venv/bin/activate && $(MAKE) run

# Foreground sessions: Ctrl+C stops owned teams.
.PHONY: match selfplay train test
BLUE ?= attack-map
YELLOW ?= baseline
SECONDS ?= 60
EPISODES ?= 2
SEED ?= 42
match:
	cd StrategyTemplate && DEBUG_MODE=True DEBUG_GAME_STATE=RUN .venv/bin/python main.py --blue $(BLUE) --yellow $(YELLOW)
selfplay:
	$(MAKE) match BLUE=$(BLUE) YELLOW=$(BLUE)
train:
	PAcmaCS/venv/bin/python tools/train.py --blue $(BLUE) --yellow $(YELLOW) --seconds $(SECONDS) --episodes $(EPISODES) --seed $(SEED) --swap
test:
	PAcmaCS/venv/bin/python tools/test_match_stats.py
	cd StrategyTemplate && .venv/bin/python -m unittest discover -s tests -v

.PHONY: referee-up referee-down referee-match
referee-up:
	SSL_UID="$$(id -u)" SSL_GID="$$(id -g)" docker compose -f compose.training.yaml up -d
referee-down:
	SSL_UID="$$(id -u)" SSL_GID="$$(id -g)" docker compose -f compose.training.yaml down
referee-match:
	cd StrategyTemplate && DEBUG_MODE=False .venv/bin/python main.py --blue $(BLUE) --yellow $(YELLOW)

.PHONY: referee-check
referee-check:
	PAcmaCS/venv/bin/python tools/verify_referee.py

.PHONY: demo demo-stop demo-restart demo-status
demo:
	PAcmaCS/venv/bin/python tools/democtl.py start --blue $(BLUE) --yellow $(YELLOW)
demo-stop:
	PAcmaCS/venv/bin/python tools/democtl.py stop
demo-restart:
	PAcmaCS/venv/bin/python tools/democtl.py restart --blue $(BLUE) --yellow $(YELLOW)
demo-status:
	PAcmaCS/venv/bin/python tools/democtl.py status

.PHONY: team-sync
team-sync:
	PAcmaCS/venv/bin/python tools/team_export.py
