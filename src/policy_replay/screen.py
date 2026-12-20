"""Compare an illustrative price threshold with each observation in a replay."""

from math import isfinite

from .models import ReplayResult


def compare_limit(result: ReplayResult, limit: float) -> list[dict]:
    """Treat equality as within the limit. Never modify the model or infer an auction cap."""
    if not isfinite(limit) or limit < 0:
        raise ValueError("Price limit must be finite and nonnegative.")
    cases = {(True, True): "still over", (True, False): "back within",
             (False, True): "newly over", (False, False): "still within"}
    rows = []
    for entry in result.per_auction:
        before, after = entry["baseline_price_usd_mw_day"], entry["counterfactual_price_usd_mw_day"]
        if not (isfinite(before) and isfinite(after)):
            raise ValueError("Prices must be finite.")
        rows.append({"area": entry["lda"], "auction": entry["auction_year"],
                     "delivery starts": entry.get("delivery_start_year"), "baseline": before,
                     "stress": after, "change": cases[before > limit, after > limit]})
    return rows
