from __future__ import annotations

import json
from pathlib import Path

from .models import ReplayResult, RuleSpec


EXAMPLE_RULE_ID = "pjm-dec2025-capacity-reform"
EXAMPLE_LABEL = "Illustrative PJM reserve-margin scenario"


def write_result(path: Path, result: ReplayResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def render_report(path: Path, rule: RuleSpec, result: ReplayResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    delta = result.outcome_delta_summary
    model = result.model
    rule_label = rule.name
    if rule.rule_id == EXAMPLE_RULE_ID and rule.name == "PJM December 2025 capacity-market reserve margin change":
        # The original fixture name is part of the persisted replay identity.
        rule_label = EXAMPLE_LABEL
    lines = [
        f"# PolicyReplay result - {rule.rule_id}",
        "",
        f"Scenario: {rule_label}",
        f"Markets: {', '.join(rule.affected_markets)}",
        "",
        "## outcome delta",
        "",
        f"- mean price delta: {delta['mean_price_delta_usd_mw_day']:.3f} USD/MW-day",
        f"- mean cleared MW delta: {delta['mean_cleared_mw_delta']:.3f}",
        f"- reserve margin delta: {delta['reserve_margin_delta_pct']:.2f} percentage points",
        "",
        "## model",
        "",
        "This is a fixed-elasticity screen. Each auction's clearing price is scaled by "
        f"1 + {delta['reserve_margin_delta_pct']:g} x {model['price_elasticity_per_margin_point']:g} "
        "and its cleared MW by "
        f"1 + {delta['reserve_margin_delta_pct']:g} x {model['cleared_mw_elasticity_per_margin_point']:g}. "
        f"Elasticity source: {model['elasticity_source']}.",
        "",
        f"- price shift: {model['price_shift_pct']:+.3f}% on every auction",
        f"- cleared MW shift: {model['cleared_mw_shift_pct']:+.3f}% on every auction",
        "",
        "The history sets each auction's baseline level, so the rows below and the "
        "dollar and MW deltas depend on it. The percentage shift does not: it is the "
        "same on any history. The response does not depend on `reserve_margin_pct`; "
        "that column is shown for context. The elasticities are not estimated from "
        "these auctions.",
        "",
        "## per auction",
        "",
        "| auction year | lda | reserve margin % | baseline price | counterfactual price | baseline MW | counterfactual MW |",
        "|---:|---|---:|---:|---:|---:|---:|",
        *[
            f"| {row['auction_year']}" + (f" (delivery {row['delivery_start_year']}/{row['delivery_start_year'] + 1})" if "delivery_start_year" in row else "") + f" | {row['lda']} | {row['reserve_margin_pct']:.1f} "
            f"| {row['baseline_price_usd_mw_day']:.2f} | {row['counterfactual_price_usd_mw_day']:.2f} "
            f"| {row['baseline_cleared_mw']:,.0f} | {row['counterfactual_cleared_mw']:,.0f} |"
            for row in result.per_auction
        ],
        "",
        "## references",
        "",
    ]
    if result.history_snapshot_ref == "data/history/pjm_bra_2025_26_to_2029_30.csv":
        lines.extend([
            "PJM Table 2 supplies observed clearing prices, cleared UCAP and RPM reserve margins. "
            "The RPM margin excludes Fixed Resource Requirement regions. "
            f"This scenario applies a {delta['reserve_margin_delta_pct']:+g}-point stress. "
            "Its modeled price can exceed the actual auction cap.",
            "[PJM, December 22, 2026, printed p. 6](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=9)",
            "",
        ])
    for ref in rule.references:
        lines.append(f"- {ref}")
    lines.extend(
        [
            "",
            "## methodology",
            "",
            "The v0.1 screen applies the rule's reserve-margin delta through fixed elasticities to each auction in the selected history. It does not estimate a response from the history, clear a market, or run trials. It is a deterministic counterfactual screen, not a forecast.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

