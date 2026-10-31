import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "dashboard"))
warnings.filterwarnings("ignore")


@pytest.fixture(scope="session")
def built():
    from top50 import pipeline as P
    return P.build()


@pytest.fixture(scope="session")
def clean_df(built):
    return built[0]


@pytest.fixture(scope="session")
def quality(built):
    return built[1]


@pytest.fixture(scope="session")
def results(clean_df):
    from top50 import analysis as A
    return A.run_all(clean_df)
