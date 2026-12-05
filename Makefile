.PHONY: run test bench

run:
	PYTHONPATH=src python -m yubi_audit.benchmark

test:
	PYTHONPATH=src pytest -q

bench:
	PYTHONPATH=src python -m yubi_audit.benchmark