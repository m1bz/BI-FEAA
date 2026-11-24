"""Backward-compatible imports for older scripts that used ``db``."""
from models import BOOKING_VIEW, COST_VIEW, DB_PATH, ensure_views, query, where_clause, years

__all__ = ["BOOKING_VIEW", "COST_VIEW", "DB_PATH", "ensure_views", "query", "where_clause", "years"]
