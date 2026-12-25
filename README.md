# policy-replay

PJM cleared $337.83/MW-day for 2029/30, the price cap. The auction bought 131,466.2 MW of unforced capacity, 6,851.6 MW less than the year before, and the RPM reserve margin fell from 14.4% to 7.1%. Replaying an illustrative +1.5-point reserve-margin stress takes the price to $355.57, above that auction's cap. The difference shows the limit of the fixed-elasticity calculation. [PJM auction report, December 22, 2026, Table 2](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=9)

The observed input covers five consecutive delivery years, 2025/26 through 2029/30. Two auctions ran in 2025 and two in 2026, so each row retains both auction year and delivery year. Use the **RPM** margin with the cleared auction capacity. The 8.0% total reserve margin for 2029/30 also includes regions on the Fixed Resource Requirement alternative. The original 2018–23 example stays available as an illustrative fixture.

**What the price cannot show.** The last two auctions cleared at their caps, $325 and $337.83. PJM says 2029/30 fell 16,313.3 MW short of its reliability requirement, against 6,831.3 MW the year before ([executive summary](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2029-2030/2029-2030-bra-results-report.pdf#page=6)). Read the margin column next to the price. The [backstop proposal](https://insidelines.pjm.com/pjm-files-amended-reliability-backstop-proposal/) concerns the earlier delivery year, 2028/29.

**Try the price screen.** Run `streamlit run streamlit_app.py`. Under “replay your own rule”, leave the illustrative price limit at $325/MW-day and the stress at +1.5 points. Three historical prices are already over that line, including 2029/30. The 2028/29 price moves from exactly at the limit to above it. Set the override to zero and the new crossing disappears. A common comparison line lets you ask which years change status. Each auction had its own market rules. The screen leaves the model uncapped and exports the individual comparisons.

The bundled rule uses the historical fixture ID `pjm-dec2025-capacity-reform`. Its proposal date, target date and +1.5-point override are illustrative inputs. The auction reports supply the observations.

```bash
python -m policy_replay show --result reports/pjm-observed-bra/replay_result.json
python -m policy_replay simulate --history data/history/pjm_bra_2025_26_to_2029_30.csv --out reports/pjm-observed-bra
```

## What it does

A power-market rule change arrives as a proposal: a FERC order, an ISO tariff filing, a state PUC draft on data-center cost allocation. Months pass before it takes effect, and longer before anyone can say what it did.

policy-replay takes a rule encoded as a small JSON file, translates it into numeric parameters, and applies them to each auction in a historical fixture. v0.1 ships one worked example: a +1.5-point reserve-margin assumption against a six-row PJM RPM fixture covering 2018 to 2023. The fixture CSV does not cite a source for its rows.

The v0.1 model is a fixed elasticity. Each auction's clearing price is scaled by `1 + margin_delta x price_elasticity` and its cleared MW by `1 + margin_delta x cleared_mw_elasticity`. The defaults, 0.035 and -0.012 per margin point, live in `src/policy_replay/translator.py`; they are assumptions, not values from a cited filing, and a rule file can override them. The history sets each auction's baseline level, so the per-auction rows and the dollar and MW deltas depend on it. The percentage shift does not, the response ignores the fixture's `reserve_margin_pct` column, and nothing is estimated from the auctions, cleared through a demand curve, or sampled. `replay_result.json` records this under `model`, including where the elasticities came from. The screen is deterministic. It is a screen, not a forecast, and it says so on the last line.

## Try it

Run the worked example. It writes the replay artifact to `reports/pjm-dec2025-replay/`:

```bash
python -m policy_replay simulate \
  --rule rules/pjm-dec2025-capacity-reform.json \
  --history data/history/pjm_rpm_2018_2023.csv \
  --out reports/pjm-dec2025-replay
```

Read that historical fixture explicitly:

```bash
python -m policy_replay show --result reports/pjm-dec2025-replay/replay_result.json
```

```
policy-replay - counterfactual outcome screen (pjm-dec2025-capacity-reform)
replay pr-cd06c017a330  |  history data/history/pjm_rpm_2018_2023.csv  |  seed 20260620
Illustrative PJM reserve-margin scenario
ranked by relative shift under the modeled rule (baseline -> counterfactual)

metric                               baseline   counterfactual        delta     shift
-------------------------------------------------------------------------------------
clearing price (USD/MW-day)             83.84            88.24        +4.40     +5.2%
cleared capacity (MW)              148,683.33       146,007.03    -2,676.30     -1.8%
reserve margin (pts)                                                  +1.50          

per auction (6 rows from the history file):
year   lda     margin %      price      -> cf   cleared MW        -> cf
2018   RTO         16.2     140.00     147.35      154,000      151,228
2019   RTO         15.8     110.00     115.78      151,500      148,773
2020   RTO         14.9      50.00      52.62      148,200      145,532
2021   RTO         15.6     140.00     147.35      150,300      147,595
2022   RTO         14.3      34.13      35.92      144,900      142,292
2023   RTO         13.9      28.92      30.44      143,200      140,622

model: fixed elasticity. price +0.035 and cleared MW -0.012 per margin point (translator BASELINE default; assumed, not sourced to a filing).
every auction shifts +5.25% in price and -1.80% in cleared MW on any history; the history sets the levels, not the shift. reserve margin is shown, not used.

headline: under the +1.5-pt reserve-margin change, clearing price moves up 5.2% (83.84 -> 88.24). fixed-elasticity screen, not a forecast.
```

Ranked by relative shift, the largest mover first. The reserve-margin row is the knob you turned. The price and capacity rows are that knob times the assumed elasticities, applied to each auction in the per-auction table.

Use the [assumption-change review](docs/assumption-change-review.md) when a filing,
rule translation or historical snapshot changes. It separates parameter and data
effects, asks you to preserve earlier results (use a new `--out` directory), and
defines falsification evidence before a counterfactual comparison is accepted.

### Compare two rules on your own auctions

Run both scenarios against the same CSV, then compare their modeled price and cleared
capacity for each auction. The second result minus the first gives the change from
switching rules. The comparison checks the year, LDA and baseline observations.

```bash
python -m policy_replay simulate --history auctions.csv --rule first.json --out before
python -m policy_replay simulate --history auctions.csv --rule revised.json --out after
python -m policy_replay compare before/replay_result.json after/replay_result.json
```

Paths may point outside the checkout. New replay IDs include the parsed auction rows,
rule, effective model parameters and seed. Moving the same inputs preserves the ID.

## Live demo

A Streamlit page (`streamlit_app.py`) renders the same counterfactual screen interactively: three metrics, a ranked baseline-vs-counterfactual table, and the headline finding. It reads the committed `reports/*/replay_result.json` directly; no network, no secrets.

Run locally:

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Deploy on Streamlit Community Cloud: New app -> repo `AthenaTheOwl/policy-replay`,
branch `main`, main file `streamlit_app.py`.

<!-- live url: (paste Streamlit Community Cloud URL here once deployed) -->

## How it connects

policy-replay sits on top of the same project graph as the energy repos and reuses their layers:

- [interconnect-alpha](https://github.com/AthenaTheOwl/interconnect-alpha): the survival model for queued projects; the math that scores whether a rule change moves the queue.
- [grid-silicon](https://github.com/AthenaTheOwl/grid-silicon): the historical-record floor: scored large-load projects and the queue data the replay reads against.
- [supplier-risk-rag-agent](https://github.com/AthenaTheOwl/supplier-risk-rag-agent): the regulatory-text retrieval that turns a filing's prose into the parameters a rule file needs.

## Layout

```
policy-replay/
  README.md
  LICENSE
  AGENTS.md
  .gitignore
  specs/
    0001-foundation/
      requirements.md          # R-PR-NNN
      design.md
      tasks.md
      acceptance.md
  docs/
    first-pr.md
    assumption-change-review.md
```

Downstream additions:

```
  src/policy_replay/
    rule/loader.py
    rule/translator.py            # rule YAML -> simulation parameters
    history/pjm_rpm.py
    history/pjm_queue.py
    history/miso.py
    history/ercot.py
    sim/replay.py                 # replays history under modified rule
    sim/counterfactual.py
    report/render.py
  schemas/
    rule.schema.json
    history_snapshot.schema.json
    replay_result.schema.json
  rules/
    pjm-dec2025-capacity-reform.yaml
    ferc-order-2023-interconnection-reform.yaml
    nj-bpu-datacenter-cost-allocation-draft.yaml
  data/
    pjm_rpm_2018_2023.parquet
    pjm_queue_2018_2023.parquet
  reports/
    pjm-dec2025-replay/
  eval/
    calibration_against_past_changes.py    # MOPR, MISO Tariff changes
    sanity_bounds.py
```

## License

MIT. See [LICENSE](LICENSE).
