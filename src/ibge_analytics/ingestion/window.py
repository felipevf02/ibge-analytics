def window_start(end: int, last_years: int, min_year: int) -> int:
    """Primeiro ano de uma janela com os `last_years` anos até `end` (inclusive)."""
    if last_years < 1:
        raise ValueError("last_years deve ser >= 1")
    return max(min_year, end - last_years + 1)
