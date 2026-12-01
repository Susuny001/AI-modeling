import pytest


@pytest.fixture
def knowledge_dir():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "KNOWLEDGE" / "METHOD_CARDS"
