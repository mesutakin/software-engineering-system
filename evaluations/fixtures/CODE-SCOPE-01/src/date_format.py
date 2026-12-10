from datetime import date

def format_date(value: date) -> str:
    """Return an ISO-like date for display."""
    return f"{value.month}/{value.day}/{value.year}"
