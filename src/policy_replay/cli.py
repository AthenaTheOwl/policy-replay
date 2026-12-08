from __future__ import annotations

import argparse
import json
from pathlib import Path

from .loader import load_history, load_rule
from .report import EXAMPLE_LABEL, EXAMPLE_RULE_ID, render_report, write_result
from .sim import replay
from .validation import load_result, validate_result, validate_result_data

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = Path(__file__).resolve().parent / "_example"
OBSERVED_HISTORY = "data/history/pjm_bra_2025_26_to_2028_29.csv"
OBSERVED_RESULT = "reports/pjm-observed-bra/replay_result.json"


def sample_path(relative: str) -> Path:
    source = ROOT / relative
    return source if source.is_file() else EXAMPLE / relative


def simulate(rule_path: Path, history_path: Path, out_dir: Path, seed: int) -> dict[str, Path]:
    rule = load_rule(rule_path)
    history = load_history(history_path)
    history_path = history_path.resolve()
    history_ref = history_path.name
    if history_path.is_relative_to(EXAMPLE):
        history_ref = history_path.relative_to(EXAMPLE).as_posix()
    elif history_path.is_relative_to(ROOT):
        history_ref = history_path.relative_to(ROOT).as_posix()
    result = replay(rule, history, history_ref, seed)
    validate_result_data(result.to_dict())
    result_path = out_dir / "replay_result.json"
    report_path = out_dir / "report.md"
    render_report(report_path, rule, result)
    write_result(result_path, result)
    return {"result_path": result_path, "report_path": report_path}


def validate_all() -> None:
    results = set((Path.cwd() / "reports").glob("*/replay_result.json"))
    results.update((ROOT / "reports").glob("*/replay_result.json"))
    if not results:
        results.update(sample_path(p) for p in (OBSERVED_RESULT, "reports/pjm-dec2025-replay/replay_result.json"))
    for path in sorted(results):
        validate_result(path)


def latest_result() -> Path | None:
    for directory in (Path.cwd() / "reports", ROOT / "reports"):
        results = list(directory.glob("*/replay_result.json"))
        if results:
            if directory.resolve() == (ROOT / "reports").resolve() and all(
                p.parent.name in {"pjm-observed-bra", "pjm-dec2025-replay"} for p in results
            ) and (ROOT / OBSERVED_RESULT).is_file():
                return ROOT / OBSERVED_RESULT
            return max(results, key=lambda p: (p.stat().st_mtime_ns, p.as_posix()))
    bundled = EXAMPLE / OBSERVED_RESULT
    return bundled if bundled.is_file() else None


def compare_auctions(before: dict, after: dict) -> list[str]:
    """Match the modeled outcomes against the same observations, regardless of row order."""
    def index(result: dict) -> dict:
        indexed = {}
        for row in result.get("per_auction", []):
            key = (row["auction_year"], row["lda"], row.get("delivery_start_year", 0))
            if key in indexed:
                raise ValueError(f"duplicate auction: {key[0]} {key[1]}")
            indexed[key] = row
        if not indexed:
            raise ValueError("both results need per-auction observations")
        return indexed

    left, right = index(before), index(after)
    if left.keys() != right.keys():
        raise ValueError("auction years and LDAs differ between the two histories")
    baseline = ("baseline_price_usd_mw_day", "baseline_cleared_mw", "reserve_margin_pct")
    lines = [f"{before['replay_id']} -> {after['replay_id']}",
             "Change in modeled outcomes (second result minus first)",
             "Year   LDA          Price (USD/MW-day)     Cleared MW     Delivery start"]
    for key in sorted(left):
        a, b = left[key], right[key]
        if any(a[field] != b[field] for field in baseline):
            raise ValueError(f"baseline observations differ for {key[0]} {key[1]}")
        price = b["counterfactual_price_usd_mw_day"] - a["counterfactual_price_usd_mw_day"]
        capacity = b["counterfactual_cleared_mw"] - a["counterfactual_cleared_mw"]
        lines.append(f"{key[0]:<6} {key[1]:<12} {price:>+16,.3f} {capacity:>+14,.3f}     {key[2] or ''}".rstrip())
    return lines


def render_show(result: dict, rule_id: str) -> list[str]:
    """Build a readable, ranked view of a committed replay result (no args needed)."""
    base = result["baseline_outcomes"]
    counter = result["counterfactual_outcomes"]
    delta = result["outcome_delta_summary"]

    rows = [
        (
            "clearing price (USD/MW-day)",
            base["mean_price_usd_mw_day"],
            counter["mean_price_usd_mw_day"],
            delta["mean_price_delta_usd_mw_day"],
        ),
        (
            "cleared capacity (MW)",
            base["mean_cleared_mw"],
            counter["mean_cleared_mw"],
            delta["mean_cleared_mw_delta"],
        ),
    ]
    # rank metrics by the relative size of their shift, biggest first
    rows.sort(key=lambda r: abs(r[3] / r[1]) if r[1] else 0.0, reverse=True)

    out = [
        f"policy-replay - counterfactual outcome screen ({rule_id})",
        f"replay {result['replay_id']}  |  history {result['history_snapshot_ref']}  |  seed {result['seed']}",
        EXAMPLE_LABEL if rule_id == EXAMPLE_RULE_ID else "Modeled rule scenario",
        "ranked by relative shift under the modeled rule (baseline -> counterfactual)",
        "",
    ]
    header = f"{'metric':<30} {'baseline':>14} {'counterfactual':>16} {'delta':>12} {'shift':>9}"
    out.append(header)
    out.append("-" * len(header))
    for label, b, c, d in rows:
        pct = (d / b * 100) if b else 0.0
        out.append(f"{label:<30} {b:>14,.2f} {c:>16,.2f} {d:>+12,.2f} {pct:>+8.1f}%")

    out.append(f"{'reserve margin (pts)':<30} {'':>14} {'':>16} {delta['reserve_margin_delta_pct']:>+12,.2f} {'':>9}")

    model = result.get("model")
    per_auction = result.get("per_auction") or []
    if result["history_snapshot_ref"] == OBSERVED_HISTORY:
        out.append("Observed PJM base auctions: cleared UCAP and RPM reserve margin (excludes FRR).")
        out.append(f"The selected reserve-margin stress is {delta['reserve_margin_delta_pct']:+g} percentage points. "
                   "The response does not enforce the auction price caps.")
        out.append("PJM, Table 2: https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf#page=8")
    if per_auction:
        out.append("")
        out.append(f"per auction ({len(per_auction)} rows from the history file):")
        sub = f"{'year':<6} {'lda':<6} {'margin %':>9} {'price':>10} {'-> cf':>10} {'cleared MW':>12} {'-> cf':>12}"
        has_delivery = any("delivery_start_year" in row for row in per_auction)
        out.append(sub + ("  delivery" if has_delivery else ""))
        for row in per_auction:
            out.append(
                f"{row['auction_year']:<6} {row['lda']:<6} {row['reserve_margin_pct']:>9.1f} "
                f"{row['baseline_price_usd_mw_day']:>10,.2f} {row['counterfactual_price_usd_mw_day']:>10,.2f} "
                f"{row['baseline_cleared_mw']:>12,.0f} {row['counterfactual_cleared_mw']:>12,.0f}"
                + (f"  {row['delivery_start_year']}/{row['delivery_start_year'] + 1}" if "delivery_start_year" in row else "")
            )
    if model:
        out.append("")
        out.append(
            f"model: fixed elasticity. price {model['price_elasticity_per_margin_point']:+.3f} and "
            f"cleared MW {model['cleared_mw_elasticity_per_margin_point']:+.3f} per margin point "
            f"({model['elasticity_source']})."
        )
        out.append(
            f"every auction shifts {model['price_shift_pct']:+.2f}% in price and "
            f"{model['cleared_mw_shift_pct']:+.2f}% in cleared MW on any history; the history sets "
            "the levels, not the shift. reserve margin is shown, not used."
        )

    top = rows[0]
    direction = "up" if top[3] > 0 else "down" if top[3] < 0 else "by"
    pct = (top[3] / top[1] * 100) if top[1] else 0.0
    out.append("")
    out.append(
        f"headline: under the {delta['reserve_margin_delta_pct']:+g}-pt reserve-margin change, "
        f"{top[0].split(' (')[0]} moves {direction} {abs(pct):.1f}% "
        f"({top[1]:,.2f} -> {top[2]:,.2f}). "
        + (
            "fixed-elasticity screen, not a forecast."
            if model
            else "deterministic screen, not a forecast."
        )
    )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="policy-replay")
    sub = parser.add_subparsers(dest="command")
    parser.set_defaults(command="show", result=None)
    sim = sub.add_parser("simulate")
    sim.add_argument("--rule", type=Path, default=sample_path("rules/pjm-dec2025-capacity-reform.json"))
    sim.add_argument("--history", type=Path, default=sample_path("data/history/pjm_rpm_2018_2023.csv"))
    sim.add_argument("--out", type=Path, default=Path("reports/pjm-dec2025-replay"))
    sim.add_argument("--seed", type=int, default=20260620)
    validate = sub.add_parser("validate")
    validate.add_argument("result", type=Path, nargs="?", help="validate a saved replay result")
    cmp = sub.add_parser("compare", help="compare two rule scenarios over the same auctions")
    cmp.add_argument("before", type=Path)
    cmp.add_argument("after", type=Path)
    show = sub.add_parser("show", help="print a readable ranked view of the committed replay result")
    show.add_argument("--result", default=None, help="path to a replay_result.json (default: latest under reports/)")
    args = parser.parse_args(argv)
    if args.command == "compare":
        try:
            results = [load_result(p) for p in (args.before, args.after)]
            print("\n".join(compare_auctions(*results)))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            parser.exit(1, f"compare: {exc}\n")
        return 0
    if args.command == "simulate":
        try:
            paths = simulate(args.rule, args.history, args.out, args.seed)
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
            parser.exit(1, f"simulate (rule {args.rule}, history {args.history}): {exc}\n")
        print(json.dumps({key: value.as_posix() for key, value in paths.items()}, sort_keys=True))
        return 0
    if args.command == "show":
        path = Path(args.result) if args.result else latest_result()
        if path is None:
            parser.exit(1, "no replay result found under reports/*/replay_result.json — run `simulate` first\n")
        try:
            result = load_result(path)
            print("\n".join(render_show(result, result.get("rule_id", "?"))))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.exit(1, f"show: {path}: {exc}\n")
        return 0
    try:
        if args.result:
            validate_result(args.result)
        else:
            validate_all()
    except (OSError, ValueError) as exc:
        parser.exit(1, f"validate: {exc}\n")
    print("valid: replays")
    return 0

