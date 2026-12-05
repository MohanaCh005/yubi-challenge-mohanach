.PHONY: run test bench

run:
	$env:PYTHONPATH="src"; python -m yubi_audit.benchmark

test:
	$env:PYTHONPATH="src"; pytest -q

bench:
	$env:PYTHONPATH="src"; python -m yubi_audit.benchmark