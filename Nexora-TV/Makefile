.PHONY: install test lint api format validate generate export readme

install:
	pip install -e ".[dev]"

test:
	python -m pytest -q

lint:
	zapline playlist lint

api:
	zapline api load

format:
	zapline playlist format

validate:
	zapline playlist validate --log-level error

generate:
	zapline playlist generate

export:
	zapline playlist export

readme:
	zapline readme update
