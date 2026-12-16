"""Give the API tests a throwaway factory. Never overwrite the operator's plant."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_test_dir = tempfile.TemporaryDirectory(prefix="mx1-tests-")
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(_test_dir.name) / "test.db").as_posix()
os.environ["ANTHROPIC_API_KEY"] = ""


def pytest_sessionfinish(session, exitstatus):
    from app.database.session import engine
    engine.dispose()
    _test_dir.cleanup()

