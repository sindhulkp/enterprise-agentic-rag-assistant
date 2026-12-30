import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Some environments export NO_PROXY values (e.g. "[::1]") that httpx cannot
# parse, which breaks ChromaDB's model download. Sanitise for tests.
import os

for _var in ("NO_PROXY", "no_proxy"):
    if "[" in os.environ.get(_var, ""):
        os.environ[_var] = "localhost,127.0.0.1"
