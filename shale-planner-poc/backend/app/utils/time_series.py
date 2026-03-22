from __future__ import annotations

from datetime import date

import pandas as pd


def month_starts(start_inclusive: date, months: int) -> list[date]:
    ts = pd.Timestamp(start_inclusive).to_period("M").to_timestamp()
    return [(ts + pd.offsets.MonthBegin(i)).date() for i in range(months)]


def next_month_start(dt: pd.Timestamp) -> date:
    return (dt.to_period("M").to_timestamp() + pd.offsets.MonthBegin(1)).date()
