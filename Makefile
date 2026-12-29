.PHONY: help run test check

help:
	@printf '%s\n' 'Targets: run, test, check'

run:
	python3 app.py

test:
	python3 -m unittest discover -s tests -v

check:
	python3 -m py_compile dashboard_auth_v1/__init__.py dashboard_auth_v1/__main__.py app.py stats_dashboard.py scripts/stats_store.py scripts/report_stats.py scripts/reduce_stats.py scripts/create_test_stats.py
