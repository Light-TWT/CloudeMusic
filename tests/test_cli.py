import pytest

from cloudemusic.cli import MenuAction, parse_menu_action, validate_latest_pages


def test_parse_menu_action_returns_expected_enum():
    assert parse_menu_action("2") is MenuAction.START_NEW_TASK


def test_parse_menu_action_rejects_unknown_value():
    with pytest.raises(ValueError):
        parse_menu_action("9")


def test_validate_latest_pages_rejects_zero():
    with pytest.raises(ValueError):
        validate_latest_pages("0")


def test_validate_latest_pages_returns_positive_integer():
    assert validate_latest_pages("5") == 5
