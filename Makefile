.PHONY: test lint

test:
	pytest -q tests

lint:
	shellcheck bin/*
	shfmt -d bin
	ruff check tests
	ruff format --check tests
