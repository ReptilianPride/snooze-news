# Commands
## Primary and runs
```
python ingest.py
python ingest.py XLK
python ingest.py XLK --dry-run
```

Note: --dry-run means same type of run without saving anything to database

## Test runs
```
python -m pytest

python -m pytest -v

python -m pytest -q
```


## Dependency Installation

### For developement
pip install -r requiremnts-dev.txt

### For non-deployement
pip install -r requuirements.txt

Then use venv as normal to run