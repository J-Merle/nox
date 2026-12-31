from pathlib import Path

import pytest

from nox.capture.replay import read_hex_dump

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def dora_frame() -> bytes:
    """HDV listing (csrv), 30 offers, with maluses."""
    return read_hex_dump(FIXTURES / "hdv_dora.hex")


@pytest.fixture
def gelano_frame() -> bytes:
    """HDV listing (csrv), 164 offers, includes a crafter text effect."""
    return read_hex_dump(FIXTURES / "hdv_gelano.hex")
