VENV ?= .venv
PYTHON ?= $(VENV)/bin/python

# Couverture minimale par module (PLAN §6), sous la forme fichier:pourcentage.
COVERAGE_MIN = \
	triangulator/triangulation.py:100 \
	triangulator/codec.py:100 \
	triangulator/__main__.py:100 \
	triangulator/app.py:90 \
	triangulator/point_set_client.py:90

.PHONY: install run test unit_test perf_test coverage lint doc clean

install:
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install -r requirements.txt -r dev_requirements.txt

# Démarre le serveur. L'URL du PointSetManager vient de POINT_SET_MANAGER_URL,
# par exemple : make run POINT_SET_MANAGER_URL=http://localhost:5000
run:
	POINT_SET_MANAGER_URL="$(POINT_SET_MANAGER_URL)" $(PYTHON) -m triangulator

test:
	$(PYTHON) -m pytest

unit_test:
	$(PYTHON) -m pytest -m "not perf"

perf_test:
	$(PYTHON) -m pytest -m perf -s

# Le rapport est généré même si des tests échouent. La cible échoue si un
# test échoue ou si un module est sous son minimum de COVERAGE_MIN.
coverage:
	$(PYTHON) -m coverage run -m pytest -m "not perf"; status=$$?; \
	$(PYTHON) -m coverage report; \
	$(PYTHON) -m coverage html; \
	for rule in $(COVERAGE_MIN); do \
		file=$${rule%:*}; min=$${rule##*:}; \
		if $(PYTHON) -m coverage report --include="$$file" \
			--fail-under="$$min" > /dev/null 2>&1; then \
			echo "Couverture OK : $$file >= $$min %"; \
		else \
			echo "Couverture insuffisante : $$file < $$min %"; status=1; \
		fi; \
	done; \
	exit $$status

lint:
	$(PYTHON) -m ruff check

doc:
	$(PYTHON) -m pdoc --html --force --output-dir docs triangulator

clean:
	rm -rf .pytest_cache .ruff_cache .coverage htmlcov docs
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
