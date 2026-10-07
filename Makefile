VENV ?= .venv
PYTHON ?= $(VENV)/bin/python

.PHONY: install test unit_test perf_test coverage lint doc clean

install:
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install -r requirements.txt -r dev_requirements.txt

test:
	$(PYTHON) -m pytest

unit_test:
	$(PYTHON) -m pytest -m "not perf"

perf_test:
	$(PYTHON) -m pytest -m perf -s

# Le rapport est généré même si des tests échouent, le code de sortie
# restant celui de pytest.
coverage:
	$(PYTHON) -m coverage run -m pytest -m "not perf"; status=$$?; \
	$(PYTHON) -m coverage report; \
	$(PYTHON) -m coverage html; \
	exit $$status

lint:
	$(PYTHON) -m ruff check

doc:
	$(PYTHON) -m pdoc --html --force --output-dir docs triangulator

clean:
	rm -rf .pytest_cache .ruff_cache .coverage htmlcov docs
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
