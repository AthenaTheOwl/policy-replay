"""The replay reads each auction in the history; the relative shift is a fixed elasticity."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.policy_replay.loader import load_history, load_rule
from src.policy_replay.models import AuctionRow, RuleSpec
from src.policy_replay.sim import replay


def test_user_history_and_matched_scenarios(tmp_path, monkeypatch, capsys):
    import json
    from src.policy_replay.cli import main

    monkeypatch.chdir(tmp_path)
    history = tmp_path / "auctions.csv"
    history.write_bytes(HISTORY.read_bytes())
    assert main(["simulate", "--history", "auctions.csv", "--out", "before"]) == 0
    proposal = json.loads(RULE.read_text(encoding="utf-8"))
    proposal["parameter_overrides"]["price_elasticity_per_margin_point"] = 0
    (tmp_path / "rule.json").write_text(json.dumps(proposal), encoding="utf-8")
    assert main(["simulate", "--rule", "rule.json", "--history", "auctions.csv", "--out", "after"]) == 0
    first, second = (tmp_path / n / "replay_result.json" for n in ("before", "after"))
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in (first, second))
    assert a["replay_id"] != b["replay_id"]
    assert a["history_snapshot_ref"] == "auctions.csv"
    assert main(["compare", str(first), str(second)]) == 0
    assert "-7.350" in capsys.readouterr().out
    b["per_auction"][0]["baseline_cleared_mw"] += 1
    second.write_text(json.dumps(b), encoding="utf-8")
    with pytest.raises(SystemExit) as err:
        main(["compare", str(first), str(second)])
    assert err.value.code == 1
    assert "baseline observations differ" in capsys.readouterr().err

ROOT = Path(__file__).resolve().parents[1]
RULE = ROOT / "rules" / "pjm-dec2025-capacity-reform.json"
HISTORY = ROOT / "data" / "history" / "pjm_rpm_2018_2023.csv"


def test_compare_keeps_both_pjm_auctions_held_in_2025(tmp_path, capsys):
    from src.policy_replay.cli import main

    record = ROOT / "reports/pjm-observed-bra/replay_result.json"
    assert main(["simulate", "--history", str(ROOT / "data/history/pjm_bra_2025_26_to_2029_30.csv"),
                 "--out", str(tmp_path)]) == 0
    assert main(["compare", str(record), str(tmp_path / "replay_result.json")]) == 0
    rows = [line for line in capsys.readouterr().out.splitlines() if line.startswith("2025 ")]
    assert len(rows) == 2
    assert [line.split()[-1] for line in rows] == ["2026", "2027"]

OTHER_HISTORY = [
    AuctionRow(2018, "RTO", 999.0, 10.0, 1.0),
    AuctionRow(2019, "RTO", 1.0, 99999.0, 40.0),
]


def _replay(history: list[AuctionRow], rule: RuleSpec | None = None):
    return replay(rule or load_rule(RULE), history, "history-under-test", 1)


def test_different_histories_change_the_output() -> None:
    fixture = _replay(load_history(HISTORY))
    other = _replay(OTHER_HISTORY)

    assert fixture.per_auction != other.per_auction
    assert [row["auction_year"] for row in other.per_auction] == [2018, 2019]
    assert other.per_auction[0]["counterfactual_price_usd_mw_day"] == pytest.approx(999.0 * 1.0525)
    assert fixture.baseline_outcomes != other.baseline_outcomes
    assert (
        fixture.outcome_delta_summary["mean_price_delta_usd_mw_day"]
        != other.outcome_delta_summary["mean_price_delta_usd_mw_day"]
    )
    assert fixture.model["history_rows"] == 6
    assert other.model["history_rows"] == 2


def test_per_auction_rows_follow_the_history_file() -> None:
    history = load_history(HISTORY)
    result = _replay(history)
    assert [(row["auction_year"], row["reserve_margin_pct"]) for row in result.per_auction] == [
        (row.auction_year, row.reserve_margin_pct) for row in history
    ]
    for row, source in zip(result.per_auction, history):
        assert row["baseline_price_usd_mw_day"] == source.clearing_price_usd_mw_day
        assert row["baseline_cleared_mw"] == source.cleared_mw


def test_relative_shift_is_the_assumed_elasticity_on_any_history() -> None:
    # The screen is a fixed elasticity. This pins that the percentage shift is
    # margin_delta x elasticity whatever the history, so no report can present
    # it as something the auctions produced.
    for history in (load_history(HISTORY), OTHER_HISTORY):
        result = _replay(history)
        assert result.model["kind"] == "fixed_elasticity"
        assert result.model["price_shift_pct"] == 5.25
        assert result.model["cleared_mw_shift_pct"] == -1.8
        assert "not sourced" in result.model["elasticity_source"]
        for row in result.per_auction:
            assert row["counterfactual_price_usd_mw_day"] == pytest.approx(
                row["baseline_price_usd_mw_day"] * 1.0525, abs=1e-3
            )


def test_rule_elasticity_override_is_reported_as_the_source() -> None:
    base = load_rule(RULE)
    rule = RuleSpec(
        **{
            **base.__dict__,
            "parameter_overrides": {
                "reserve_margin_delta_pct": 1.5,
                "price_elasticity_per_margin_point": 0.01,
            },
        }
    )
    result = _replay(load_history(HISTORY), rule)
    assert result.model["elasticity_source"] == "rule parameter_overrides"
    assert result.model["price_shift_pct"] == 1.5


def test_committed_report_states_the_model_plainly() -> None:
    text = (ROOT / "reports" / "pjm-dec2025-replay" / "report.md").read_text(encoding="utf-8")
    assert "fixed-elasticity screen" in text
    assert "## per auction" in text
    assert "| 2023 | RTO | 13.9 | 28.92 | 30.44 |" in text


def test_observed_history_reports_selected_rule_and_fractional_stress(tmp_path, capsys):
    import json
    from src.policy_replay.cli import main

    custom = json.loads(RULE.read_text(encoding="utf-8"))
    custom.update(rule_id="lower-margin", name="Lower margin sensitivity")
    custom["parameter_overrides"]["reserve_margin_delta_pct"] = -0.25
    rule_path = tmp_path / "lower-margin.json"
    rule_path.write_text(json.dumps(custom), encoding="utf-8")
    observed = ROOT / "data/history/pjm_bra_2025_26_to_2029_30.csv"

    assert main(["simulate", "--rule", str(rule_path), "--history", str(observed),
                 "--out", str(tmp_path)]) == 0
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Scenario: Lower margin sensitivity" in report
    assert "-0.25-point stress" in report
    assert "+1.5-point" not in report

    assert main(["show", "--result", str(tmp_path / "replay_result.json")]) == 0
    shown = capsys.readouterr().out
    assert "selected reserve-margin stress is -0.25 percentage points" in shown
    assert "-0.25-pt reserve-margin change" in shown


def test_observed_history_ends_with_the_december_2026_result() -> None:
    # PJM 2029/2030 BRA report, Table 2, printed p. 6.
    last = load_history(ROOT / "data/history/pjm_bra_2025_26_to_2029_30.csv")[-1]
    assert (last.auction_year, last.delivery_start_year, last.lda) == (2026, 2029, "RTO")
    assert (last.clearing_price_usd_mw_day, last.cleared_mw, last.reserve_margin_pct) == (337.83, 131466.2, 7.1)
