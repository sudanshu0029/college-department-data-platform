import sys
from pathlib import Path

# Ensure root and backend paths are available for ETL tests
_root = Path(__file__).resolve().parent.parent.parent
_backend = _root / "backend"
for p in (str(_root), str(_backend)):
    if p not in sys.path:
        sys.path.insert(0, p)
