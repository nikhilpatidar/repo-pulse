.PHONY: test lint run-demo clean
test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v
lint:
	ruff check src tests
run-demo:
	bash examples/make_demo_repo.sh /tmp/repo-pulse-demo
clean:
	rm -rf build dist *.egg-info .coverage
