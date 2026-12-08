import json
from pathlib import Path

import pytest

from src.policy_replay.cli import main, sample_path


def saved_result() -> dict:
    path = sample_path("reports/pjm-dec2025-replay/replay_result.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_invalid_saved_result_fails_show_and_validation(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    result = saved_result()
    del result["replay_id"]
    path = Path("reports/example/replay_result.json")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(result), encoding="utf-8")

    for args in (["validate", str(path)], ["validate"], ["show", "--result", str(path)], []):
        with pytest.raises(SystemExit) as error:
            main(args)
        assert error.value.code == 1
        message = capsys.readouterr().err
        assert "replay_id" in message and str(path) in message


@pytest.mark.parametrize(
    ("section", "field"),
    [
        ("baseline_outcomes", "mean_cleared_mw"),
        ("counterfactual_outcomes", "mean_price_usd_mw_day"),
        ("outcome_delta_summary", "mean_cleared_mw_delta"),
        ("model", "price_elasticity_per_margin_point"),
        ("per_auction", "auction_year"),
    ],
)
def test_validate_checks_nested_types(tmp_path, capsys, section, field):
    result = saved_result()
    record = result[section][0] if section == "per_auction" else result[section]
    record[field] = "unavailable"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        main(["validate", str(path)])
    assert error.value.code == 1
    message = capsys.readouterr().err
    assert section in message and field in message


def test_older_summary_remains_readable(tmp_path, capsys):
    result = saved_result()
    del result["model"], result["per_auction"]
    path = tmp_path / "summary.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    assert main(["show", "--result", str(path)]) == 0
    assert "deterministic screen" in capsys.readouterr().out
    with pytest.raises(SystemExit) as error:
        main(["validate", str(path)])
    assert error.value.code == 1
    assert "model" in capsys.readouterr().err


def test_invalid_simulation_preserves_both_previous_outputs(tmp_path, capsys):
    out = tmp_path / "saved"
    assert main(["simulate", "--out", str(out)]) == 0
    paths = [out / "replay_result.json", out / "report.md"]
    before = [p.read_bytes() for p in paths]
    with pytest.raises(SystemExit) as error:
        main(["simulate", "--seed", "-1", "--out", str(out)])
    assert error.value.code == 1
    assert "seed" in capsys.readouterr().err
    assert [p.read_bytes() for p in paths] == before
