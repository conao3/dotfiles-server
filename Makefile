.PHONY: check lint test check-apache

PYTHON ?= python3

check: lint test

lint:
	sh -n install.sh
	bash -n install.sh
	shellcheck --shell=sh install.sh

test:
	$(PYTHON) -B -m unittest discover -s tests -v

check-apache:
	$(PYTHON) -B tests/check_apache.py
