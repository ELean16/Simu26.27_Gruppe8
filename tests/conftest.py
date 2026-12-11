"""Gemeinsame Fixtures: Konfiguration und Eingangsdaten nur einmal je Testlauf laden."""
import logging
import warnings

import pytest

from src.config import load_config
from src.scenarios import load_inputs

warnings.filterwarnings("ignore", category=FutureWarning)
logging.getLogger("linopy").setLevel(logging.WARNING)
logging.getLogger("pypsa").setLevel(logging.WARNING)


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture(scope="session")
def inputs(cfg):
    return load_inputs(cfg)
