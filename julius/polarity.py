"""One unknown fixed reporting polarity across the entire episode."""
from .core import require
from .inquiry import plan


def uncertain(rows):
    require(1<=len(rows)<=16,'polarity expansion')
    alternatives=tuple(tuple(v if v is None or j>=12 else 1-v for j,v in enumerate(row))
                       for row in rows)
    return rows+alternatives
