PYTHON ?= python3

.PHONY: all test dashboard

all:
	$(PYTHON) -m rekpi run-all

test:
	$(PYTHON) -m pytest -q

dashboard:
	$(PYTHON) -m streamlit run rekpi/dashboard.py
