from datetime import datetime

from app.config.settings import RiskSettings
from app.decision.models import Target
from app.patterns.models import PatternMatch
from app.trade_planner import TradePlan, TradePlanner
from tests.conftest import make_confidence_result, make_decision_record

NOW = datetime(2026, 7, 23, 10, 0)


def _pattern_match(*, pattern_name: str = "bull_flag", confidence: float = 85.0) -> PatternMatch:
    return PatternMatch(
        symbol="AAPL", pattern_name=pattern_name, confidence=confidence, timestamp=NOW
    )


def test_plan_carries_entry_stop_and_targets_from_the_decision() -> None:
    decision = make_decision_record(
        entry=10.0,
        stop=9.7,
        targets=[
            Target(label="1R", price=10.3, reward_multiple=1.0),
            Target(label="2R", price=10.6, reward_multiple=2.0),
        ],
        timestamp=NOW,
    )
    plan = TradePlanner().plan(
        decision, None, make_confidence_result(confidence=80.0), RiskSettings(), now=NOW
    )

    assert isinstance(plan, TradePlan)
    assert plan.suggested_entry == 10.0
    assert plan.suggested_stop == 9.7
    assert plan.target_1 == 10.3
    assert plan.target_2 == 10.6
    assert plan.expected_r == 2.0
    assert plan.confidence == 80.0
    assert plan.symbol == "AAPL"


def test_expected_r_falls_back_to_the_only_target_when_just_one_exists() -> None:
    decision = make_decision_record(
        entry=10.0, stop=9.7, targets=[Target(label="1R", price=10.3, reward_multiple=1.0)]
    )
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings(), now=NOW)

    assert plan.target_1 == 10.3
    assert plan.target_2 is None
    assert plan.expected_r == 1.0


def test_no_trade_decision_yields_a_plan_with_no_levels() -> None:
    decision = make_decision_record(
        entry=None,
        stop=None,
        targets=[],
        warnings=["Bearish regime -- entry/stop/targets withheld (long-only)"],
    )
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings(), now=NOW)

    assert plan.suggested_entry is None
    assert plan.suggested_stop is None
    assert plan.target_1 is None
    assert plan.target_2 is None
    assert plan.expected_r is None
    assert "Bearish regime" in plan.rationale


def test_rationale_includes_decision_reasons() -> None:
    decision = make_decision_record(reasons=["Gap > 30%", "RVOL > 8"])
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings(), now=NOW)

    assert "Gap > 30%" in plan.rationale
    assert "RVOL > 8" in plan.rationale


def test_rationale_includes_the_pattern_match_when_given() -> None:
    decision = make_decision_record()
    pattern_match = _pattern_match(pattern_name="bull_flag", confidence=85.0)

    plan = TradePlanner().plan(
        decision, pattern_match, make_confidence_result(), RiskSettings(), now=NOW
    )

    assert "bull_flag" in plan.rationale
    assert "85" in plan.rationale


def test_rationale_mentions_configured_risk_caps() -> None:
    decision = make_decision_record()
    plan = TradePlanner().plan(
        decision, None, make_confidence_result(), RiskSettings(max_shares=500), now=NOW
    )
    assert "Position sizing caps" in plan.rationale


def test_rationale_omits_risk_cap_note_when_uncapped() -> None:
    decision = make_decision_record()
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings(), now=NOW)
    assert "Position sizing caps" not in plan.rationale


def test_rationale_falls_back_when_nothing_to_report() -> None:
    decision = make_decision_record(reasons=[], warnings=[], entry=None, stop=None, targets=[])
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings(), now=NOW)
    assert plan.rationale == "No supporting reasons available."


def test_now_defaults_to_current_time_when_not_passed() -> None:
    decision = make_decision_record()
    plan = TradePlanner().plan(decision, None, make_confidence_result(), RiskSettings())
    assert plan.timestamp is not None
