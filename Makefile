# VeriDoc v3. Run from the project root. Heavy models run one at a time (16 GB Mac).
PY := .venv/bin/python -I
export HF_HOME := $(CURDIR)/.cache/huggingface
export UV_CACHE_DIR := $(CURDIR)/.cache/uv

.PHONY: test lint gate index check

test:            ## unit tests (no data, no models needed)
	.venv/bin/python -m pytest

lint:
	.venv/bin/ruff check src tests scripts

gate:            ## every reported number must point at a results/*.json artifact
	$(PY) scripts/check_metrics.py

index:           ## MIDV-2020 manifest, splits, pilot list, results/midv_inventory.json
	$(PY) scripts/build_index.py

check: lint test gate
