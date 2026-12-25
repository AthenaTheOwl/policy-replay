# PolicyReplay result - pjm-dec2025-capacity-reform

Scenario: Illustrative PJM reserve-margin scenario
Markets: pjm.rpm

## outcome delta

- mean price delta: 16.751 USD/MW-day
- mean cleared MW delta: -2426.945
- reserve margin delta: 1.50 percentage points

## model

This is a fixed-elasticity screen. Each auction's clearing price is scaled by 1 + 1.5 x 0.035 and its cleared MW by 1 + 1.5 x -0.012. Elasticity source: translator BASELINE default; assumed, not sourced to a filing.

- price shift: +5.250% on every auction
- cleared MW shift: -1.800% on every auction

The history sets each auction's baseline level, so the rows below and the dollar and MW deltas depend on it. The percentage shift does not: it is the same on any history. The response does not depend on `reserve_margin_pct`; that column is shown for context. The elasticities are not estimated from these auctions.

## per auction

| auction year | lda | reserve margin % | baseline price | counterfactual price | baseline MW | counterfactual MW |
|---:|---|---:|---:|---:|---:|---:|
| 2024 (delivery 2025/2026) | RTO | 18.6 | 269.92 | 284.09 | 135,684 | 133,242 |
| 2025 (delivery 2026/2027) | RTO | 18.9 | 329.17 | 346.45 | 134,205 | 131,790 |
| 2025 (delivery 2027/2028) | RTO | 14.4 | 333.44 | 350.95 | 134,478 | 132,057 |
| 2026 (delivery 2028/2029) | RTO | 14.4 | 325.00 | 342.06 | 138,318 | 135,828 |
| 2026 (delivery 2029/2030) | RTO | 7.1 | 337.83 | 355.57 | 131,466 | 129,100 |

## references

PJM Table 2 supplies observed clearing prices, cleared UCAP and RPM reserve margins. The RPM margin excludes Fixed Resource Requirement regions. This scenario applies a +1.5-point stress. Its modeled price can exceed the actual auction cap.
[PJM, December 22, 2026, printed p. 6](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=9)

- https://www.pjm.com/committees-and-groups/committees/mic
- https://www.ferc.gov/industries-data/electric/electric-power-markets/pjm

## methodology

The v0.1 screen applies the rule's reserve-margin delta through fixed elasticities to each auction in the selected history. It does not estimate a response from the history, clear a market, or run trials. It is a deterministic counterfactual screen, not a forecast.
