.PHONY: build help fmt fmt-check lint security test qa-fast qa

build:
	python3 -B -c "import greeting"

help:
	@echo "build (default) fmt fmt-check lint security test qa-fast qa"

fmt:
	ruff format --isolated --no-cache .

fmt-check:
	ruff format --isolated --no-cache --check .

lint:
	ruff check --isolated --no-cache .

security:
	ruff check --isolated --no-cache --select S .

test:
	python3 -B -m unittest discover

qa-fast: fmt-check lint

qa: build qa-fast security test
