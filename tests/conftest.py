from pathlib import Path

import pytest

from nox.capture.replay import read_hex_dump

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def dora_frame() -> bytes:
    """One complete length-prefixed iqs frame (HDV listing, 16 offers)."""
    return read_hex_dump(FIXTURES / "dora.hex")


@pytest.fixture
def gelanos_frame() -> bytes:
    """One complete length-prefixed iqs frame (29 offers, includes a text effect)."""
    return read_hex_dump(FIXTURES / "gelanos.hex")
