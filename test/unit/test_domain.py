import pytest

from smachno.domain import (
    assert_transition,
    clean_email,
    clean_phone,
    escape_like,
    holds_stock,
    line_total,
    order_total,
    require_text,
    validate_page,
)
from smachno.exceptions import InvalidStateError, ValidationError


def test_order_total_sums_lines() -> None:
    assert line_total(10_00, 2) == 20_00
    assert order_total([(10_00, 2), (15_50, 1)]) == 35_50


def test_line_total_rejects_non_positive_values() -> None:
    with pytest.raises(ValidationError):
        line_total(0, 1)
    with pytest.raises(ValidationError):
        line_total(100, 0)


def test_status_transitions() -> None:
    assert_transition("draft", "confirmed")
    assert_transition("confirmed", "cancelled")
    assert_transition("delivering", "completed")
    with pytest.raises(InvalidStateError):
        assert_transition("completed", "cancelled")
    with pytest.raises(InvalidStateError):
        assert_transition("cancelled", "confirmed")
    with pytest.raises(InvalidStateError):
        assert_transition("draft", "delivering")


def test_only_in_progress_orders_hold_stock() -> None:
    assert holds_stock("confirmed")
    assert holds_stock("preparing")
    assert holds_stock("delivering")
    assert not holds_stock("draft")
    assert not holds_stock("cancelled")
    assert not holds_stock("completed")


def test_customer_fields() -> None:
    assert clean_email("  Olena@Example.com ") == "olena@example.com"
    assert clean_phone("  +380501112233  ") == "+380501112233"
    assert require_text("  Київ  ", "місто", 100) == "Київ"
    with pytest.raises(ValidationError):
        clean_email("not-an-email")
    with pytest.raises(ValidationError):
        clean_phone("123")
    with pytest.raises(ValidationError):
        require_text("   ", "місто", 100)


def test_page_bounds() -> None:
    assert validate_page(20, 0) == (20, 0)
    with pytest.raises(ValidationError):
        validate_page(0, 0)
    with pytest.raises(ValidationError):
        validate_page(101, 0)
    with pytest.raises(ValidationError):
        validate_page(10, -1)


def test_escape_like_keeps_wildcards_literal() -> None:
    assert escape_like(r"100%_сік") == r"100\%\_сік"
    assert escape_like("піца") == "піца"
