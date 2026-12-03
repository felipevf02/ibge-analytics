VENV ?= $(HOME)/.venvs/ibge-analytics
PY ?= $(VENV)/bin/python

.PHONY: setup lint format typecheck test check dashboard ingest-pam ingest-pimpf ingest-bcb ingest-focus ingest-monthly ingest-weekly

setup:
	python3 -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements-dev.txt
	$(PY) -m pip install -e .
	$(PY) -m pre_commit install

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format:
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

typecheck:
	$(PY) -m mypy src

test:
	$(PY) -m pytest -m "not integration"

check: lint typecheck test

dashboard:
	$(PY) -m streamlit run src/ibge_analytics/dashboard/app.py

ingest-pam:
	$(PY) -m ibge_analytics.ingestion.pam

ingest-pimpf:
	$(PY) -m ibge_analytics.ingestion.pimpf

ingest-bcb:
	$(PY) -m ibge_analytics.ingestion.bcb

ingest-focus:
	$(PY) -m ibge_analytics.ingestion.focus

ingest-monthly:
	@status=0; \
	$(PY) -m ibge_analytics.ingestion.pam --last-years 3 || status=1; \
	$(PY) -m ibge_analytics.ingestion.pimpf --last-years 2 || status=1; \
	$(PY) -m ibge_analytics.ingestion.bcb --last-years 2 || status=1; \
	exit $$status

ingest-weekly:
	$(PY) -m ibge_analytics.ingestion.focus --last-years 2
