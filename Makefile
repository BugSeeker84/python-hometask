PYTHON ?= python
CSV ?= /app/data/telemetry_10k.csv

.PHONY: help install generate-data lint test run-benchmark clean

help:
	@echo "Targets:"
	@echo "  install        Install runtime + dev dependencies via uv"
	@echo "  generate-data  Produce telemetry_10k.csv via scripts/seed_data.py"
	@echo "  lint           Run ruff + mypy --strict"
	@echo "  test           Run pytest suite"
	@echo "  run-benchmark  Execute end-to-end pipeline, emit strict JSON to stdout"

install:
	uv pip install -r requirements.txt

generate-data:
	$(PYTHON) scripts/seed_data.py

lint:
	ruff check src tests
	mypy --strict src

test:
	pytest -q

run-benchmark:
	@$(PYTHON) -m core_kinetics.benchmark $(CSV)

clean:
	rm -rf .mypy_cache .ruff_cache .pytest_cache build dist *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
