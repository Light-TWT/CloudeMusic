import pytest

from cloudemusic.cli import validate_latest_pages


def test_validate_latest_pages_rejects_zero():
    with pytest.raises(ValueError):
        validate_latest_pages("0")


def test_validate_latest_pages_returns_positive_integer():
    assert validate_latest_pages("5") == 5
