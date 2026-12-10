from datetime import date
from src.date_format import format_date

def test_format_date_uses_zero_padded_month_and_day():
    assert format_date(date(2026, 2, 3)) == "2026-02-03"
