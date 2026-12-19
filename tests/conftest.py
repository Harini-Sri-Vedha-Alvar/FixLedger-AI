import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Tests must never use a real API key or make a network call.
os.environ["HINDSIGHT_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["HINDSIGHT_BASE_URL"] = "https://api.hindsight.ai"
os.environ["GROQ_MODEL"] = "test-model"

import pytest  # noqa: E402


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "fixledger-test.db"))
    yield tmp_path / "fixledger-test.db"
