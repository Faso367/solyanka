# Строевик — измеритель и улучшатель AI-видимости.
# Всё на стандартной библиотеке Python 3 (RU-сеть режет PyPI — внешних зависимостей нет).
PY ?= /usr/bin/python3
export PYTHONPATH := $(CURDIR)

.PHONY: help check test weights queryset probe probe-stub report site audit improve catalog all clean

help:
	@echo "make test      — прогнать все юнит-тесты (парсер, оценщик, улучшатель)"
	@echo "make check     — синтаксис + тесты (то, что гоняем перед заморозкой)"
	@echo "make weights   — пересобрать data/weights.json из ../sources.xlsx"
	@echo "make queryset  — пересобрать и заморозить набор запросов"
	@echo "make probe     — прогон по фикстурам (реальные замеры) -> артефакт"
	@echo "make probe-stub— прогон-заглушка по всему набору (заполнить карту)"
	@echo "make report    — тепловая карта из последнего артефакта"
	@echo "make site      — собрать статический сайт в site/dist"
	@echo "make improve   — демо улучшателя: было/стало на карточке"
	@echo "make catalog   — пересобрать docs/CATALOG-v0.md (рабочий лист автора карточек)"
	@echo "make all       — check + probe + site + audit + improve + catalog"
	@echo "                 (weights и queryset — руками: меняют входные данные и хеш)"

check:
	@echo ">> компиляция"
	@$(PY) -m compileall -q harness site scripts config.py
	@$(MAKE) test

test:
	@$(PY) -m unittest discover -s tests -p 'test_*.py' -v

# ../sources.xlsx — внутренняя выгрузка СД, она gitignored и есть не у всех.
# Одна строка: make запускает каждую строку рецепта в ОТДЕЛЬНОМ shell, поэтому
# ранний `exit 0` не остановил бы вторую строку.
weights:
	@test -f ../sources.xlsx && $(PY) scripts/analyze_sources.py ../sources.xlsx data/weights.json || echo "нет ../sources.xlsx — берём закоммиченный data/weights.json"

catalog:
	@$(PY) scripts/export_catalog.py

queryset:
	@$(PY) scripts/build_queryset.py

probe:
	@$(PY) -m harness.runner --source fixtures
	@$(PY) -m harness.report --source fixtures

probe-stub:
	@$(PY) -m harness.runner --source stub
	@$(PY) -m harness.report --source stub --out runs/heatmap_stub.html

report:
	@$(PY) -m harness.report

site:
	@$(PY) site/build.py

audit: site
	@$(PY) scripts/audit_site.py

improve:
	@$(PY) -m scripts.demo_improve

# weights и queryset НАМЕРЕННО не входят в all:
#   weights требует ../sources.xlsx, которого нет на свежем клоне;
#   queryset пересобирает data/queryset.json и меняет frozen_hash, а вместе с ним
#   и каталог runs/<hash>/ — прогоны разных людей перестают быть сопоставимыми.
# Оба запускаются руками и осознанно.
all: check probe site audit improve catalog

clean:
	@rm -rf runs/*/ runs/*.html site/dist
	@find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	@echo "очищено"
