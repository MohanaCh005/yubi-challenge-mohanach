## Quick Start
```bash
# Option 1: Using Docker (Recommended)
docker build -t yubi-auditor .
docker run yubi-auditor

# Option 2: Locally with Python 3.12+
pip install -r requirements.lock
make test && make run

# Option 3: Locally without `make` (Windows PowerShell)
$env:PYTHONPATH="src"
pytest -q
python -m yubi_audit.benchmark