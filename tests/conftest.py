import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))

# Les tests utilisent toujours le stockage en mémoire.
os.environ.pop("STORAGE_ACCOUNT_NAME", None)
os.environ.pop("APPLICATIONINSIGHTS_CONNECTION_STRING", None)

from app import create_app  # noqa: E402
from storage import MemoryRepository  # noqa: E402


@pytest.fixture
def repo():
    return MemoryRepository()


@pytest.fixture
def client(repo):
    app = create_app(repo=repo)
    app.config["TESTING"] = True
    return app.test_client()
