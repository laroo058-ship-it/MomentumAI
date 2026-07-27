from app.journal.analytics import (
    PatternPerformance,
    ProfileComparison,
    StrategyComparison,
    StrategyPerformance,
    StrategyStatistics,
)


def test_strategy_statistics_constructs() -> None:
    stats = StrategyStatistics(
        strategy_name="gap_and_go",
        times_evaluated=10,
        times_selected=4,
        times_rejected=6,
        average_suitability=72.5,
        average_confidence=68.0,
    )

    assert stats.strategy_name == "gap_and_go"
    assert stats.times_evaluated == stats.times_selected + stats.times_rejected


def test_strategy_performance_allows_none_expected_r() -> None:
    performance = StrategyPerformance(
        strategy_name="gap_and_go", trades_taken=0, wins=0, losses=0, average_expected_r=None
    )

    assert performance.average_expected_r is None


def test_strategy_comparison_wraps_two_statistics() -> None:
    a = StrategyStatistics(
        strategy_name="gap_and_go",
        times_evaluated=5,
        times_selected=2,
        times_rejected=3,
        average_suitability=70.0,
        average_confidence=65.0,
    )
    b = StrategyStatistics(
        strategy_name="bull_flag",
        times_evaluated=5,
        times_selected=3,
        times_rejected=2,
        average_suitability=80.0,
        average_confidence=75.0,
    )

    comparison = StrategyComparison(strategy_a=a, strategy_b=b)

    assert comparison.strategy_a is a
    assert comparison.strategy_b is b
    assert comparison.performance_a is None


def test_profile_comparison_constructs() -> None:
    comparison = ProfileComparison(
        profile_a="aggressive",
        profile_b="conservative",
        entries_a=10,
        entries_b=8,
        average_confidence_a=70.0,
        average_confidence_b=60.0,
    )

    assert comparison.profile_a == "aggressive"


def test_pattern_performance_constructs() -> None:
    performance = PatternPerformance(
        pattern_name="gap_and_go",
        times_matched=12,
        average_pattern_confidence=77.0,
        trades_taken=4,
        wins=3,
        losses=1,
    )

    assert performance.pattern_name == "gap_and_go"
    assert performance.wins + performance.losses == performance.trades_taken
