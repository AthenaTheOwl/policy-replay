from types import SimpleNamespace

import pytest

from src.policy_replay.screen import compare_limit


def test_threshold_equality_and_all_directions():
    replay = SimpleNamespace(per_auction=[
        {"auction_year": 2025, "lda": "sample", "baseline_price_usd_mw_day": a,
         "counterfactual_price_usd_mw_day": b} for a, b in [(5, 5), (4, 6), (6, 5), (6, 7)]
    ])
    rows = compare_limit(replay, 5)
    assert [r["change"] for r in rows] == ["still within", "newly over", "back within", "still over"]
    assert rows[1]["delivery starts"] is None
    assert rows[-1]["stress"] == 7
    for invalid in [-1, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            compare_limit(replay, invalid)


def test_live_screen_reacts_to_stress_and_invalid_rows():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from pathlib import Path

    app = AppTest.from_file(str(Path(__file__).parents[1] / "streamlit_app.py"), default_timeout=30).run()
    assert not app.exception
    def changes():
        return list(app.dataframe[-1].value["change"])
    assert changes() == ["still within", "still over", "still over", "newly over", "still over"]
    app.slider[0].set_value(0.0).run()
    assert changes()[-2:] == ["still within", "still over"]
    app.slider[0].set_value(-1.5).run()
    assert changes().count("back within") == 3
    app.text_area[0].input("unrelated\n1").run()
    assert app.error and not app.exception
