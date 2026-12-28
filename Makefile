.PHONY: help run test check

help:
	@printf '%s\n' 'Targets: run, test, check'

run:
	python3 app.py

test:
	python3 -m unittest discover -s tests -v

check:
	python3 -m py_compile app.py stats_dashboard.py
