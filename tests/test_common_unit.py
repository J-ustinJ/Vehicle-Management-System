import pytest

from app.common import money


@pytest.mark.parametrize(
    ('paise', 'expected'),
    [
        (0, '₹0.00'),
        (7500, '₹75.00'),
        (123456, '₹1,234.56'),
    ],
)
def test_money_formats_integer_paise_as_rupees(paise, expected):
    assert money(paise) == expected
