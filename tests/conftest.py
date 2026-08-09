import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture
def aos_home(tmp_path):
    home = tmp_path / "aos-home"
    home.mkdir(parents=True, exist_ok=True)
    os.environ["AOS_HOME"] = str(home)
    yield home
    os.environ.pop("AOS_HOME", None)


@pytest.fixture
def ctx(aos_home):
    from aos.context import build_context

    c = build_context()
    yield c
    try:
        c.db.close()
    except Exception:
        pass
