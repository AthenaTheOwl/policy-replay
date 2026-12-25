"""policy-replay — live demo (Streamlit Community Cloud).

Reads the committed replay result under reports/*/replay_result.json and shows
the counterfactual outcome screen for a proposed power-market rule change:
baseline PJM RPM auction outcomes versus the counterfactual under the rule's
reserve-margin override, applied through fixed, assumed elasticities. No
network, no secrets — runs entirely off the committed fixture.

Deploy: Streamlit Community Cloud -> New app -> repo AthenaTheOwl/policy-replay,
branch main, main file streamlit_app.py.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
from src.policy_replay.report import EXAMPLE_LABEL, EXAMPLE_RULE_ID

REPO = Path(__file__).resolve().parent
REPORTS = REPO / "reports"


def load_result() -> tuple[dict | None, str]:
    files = sorted(REPORTS.glob("*/replay_result.json"))
    if not files:
        return None, ""
    latest = files[-1]
    return json.loads(latest.read_text(encoding="utf-8")), latest.parent.name


st.set_page_config(page_title="policy-replay — counterfactual outcome screen", layout="wide")
st.title("policy-replay")
st.caption(
    "apply a reserve-margin scenario to historical PJM RPM auction outcomes "
    "through fixed, assumed elasticities — baseline versus counterfactual. the "
    "percentage shift is reserve-margin delta x elasticity on any history; the "
    "history sets the levels."
)

result, report_name = load_result()
if result is None:
    st.warning("no replay result found under reports/*/replay_result.json — run `python -m policy_replay simulate` first")
    st.stop()

base = result["baseline_outcomes"]
counter = result["counterfactual_outcomes"]
delta = result["outcome_delta_summary"]
margin = delta["reserve_margin_delta_pct"]

st.subheader(EXAMPLE_LABEL if result["rule_id"] == EXAMPLE_RULE_ID else result["rule_id"])
if result["history_snapshot_ref"].endswith("pjm_bra_2025_26_to_2029_30.csv"):
    st.markdown(f"PJM reports cleared unforced capacity (UCAP) and the RPM reserve margin excluding fixed-resource regions. The selected {margin:+g}-point stress can produce prices above the auction cap. [PJM Table 2, printed p. 6](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=9)")
    st.dataframe([{"delivery starts": r["delivery_start_year"], "auction year": r["auction_year"], "clearing price ($/MW-day)": r["baseline_price_usd_mw_day"], "cleared UCAP (MW)": r["baseline_cleared_mw"], "RPM margin (%)": r["reserve_margin_pct"]} for r in result["per_auction"]], hide_index=True)
st.write(
    f"rule `{result['rule_id']}` · report `{report_name}` · replay `{result['replay_id']}` "
    f"· history `{result['history_snapshot_ref']}` · seed `{result['seed']}`"
)

c1, c2, c3 = st.columns(3)
c1.metric(
    "clearing price",
    f"${counter['mean_price_usd_mw_day']:,.2f}",
    f"{delta['mean_price_delta_usd_mw_day']:+,.2f} USD/MW-day",
)
c2.metric(
    "cleared capacity",
    f"{counter['mean_cleared_mw']:,.0f} MW",
    f"{delta['mean_cleared_mw_delta']:+,.0f} MW",
)
c3.metric(
    "reserve-margin override",
    f"{margin:+g} pts",
    help="the rule parameter the screen applies to the historical record",
)

metrics = [
    {
        "metric": "clearing price (USD/MW-day)",
        "baseline": base["mean_price_usd_mw_day"],
        "counterfactual": counter["mean_price_usd_mw_day"],
        "delta": delta["mean_price_delta_usd_mw_day"],
        "shift %": round(delta["mean_price_delta_usd_mw_day"] / base["mean_price_usd_mw_day"] * 100, 1),
    },
    {
        "metric": "cleared capacity (MW)",
        "baseline": base["mean_cleared_mw"],
        "counterfactual": counter["mean_cleared_mw"],
        "delta": delta["mean_cleared_mw_delta"],
        "shift %": round(delta["mean_cleared_mw_delta"] / base["mean_cleared_mw"] * 100, 1),
    },
]

rank_by = st.radio(
    "rank metrics by",
    ["relative shift %", "absolute delta"],
    horizontal=True,
)
key = (lambda m: abs(m["shift %"])) if rank_by == "relative shift %" else (lambda m: abs(m["delta"]))
ranked = sorted(metrics, key=key, reverse=True)

st.dataframe(ranked, use_container_width=True, hide_index=True)

top = ranked[0]
direction = "up" if top["delta"] > 0 else "down"
st.info(
    f"**headline:** under the {margin:+g}-pt reserve-margin change, "
    f"{top['metric'].split(' (')[0]} moves {direction} {abs(top['shift %']):.1f}% "
    f"({top['baseline']:,.2f} -> {top['counterfactual']:,.2f}). "
    f"the shift is the assumed elasticity times the margin change, the same on any history. "
    f"this is a fixed-elasticity screen on a committed fixture, not a forecast."
)

# ---------------------------------------------------------------------------
# Run the real replay engine live. This is not a viewer — the controls below
# call policy_replay.sim.replay (via translate), the same function that produced
# the committed result. Set the rule's reserve-margin override, edit the auction
# history, and watch the counterfactual recompute.
# ---------------------------------------------------------------------------
st.divider()
st.subheader("replay your own rule")
st.caption(
    "drive the actual replay engine — `policy_replay.sim.replay` — with your own rule override "
    "and auction history. pre-filled with five reported PJM base auctions."
)

try:
    import csv
    import io
    import sys

    sys.path.insert(0, str(REPO / "src"))
    from policy_replay.models import AuctionRow, RuleSpec
    from policy_replay.sim import replay
    from policy_replay.screen import compare_limit
    from policy_replay.translator import BASELINE

    col_a, col_b = st.columns(2)
    with col_a:
        margin = st.slider(
            "reserve-margin override (pts)",
            -5.0, 5.0,
            float(result["outcome_delta_summary"]["reserve_margin_delta_pct"]),
            step=0.1,
            help="the rule parameter applied to the historical auction record",
        )
        seed = st.number_input("seed", min_value=0, value=int(result["seed"]), step=1)
    with col_b:
        price_elast = st.slider(
            "price elasticity per margin point",
            -0.10, 0.10, float(BASELINE["price_elasticity_per_margin_point"]), step=0.005,
            help="how clearing price responds to a 1-pt reserve-margin change",
        )
        mw_elast = st.slider(
            "cleared-MW elasticity per margin point",
            -0.10, 0.10, float(BASELINE["cleared_mw_elasticity_per_margin_point"]), step=0.005,
            help="how cleared capacity responds to a 1-pt reserve-margin change",
        )

    default_csv = (REPO / "data/history/pjm_bra_2025_26_to_2029_30.csv").read_text(encoding="utf-8")
    history_text = st.text_area(
        "auction history (CSV) — edit prices, capacities, add rows",
        value=default_csv,
        height=180,
    )

    history = []
    for row in csv.DictReader(io.StringIO(history_text)):
        history.append(
            AuctionRow(
                auction_year=int(row["auction_year"]),
                lda=row["lda"],
                clearing_price_usd_mw_day=float(row["clearing_price_usd_mw_day"]),
                cleared_mw=float(row["cleared_mw"]),
                reserve_margin_pct=float(row["reserve_margin_pct"]),
                delivery_start_year=int(row["delivery_start_year"]) if row.get("delivery_start_year") else None,
            )
        )
    if not history:
        raise ValueError("history has no rows")

    import math
    if any(not math.isfinite(value) for auction in history for value in
           (auction.reserve_margin_pct, auction.cleared_mw, auction.clearing_price_usd_mw_day)):
        raise ValueError("Nonfinite observation")
    rule = RuleSpec(
        rule_id="user-rule",
        name="your rule",
        proposing_body="you",
        proposal_date="2026-06",
        effective_target_date="2026-06",
        affected_markets=["pjm.rpm"],
        parameter_overrides={
            "reserve_margin_delta_pct": margin,
            "price_elasticity_per_margin_point": price_elast,
            "cleared_mw_elasticity_per_margin_point": mw_elast,
        },
        references=["https://example/a", "https://example/b"],
    )

    live = replay(rule, history, "user-input", int(seed))
    lbase = live.baseline_outcomes
    lcounter = live.counterfactual_outcomes
    ldelta = live.outcome_delta_summary

    m1, m2, m3 = st.columns(3)
    m1.metric(
        "clearing price",
        f"${lcounter['mean_price_usd_mw_day']:,.2f}",
        f"{ldelta['mean_price_delta_usd_mw_day']:+,.2f} USD/MW-day",
    )
    m2.metric(
        "cleared capacity",
        f"{lcounter['mean_cleared_mw']:,.0f} MW",
        f"{ldelta['mean_cleared_mw_delta']:+,.0f} MW",
    )
    m3.metric("replay id", live.replay_id)

    live_rows = [
        {
            "metric": "clearing price (USD/MW-day)",
            "baseline": lbase["mean_price_usd_mw_day"],
            "counterfactual": lcounter["mean_price_usd_mw_day"],
            "delta": ldelta["mean_price_delta_usd_mw_day"],
        },
        {
            "metric": "cleared capacity (MW)",
            "baseline": lbase["mean_cleared_mw"],
            "counterfactual": lcounter["mean_cleared_mw"],
            "delta": ldelta["mean_cleared_mw_delta"],
        },
    ]
    st.dataframe(live_rows, use_container_width=True, hide_index=True)
    st.subheader("Which auctions cross your price limit?")
    st.caption(
        "Use one illustrative limit across all years. A price exactly at the limit is within it. "
        "Each auction had its own rules. The calculation leaves stress prices uncapped."
    )
    limit = st.number_input("Price limit ($/MW-day)", min_value=0.0, value=325.0, step=5.0)
    rows = compare_limit(live, limit)
    up = sum(r["change"] == "newly over" for r in rows)
    down = sum(r["change"] == "back within" for r in rows)
    st.write(f"{up} newly over · {down} back within · {len(rows) - up - down} unchanged")
    st.dataframe(rows, hide_index=True, use_container_width=True)
    import json
    st.download_button("Save price comparisons", json.dumps({
        "replay_id": live.replay_id, "price_limit_usd_mw_day": limit,
        "assumptions": rule.parameter_overrides, "rows": rows,
    }, indent=2), file_name="price-screen.json", mime="application/json")
    st.markdown("The 2029/30 auction cleared at its $337.83 cap with a 7.1% RPM reserve margin, down from 14.4% for 2028/29. [PJM reported the result on December 22](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=9).")
    st.caption(
        "move the override, retune the elasticities, or edit the CSV and the counterfactual "
        "recomputes — it's the live `replay()` engine, not a lookup. the replay id is the real "
        "deterministic hash over your rule + history + seed."
    )
except (ValueError, KeyError, TypeError, csv.Error) as exc:
    st.error(f"Check the history CSV. Each row needs the original columns and finite numeric values. {exc}")
except ImportError as exc:  # pragma: no cover - defensive for cloud import differences
    st.info(f"interactive replay needs the package importable ({exc}). the committed result above still renders.")

st.caption(
    "v0.1 ships one PJM RPM fixture and one rule. the model + replay live in "
    "`src/policy_replay/`; this page reads the committed `reports/*/replay_result.json` "
    "and the replay section above is the real engine. "
    "repo: github.com/AthenaTheOwl/policy-replay"
)
