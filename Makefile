.PHONY: test lint format run-demo clean

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

lint:
	ruff check src tests
	ruff format --check src tests

format:
	ruff format src tests
	ruff check --fix src tests

run-demo:
	bash examples/make_demo_repo.sh /tmp/repo-pulse-demo

clean:
	rm -rf build dist *.egg-info .coverage .ruff_cache
